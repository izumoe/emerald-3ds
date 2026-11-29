package main

import (
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/tls"
	"crypto/x509"
	"crypto/x509/pkix"
	"encoding/binary"
	"io"
	"math/big"
	"net"
	"testing"
	"time"
)

func localTLSFixture(t *testing.T) (*tls.Config, *tls.Config) {
	t.Helper()
	key, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		t.Fatal(err)
	}
	cert := &x509.Certificate{SerialNumber: big.NewInt(1), Subject: pkix.Name{CommonName: "localhost"},
		DNSNames: []string{"localhost"}, NotBefore: time.Now().Add(-time.Minute), NotAfter: time.Now().Add(time.Hour),
		KeyUsage: x509.KeyUsageDigitalSignature, ExtKeyUsage: []x509.ExtKeyUsage{x509.ExtKeyUsageServerAuth},
		BasicConstraintsValid: true, IsCA: true}
	der, err := x509.CreateCertificate(rand.Reader, cert, cert, key.Public(), key)
	if err != nil {
		t.Fatal(err)
	}
	parsed, err := x509.ParseCertificate(der)
	if err != nil {
		t.Fatal(err)
	}
	roots := x509.NewCertPool()
	roots.AddCert(parsed)
	return &tls.Config{MinVersion: tls.VersionTLS12, Certificates: []tls.Certificate{{Certificate: [][]byte{der}, PrivateKey: key}}},
		&tls.Config{MinVersion: tls.VersionTLS12, RootCAs: roots, ServerName: "localhost"}
}

func testRelay(t *testing.T, cfg Config, tlsConfig *tls.Config) (*Relay, string) {
	t.Helper()
	listener, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	relay := NewRelay(cfg)
	done := make(chan error, 1)
	go func() { done <- relay.Serve(listener, tlsConfig) }()
	t.Cleanup(func() {
		stopped := make(chan struct{})
		go func() { relay.Stop(); close(stopped) }()
		select {
		case <-stopped:
		case <-time.After(2 * time.Second):
			t.Error("Stop did not finish within two seconds")
		}
		listener.Close()
		select {
		case <-done:
		case <-time.After(2 * time.Second):
			t.Error("Serve did not finish after Stop")
		}
	})
	return relay, listener.Addr().String()
}

func wireWrite(t *testing.T, conn net.Conn, kind byte, payload []byte) {
	t.Helper()
	data := make([]byte, 3+len(payload))
	binary.BigEndian.PutUint16(data, uint16(1+len(payload)))
	data[2] = kind
	copy(data[3:], payload)
	conn.SetWriteDeadline(time.Now().Add(time.Second))
	for len(data) > 0 {
		n, err := conn.Write(data)
		if err != nil {
			t.Fatal(err)
		}
		data = data[n:]
	}
}

func wireRead(t *testing.T, conn net.Conn) (byte, []byte) {
	t.Helper()
	conn.SetReadDeadline(time.Now().Add(time.Second))
	var prefix [2]byte
	if _, err := io.ReadFull(conn, prefix[:]); err != nil {
		t.Fatal(err)
	}
	n := int(binary.BigEndian.Uint16(prefix[:]))
	if n < 1 || n > 256 {
		t.Fatalf("invalid wire body size %d", n)
	}
	body := make([]byte, n)
	if _, err := io.ReadFull(conn, body); err != nil {
		t.Fatal(err)
	}
	return body[0], body[1:]
}

func helloPayload() []byte {
	payload := make([]byte, 48)
	payload[0], payload[1], payload[2], payload[3] = 1, 0, 2, 2
	for i := 4; i < 36; i++ {
		payload[i] = 'B'
	}
	return payload
}

