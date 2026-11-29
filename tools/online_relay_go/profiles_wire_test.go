package main

import (
	"crypto/tls"
	"encoding/binary"
	"net"
	"testing"
	"time"
)

func profileConnect(t *testing.T, address string, secure *tls.Config, version byte, code string) (net.Conn, string, byte) {
	t.Helper()
	var c net.Conn
	var err error
	if secure != nil {
		c, err = tls.Dial("tcp", address, secure)
	} else {
		c, err = net.Dial("tcp", address)
	}
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { c.Close() })
	b := helloPayload()
	b[0], b[2], b[3] = version, 7, 40
	if code != "" {
		b[1] = 1
		copy(b[40:], code)
	}
	wireWrite(t, c, msgHello, b)
	kind, payload := wireRead(t, c)
	if kind != msgWelcome || len(payload) != 12 {
		t.Fatalf("WELCOME got%d %x", kind, payload)
	}
	code = string(payload[4:])
	enabled := byte(0)
	if version == 2 {
		kind, payload = wireRead(t, c)
		if kind != msgProfileCaps || len(payload) != 2 || payload[0] != 1 {
			t.Fatalf("CAPS got%d %x", kind, payload)
		}
		enabled = payload[1]
	}
	return c, code, enabled
}
func authPayload(action, seed byte) []byte {
	b := make([]byte, 50)
	b[0], b[1] = 1, action
	id, key := testCredentials(seed)
	copy(b[2:], id[:])
	copy(b[18:], key[:])
	return b
}
func equipPayload(request, revision uint32, palette byte) []byte {
	b := make([]byte, 10)
	b[0], b[9] = 1, palette
	binary.BigEndian.PutUint32(b[1:], request)
	binary.BigEndian.PutUint32(b[5:], revision)
	return b
}
func readProfileState(t *testing.T, c net.Conn, status byte, request, revision uint32, palette byte) []byte {
	t.Helper()
	for i := 0; i < 64; i++ {
		kind, b := wireRead(t, c)
		if kind == msgPing {
			wireWrite(t, c, msgPong, nil)
			continue
		}
		if kind != msgProfileState {
			continue
		}
		if len(b) != 19 || b[0] != 1 || b[1] != status || binary.BigEndian.Uint32(b[2:]) != request {
			t.Fatalf("STATE mismatch %x", b)
		}
		if status == profileOK && (binary.BigEndian.Uint32(b[6:]) != revision || binary.BigEndian.Uint32(b[10:]) != 15 || b[14] != palette) {
			t.Fatalf("STATE success mismatch %x", b)
		}
		if status == profileOK && request != 0 && binary.BigEndian.Uint32(b[15:]) != request {
			t.Fatal("STATE durable request counter mismatch")
		}
		return b
	}
	t.Fatal("STATE not received")
	return nil
}
func statePayload(seq uint32) []byte {
	b := make([]byte, 20)
	binary.BigEndian.PutUint32(b, seq)
	b[7], b[18] = 1, 1
	return b
}
func forceProfilesVisible(t *testing.T, r *Relay, code string) {
	t.Helper()
	deadline := time.Now().Add(time.Second)
	for time.Now().Before(deadline) {
		r.mu.Lock()
		room := r.rooms[code]
		r.mu.Unlock()
		room.mu.Lock()
		ready := true
		for _, p := range room.peers {
			if !p.hasSnapshot {
				ready = false
			}
		}
		if ready {
			for _, p := range room.peers {
				r.updateView(p)
			}
			room.mu.Unlock()
			return
		}
		room.mu.Unlock()
		time.Sleep(time.Millisecond)
	}
	t.Fatal("presence was not processed")
}
func TestCosmeticsWireTLSAppearanceAndMixedVersions(t *testing.T) {
	serverTLS, clientTLS := localTLSFixture(t)
	cfg := DefaultConfig()
	cfg.ProfilesDir = t.TempDir()
	r, address := testRelay(t, cfg, serverTLS)
	host, code, enabled := profileConnect(t, address, clientTLS, 2, "")
	if enabled != 1 {
		t.Fatal("configured TLS profiles not enabled")
	}
	wireWrite(t, host, msgProfileAuth, authPayload(0, 20))
	readProfileState(t, host, profileOK, 0, 1, 0)
	wireWrite(t, host, msgProfileEquip, equipPayload(1, 1, 2))
	readProfileState(t, host, profileOK, 1, 2, 2)
	guest, _, enabled := profileConnect(t, address, clientTLS, 2, code)
	if enabled != 1 {
		t.Fatal("guest profiles disabled")
	}
	legacy, _, _ := profileConnect(t, address, clientTLS, 1, code)
	for _, c := range []net.Conn{host, guest, legacy} {
		wireWrite(t, c, msgPresence, statePayload(1))
	}
	forceProfilesVisible(t, r, code)
	// Every v2 JOIN is immediately followed by APPEARANCE, before any snapshot batch.
	foundHost := false
	for i := 0; i < 8 && !foundHost; i++ {
		kind, b := wireRead(t, guest)
		if kind == msgBatch {
			continue
		}
		if kind != msgJoin {
			t.Fatalf("unexpected guest control%d", kind)
		}
		id := binary.BigEndian.Uint16(b)
		next, a := wireRead(t, guest)
		if next != msgAppearance || len(a) != 5 || a[0] != 1 || binary.BigEndian.Uint16(a[1:]) != id || a[3] != 1 {
			t.Fatalf("JOIN not followed by appearance: %d %x", next, a)
		}
		if id == 1 {
			if a[4] != 2 {
				t.Fatal("initial appearance lost authenticated equipped palette")
			}
			foundHost = true
		}
	}
	if !foundHost {
		t.Fatal("host appearance not received")
	}
	wireWrite(t, host, msgProfileEquip, equipPayload(2, 2, 3))
	readProfileState(t, host, profileOK, 2, 3, 3)
	updated := false
	for i := 0; i < 12 && !updated; i++ {
		kind, b := wireRead(t, guest)
		if kind == msgAppearance && binary.BigEndian.Uint16(b[1:]) == 1 && b[4] == 3 {
			updated = true
		}
	}
	if !updated {
		t.Fatal("successful equip not published to watcher")
	}
	legacy.SetReadDeadline(time.Now().Add(250 * time.Millisecond))
	for {
		kind, _, err := readFrame(legacy)
		if err != nil {
			if e, ok := err.(net.Error); ok && e.Timeout() {
				break
			}
			t.Fatal(err)
		}
		if kind >= msgProfileCaps {
			t.Fatalf("v1 client received cosmetics control%d", kind)
		}
	}
}
func TestCosmeticsWirePlaintextOrUnconfiguredIsDisabled(t *testing.T) {
	for _, secure := range []bool{false, true} {
		for _, configured := range []bool{false, true} {
			t.Run(map[bool]string{false: "plain", true: "tls"}[secure]+map[bool]string{false: "-nostore", true: "-store"}[configured], func(t *testing.T) {
				if secure && configured {
					return
				}
				cfg := DefaultConfig()
				if configured {
					cfg.ProfilesDir = t.TempDir()
				}
				var serverTLS, clientTLS *tls.Config
				if secure {
					serverTLS, clientTLS = localTLSFixture(t)
				}
				r, address := testRelay(t, cfg, serverTLS)
				c, _, enabled := profileConnect(t, address, clientTLS, 2, "")
				if enabled != 0 {
					t.Fatal("insecure/unconfigured profiles enabled")
				}
				wireWrite(t, c, msgProfileAuth, authPayload(0, 21))
				readProfileState(t, c, profileUnsupported, 0, 0, 0)
				wireWrite(t, c, msgProfileEquip, equipPayload(1, 1, 2))
				readProfileState(t, c, profileUnsupported, 1, 0, 0)
				if r.profiles != nil && r.profiles.count != 0 {
					t.Fatal("disabled auth wrote profile")
				}
			})
		}
	}
}
func TestCosmeticsWireRestartAndPendingReplay(t *testing.T) {
	serverTLS, clientTLS := localTLSFixture(t)
	cfg := DefaultConfig()
	cfg.ProfilesDir = t.TempDir()
	r, address := testRelay(t, cfg, serverTLS)
	c, _, _ := profileConnect(t, address, clientTLS, 2, "")
	wireWrite(t, c, msgProfileAuth, authPayload(0, 22))
	readProfileState(t, c, profileOK, 0, 1, 0)
	wireWrite(t, c, msgProfileEquip, equipPayload(7, 1, 3))
	readProfileState(t, c, profileOK, 7, 2, 3)
	r.Stop()
	_, address = testRelay(t, cfg, serverTLS)
	c, _, _ = profileConnect(t, address, clientTLS, 2, "")
	wireWrite(t, c, msgProfileAuth, authPayload(1, 22))
	state := readProfileState(t, c, profileOK, 0, 2, 3)
	if binary.BigEndian.Uint32(state[15:]) != 7 {
		t.Fatal("AUTH lost last durable request counter")
	}
	wireWrite(t, c, msgProfileEquip, equipPayload(7, 1, 3))
	readProfileState(t, c, profileOK, 7, 2, 3)
	wireWrite(t, c, msgProfileEquip, equipPayload(7, 1, 2))
	readProfileState(t, c, profileConflict, 7, 0, 0)
}
func TestCosmeticsWireRejectsUnsupportedVersionsAndMalformedFrames(t *testing.T) {
	for _, test := range []struct {
		version, activity, kind byte
		body                    []byte
		want                    byte
	}{
		{2, 2, 0, nil, errVersion}, {3, 7, 0, nil, errVersion}, {1, 7, msgProfileAuth, authPayload(0, 23), errActivity},
		{2, 7, msgProfileAuth, []byte{1}, errMalformed}, {2, 7, msgProfileEquip, equipPayload(0, 1, 2), errMalformed},
		{2, 7, msgProfileCaps, []byte{1, 1}, errMalformed}, {2, 7, msgAppearance, []byte{1, 0, 1, 1, 3}, errMalformed},
	} {
		cfg := DefaultConfig()
		_, address := testRelay(t, cfg, nil)
		c, err := net.Dial("tcp", address)
		if err != nil {
			t.Fatal(err)
		}
		defer c.Close()
		b := helloPayload()
		b[0], b[2] = test.version, test.activity
		if test.activity == 7 {
			b[3] = 40
		}
		wireWrite(t, c, msgHello, b)
		kind, payload := wireRead(t, c)
		if test.kind != 0 {
			if kind != msgWelcome {
				t.Fatal("valid hello rejected")
			}
			if test.version == 2 {
				wireRead(t, c)
			}
			wireWrite(t, c, test.kind, test.body)
			kind, payload = wireRead(t, c)
		}
		if kind != msgError || len(payload) != 1 || payload[0] != test.want {
			t.Fatalf("expected protocol error%d got%d %x", test.want, kind, payload)
		}
	}
}

func TestProfileDiskWorkDoesNotHoldWorldOrRelayLocks(t *testing.T) {
	serverTLS, clientTLS := localTLSFixture(t)
	cfg := DefaultConfig()
	cfg.ProfilesDir = t.TempDir()
	r, address := testRelay(t, cfg, serverTLS)
	c, code, _ := profileConnect(t, address, clientTLS, 2, "")
	started, release := make(chan struct{}), make(chan struct{})
	r.profiles.beforeRename = func() error { close(started); <-release; return nil }
	wireWrite(t, c, msgProfileAuth, authPayload(0, 26))
	select {
	case <-started:
	case <-time.After(time.Second):
		t.Fatal("disk transaction did not start")
	}
	unlocked := make(chan struct{})
	go func() {
		r.mu.Lock()
		room := r.rooms[code]
		r.mu.Unlock()
		room.mu.Lock()
		room.mu.Unlock()
		close(unlocked)
	}()
	select {
	case <-unlocked:
		close(release)
	case <-time.After(time.Second):
		close(release)
		t.Fatal("profile disk work held relay or world lock")
	}
	readProfileState(t, c, profileOK, 0, 1, 0)
}