func TestAdmissionCountsTLSBeforeHandshake(t *testing.T) {
	serverTLS, clientTLS := localTLSFixture(t)
	cfg := DefaultConfig()
	cfg.MaxConnections, cfg.MaxConnectionsPerIP = 1, 1
	cfg.HelloTimeout = 2 * time.Second
	_, address := testRelay(t, cfg, serverTLS)
	first, err := net.Dial("tcp", address)
	if err != nil {
		t.Fatal(err)
	}
	defer first.Close()
	second, err := net.Dial("tcp", address)
	if err != nil {
		t.Fatal(err)
	}
	defer second.Close()
	second.SetReadDeadline(time.Now().Add(500 * time.Millisecond))
	var one [1]byte
	n, err := second.Read(one[:])
	if n != 0 || err == nil {
		t.Fatalf("rejected pre-TLS socket exposed application data: n=%d err=%v", n, err)
	}
	if timeout, ok := err.(net.Error); ok && timeout.Timeout() {
		t.Fatal("second socket stayed open: pending TLS did not consume admission capacity")
	}
	first.SetDeadline(time.Now().Add(time.Second))
	secured := tls.Client(first, clientTLS)
	if err := secured.Handshake(); err != nil {
		t.Fatalf("first admitted TLS connection failed: %v", err)
	}
	wireWrite(t, secured, 1, helloPayload())
	kind, payload := wireRead(t, secured)
	if kind != 2 || len(payload) != 12 {
		t.Fatalf("first admitted client did not receive WELCOME: type=%d size=%d", kind, len(payload))
	}
}

func TestStopClosesIncompleteTLSHandshake(t *testing.T) {
	serverTLS, _ := localTLSFixture(t)
	cfg := DefaultConfig()
	cfg.HelloTimeout = 10 * time.Second
	relay, address := testRelay(t, cfg, serverTLS)
	conn, err := net.Dial("tcp", address)
	if err != nil {
		t.Fatal(err)
	}
	defer conn.Close()
	// Let the accept loop transfer ownership to its handshake worker.
	time.Sleep(20 * time.Millisecond)
	done := make(chan struct{})
	go func() { relay.Stop(); close(done) }()
	select {
	case <-done:
	case <-time.After(time.Second):
		t.Fatal("Stop waited for the ten-second TLS deadline")
	}
	conn.SetReadDeadline(time.Now().Add(time.Second))
	var one [1]byte
	if n, err := conn.Read(one[:]); n != 0 || err == nil {
		t.Fatalf("stopped handshake connection remained open: n=%d err=%v", n, err)
	}
}

func directPeer(t *testing.T, r *Relay) *Peer {
	t.Helper()
	a, b := net.Pipe()
	t.Cleanup(func() { a.Close(); b.Close() })
	return &Peer{relay: r, conn: a, pending: make(map[uint16][22]byte), watchers: make(map[uint16]*Peer), wake: make(chan struct{}, 1), done: make(chan struct{})}
}
func directHello(t *testing.T, r *Relay, activity byte, code string) *Peer {
	t.Helper()
	p := directPeer(t, r)
	b := helloPayload()
	b[2] = activity
	if activity == 7 {
		b[3] = 40
	}
	if code != "" {
		b[1] = 1
		copy(b[40:], code)
	}
	if reason := r.hello(p, b); reason != 0 {
		t.Fatalf("hello rejected: %d", reason)
	}
	return p
}
func TestAdmissionLimitsAndBoundedIPBuckets(t *testing.T) {
	cfg := DefaultConfig()
	cfg.MaxConnections, cfg.MaxConnectionsPerIP, cfg.MaxIPBuckets, cfg.AttemptsPerMinute = 2, 1, 2, 2
	r := NewRelay(cfg)
	a, b, c, d := directPeer(t, r), directPeer(t, r), directPeer(t, r), directPeer(t, r)
	if reason := r.admit(a.conn, "a"); reason != 0 {
		t.Fatal(reason)
	}
	if reason := r.admit(b.conn, "a"); reason != errBusy {
		t.Fatalf("per-IP cap: %d", reason)
	}
	if reason := r.admit(b.conn, "a"); reason != errRate {
		t.Fatalf("failed attempts not rate counted: %d", reason)
	}
	if reason := r.admit(c.conn, "b"); reason != 0 {
		t.Fatal(reason)
	}
	if reason := r.admit(d.conn, "c"); reason != errBusy {
		t.Fatalf("IP bucket bound: %d", reason)
	}
	if len(r.ips) != 2 || len(r.connections) != 2 {
		t.Fatal("admission storage exceeded bounds")
	}
	r.release(a.conn, "a")
	r.wg.Done()
	r.release(c.conn, "b")
	r.wg.Done()
	r.ips["a"].since = time.Now().Add(-2 * time.Minute)
	if reason := r.admit(d.conn, "c"); reason != 0 {
		t.Fatalf("stale bucket not reclaimed: %d", reason)
	}
	if len(r.ips) != 2 {
		t.Fatal("IP bucket reclamation changed bound")
	}
	r.release(d.conn, "c")
	r.wg.Done()
	r.Stop()
	if reason := r.admit(b.conn, "a"); reason != errBusy {
		t.Fatal("admission after Stop")
	}
}

type decodedFrame struct {
	kind    byte
	payload []byte
}

func decodeOutput(t *testing.T, b []byte) []decodedFrame {
	t.Helper()
	var frames []decodedFrame
	for len(b) != 0 {
		if len(b) < 3 {
			t.Fatal("truncated queued frame")
		}
		n := int(binary.BigEndian.Uint16(b))
		if n < 1 || n > maxBody || n+2 > len(b) {
			t.Fatal("invalid queued frame bound")
		}
		frames = append(frames, decodedFrame{b[2], b[3 : 2+n]})
		b = b[2+n:]
	}
	return frames
}
func TestOutputCoalescesSnapshotsAndOrdersControls(t *testing.T) {
	r := NewRelay(DefaultConfig())
	p := directPeer(t, r)
	var state [20]byte
	for id := uint16(1); id <= viewMax; id++ {
		p.send(msgJoin, idBytes(id))
		for seq := uint32(1); seq <= 12; seq++ {
			binary.BigEndian.PutUint32(state[:], seq)
			p.sendPresence(id, state)
		}
	}
	p.discardPresence(3)
	p.send(msgLeft, idBytes(3))
	out, closing := p.output()
	if closing {
		t.Fatal("bounded output closed healthy peer")
	}
	frames := decodeOutput(t, out)
	seen := make(map[uint16]bool)
	batchStarted := false
	for i, f := range frames {
		if f.kind != msgBatch {
			if batchStarted {
				t.Fatal("control appeared after snapshot batch")
			}
			if i < viewMax && f.kind != msgJoin {
				t.Fatal("FIFO joins changed order")
			}
			continue
		}
		batchStarted = true
		if len(f.payload) < 1 || f.payload[0] < 1 || f.payload[0] > 11 || len(f.payload) != 1+22*int(f.payload[0]) {
			t.Fatal("invalid state batch")
		}
		for entry := f.payload[1:]; len(entry) != 0; entry = entry[22:] {
			id := binary.BigEndian.Uint16(entry)
			if id == 3 || seen[id] {
				t.Fatal("departed or duplicate state leaked")
			}
			seen[id] = true
			if binary.BigEndian.Uint32(entry[2:]) != 12 {
				t.Fatal("old coalesced position rendered")
			}
		}
	}
	if len(seen) != viewMax-1 || p.outCount != 0 || len(p.pending) != 0 || p.outBytes != 0 {
		t.Fatal("output did not drain bounded queues")
	}
}
func TestQueueOverflowCloseDoesNotTakeRoomLock(t *testing.T) {
	for _, snapshots := range []bool{false, true} {
		r := NewRelay(DefaultConfig())
		p := directPeer(t, r)
		room := &Room{}
		done := make(chan struct{})
		go func() {
			room.mu.Lock()
			defer room.mu.Unlock()
			defer close(done)
			if snapshots {
				for id := uint16(1); id <= viewMax+1; id++ {
					p.sendPresence(id, [20]byte{})
				}
			} else {
				for i := 0; i <= controlMax; i++ {
					p.send(msgJoin, idBytes(uint16(i+1)))
				}
			}
		}()
		select {
		case <-done:
		case <-time.After(time.Second):
			t.Fatal("queue overflow deadlocked while room locked")
		}
		if !p.closing.Load() {
			t.Fatal("queue overflow did not close slow consumer")
		}
		if p.outCount > controlMax || len(p.pending) > viewMax {
			t.Fatal("queue exceeded bound")
		}
		out, closing := p.output()
		if !closing {
			t.Fatal("closed peer output not terminal")
		}
		frames := decodeOutput(t, out)
		if len(frames) == 0 || frames[len(frames)-1].kind != msgError || frames[len(frames)-1].payload[0] != errBusy {
			t.Fatal("terminal busy error missing")
		}
		for _, frame := range frames {
			if frame.kind == msgBatch {
				t.Fatal("closing peer retained obsolete snapshots")
			}
		}
		if p.send(msgJoin, idBytes(1)) {
			t.Fatal("closed peer accepted more controls")
		}
	}
}
func TestWorldIDsNeverReuseOrWrap(t *testing.T) {
	r := NewRelay(DefaultConfig())
	host := directHello(t, r, 7, "")
	room := host.room
	room.nextID = 65535
	last := directHello(t, r, 7, room.code)
	if last.id != 65535 || room.nextID != 65536 {
		t.Fatal("last valid ID allocation incorrect")
	}
	r.detach(last)
	b := helloPayload()
	b[1], b[2], b[3] = 1, 7, 40
	copy(b[40:], room.code)
	fresh := directPeer(t, r)
	if reason := r.hello(fresh, b); reason != errBusy {
		t.Fatalf("ID exhaustion reused or wrapped an ID: %d", reason)
	}
	if fresh.room != nil || fresh.id != 0 || len(room.peers) != 1 {
		t.Fatal("failed ID allocation modified room")
	}
}
func TestCreatorDepartureDiffersByActivity(t *testing.T) {
	for _, activity := range []byte{2, 7} {
		r := NewRelay(DefaultConfig())
		host := directHello(t, r, activity, "")
		room := host.room
		guest := directHello(t, r, activity, room.code)
		r.detach(host)
		if activity == 7 {
			if guest.closing.Load() || r.rooms[room.code] != room {
				t.Fatal("world creator departure destroyed populated room")
			}
			next := directHello(t, r, 7, room.code)
			if next.id != 3 {
				t.Fatal("world replacement guest reused ID")
			}
			r.detach(next)
			r.detach(guest)
			if r.rooms[room.code] != nil {
				t.Fatal("empty world room not removed")
			}
		} else {
			if !guest.closing.Load() || guest.reason != errHostLeft || r.rooms[room.code] != nil {
				t.Fatal("RFU host departure did not retire session")
			}
		}
	}
}
func TestConcurrentLastDepartureAndJoinNeverOrphansWorld(t *testing.T) {
	for i := 0; i < 200; i++ {
		r := NewRelay(DefaultConfig())
		host := directHello(t, r, 7, "")
		room := host.room
		guest := directPeer(t, r)
		b := helloPayload()
		b[1], b[2], b[3] = 1, 7, 40
		copy(b[40:], room.code)
		start := make(chan struct{})
		result := make(chan byte, 1)
		detached := make(chan struct{})
		go func() { <-start; r.detach(host); close(detached) }()
		go func() { <-start; result <- r.hello(guest, b) }()
		close(start)
		reason := <-result
		<-detached
		if reason == 0 {
			if r.rooms[room.code] != room || room.peers[guest.id] != guest {
				t.Fatal("successful concurrent world join orphaned from registry")
			}
			r.detach(guest)
		} else if reason != errNoRoom {
			t.Fatalf("unexpected concurrent join error: %d", reason)
		}
		if len(r.rooms) != 0 {
			t.Fatal("final departure leaked room")
		}
	}
}
func TestRetiredRFURoomRejectsJoinBeforeRegistryRemoval(t *testing.T) {
	r := NewRelay(DefaultConfig())
	host := directHello(t, r, 2, "")
	room := host.room
	// Model the brief host-detach interval before global registry removal.
	room.mu.Lock()
	room.closed = true
	delete(room.peers, host.id)
	room.mu.Unlock()
	b := helloPayload()
	b[1] = 1
	copy(b[40:], room.code)
	guest := directPeer(t, r)
	if reason := r.hello(guest, b); reason != errNoRoom {
		t.Fatalf("retired hostless RFU accepted join: %d", reason)
	}
	if guest.room != nil || len(room.peers) != 0 {
		t.Fatal("retired RFU join changed membership")
	}
}

type observedWriteConn struct {
	net.Conn
	started chan struct{}
}

func (c *observedWriteConn) Write(b []byte) (int, error) {
	select {
	case c.started <- struct{}{}:
	default:
	}
	return c.Conn.Write(b)
}
func TestSlowWriterShutdownHonorsDrainDeadline(t *testing.T) {
	cfg := DefaultConfig()
	cfg.DrainTimeout = 25 * time.Millisecond
	r := NewRelay(cfg)
	p := directPeer(t, r)
	observed := &observedWriteConn{Conn: p.conn, started: make(chan struct{}, 1)}
	p.conn = observed
	p.send(msgJoin, idBytes(2))
	go p.writeLoop()
	select {
	case <-observed.started:
	case <-time.After(time.Second):
		t.Fatal("writer never started")
	}
	// The other end intentionally never reads: closing must still terminate the writer.
	p.close(errTimeout)
	select {
	case <-p.done:
	case <-time.After(500 * time.Millisecond):
		p.conn.Close()
		t.Fatal("slow writer ignored bounded drain deadline")
	}
	if !p.closing.Load() {
		t.Fatal("writer shutdown lost closing state")
	}
}
func TestAdmissionGlobalCapAcrossDifferentAddresses(t *testing.T) {
	cfg := DefaultConfig()
	cfg.MaxConnections = 1
	r := NewRelay(cfg)
	a, b := directPeer(t, r), directPeer(t, r)
	if reason := r.admit(a.conn, "a"); reason != 0 {
		t.Fatal(reason)
	}
	if reason := r.admit(b.conn, "b"); reason != errBusy {
		t.Fatalf("global cap ignored: %d", reason)
	}
	if r.ips["b"].active != 0 || len(r.connections) != 1 {
		t.Fatal("rejected admission retained connection capacity")
	}
	r.release(a.conn, "a")
	r.wg.Done()
	if reason := r.admit(b.conn, "b"); reason != 0 {
		t.Fatalf("released global capacity not reusable: %d", reason)
	}
	r.release(b.conn, "b")
	r.wg.Done()
}
func TestRollingAdmissionRetainsRecentAttemptsAtWindowBoundary(t *testing.T) {
	cfg := DefaultConfig()
	cfg.AttemptsPerMinute = 2
	r := NewRelay(cfg)
	p := directPeer(t, r)
	now := time.Now()
	r.ips["a"] = &ipBucket{since: now, attempts: 2, attemptTimes: []time.Time{now.Add(-61 * time.Second), now.Add(-time.Second)}}
	if reason := r.admit(p.conn, "a"); reason != 0 {
		t.Fatal(reason)
	}
	r.release(p.conn, "a")
	r.wg.Done()
	if reason := r.admit(p.conn, "a"); reason != errRate {
		t.Fatalf("rolling window discarded recent attempt: %d", reason)
	}
	if len(r.ips["a"].attemptTimes) != 2 {
		t.Fatal("attempt history exceeded bounded quota")
	}
}
func TestPresenceValidationAndSequenceWrap(t *testing.T) {
	good := make([]byte, 20)
	good[7], good[18] = 1, 1
	for _, xy := range []int32{-coordMax, 0, coordMax} {
		binary.BigEndian.PutUint32(good[8:], uint32(xy))
		binary.BigEndian.PutUint32(good[12:], uint32(-xy))
		if !validPresence(good) {
			t.Fatal("legal signed coordinate rejected")
		}
	}
	for _, test := range []struct {
		offset int
		value  byte
	}{{6, 16}, {7, 0}, {7, 5}, {16, 2}, {17, 5}, {18, 2}, {19, 1}} {
		bad := append([]byte{}, good...)
		bad[test.offset] = test.value
		if validPresence(bad) {
			t.Fatalf("invalid state field %d accepted", test.offset)
		}
	}
	for _, xy := range []int32{-coordMax - 1, coordMax + 1} {
		bad := append([]byte{}, good...)
		binary.BigEndian.PutUint32(bad[8:], uint32(xy))
		if validPresence(bad) {
			t.Fatal("coordinate outside bound accepted")
		}
	}
	if validPresence(good[:19]) || validPresence(append(good, 0)) {
		t.Fatal("invalid state size accepted")
	}
	if !sequenceNewer(0, 0xffffffff) || sequenceNewer(1, 1) || sequenceNewer(0xffffffff, 0) || sequenceNewer(0x80000000, 0) {
		t.Fatal("sequence wrap or half-range ordering incorrect")
	}
	for _, test := range []struct{ x, want int32 }{{0, 0}, {-1, -1}, {4095, 0}, {4096, 1}, {-4096, -1}, {-4097, -2}} {
		if floorBin(test.x) != test.want {
			t.Fatalf("signed spatial bin %d", test.x)
		}
	}
}
