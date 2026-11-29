package main

import (
	"bytes"
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"errors"
	"os"
	"path/filepath"
	"sync"
	"testing"
	"time"
)

func testCredentials(seed byte) (id [16]byte, secret [32]byte) {
	for i := range id {
		id[i] = seed + byte(i)
	}
	for i := range secret {
		secret[i] = seed + byte(i) + 32
	}
	return
}
func testProfileStore(t *testing.T, dir string, limit int) *ProfileStore {
	t.Helper()
	s, e := OpenProfileStore(dir, limit)
	if e != nil {
		t.Fatal(e)
	}
	t.Cleanup(s.Close)
	return s
}
func mustAuth(t *testing.T, s *ProfileStore, p *Peer, action, seed byte) profileRecord {
	t.Helper()
	id, key := testCredentials(seed)
	record, status := s.authenticate(p, action, id, key)
	if status != profileOK {
		t.Fatalf("auth status%d", status)
	}
	return record
}
func TestProfilesDurableRestartAndIdempotentEquip(t *testing.T) {
	dir := t.TempDir()
	s := testProfileStore(t, dir, 4)
	p := &Peer{}
	initial := mustAuth(t, s, p, 0, 1)
	if initial.Revision != 1 || initial.Owned != 15 || initial.Equipped != 0 {
		t.Fatal("starter ownership incorrect")
	}
	record, status := s.equip(p, 1, 1, 2)
	if status != profileOK || record.Revision != 2 || record.Equipped != 2 {
		t.Fatal("equip failed")
	}
	first := profileState(status, 1, record)
	replay, status := s.equip(p, 1, 1, 2)
	if !bytes.Equal(first, profileState(status, 1, replay)) {
		t.Fatal("retry did not replay identical response")
	}
	if _, status = s.equip(p, 1, 1, 3); status != profileConflict {
		t.Fatal("changed payload reused transaction ID")
	}
	if _, status = s.equip(p, 2, 1, 3); status != profileConflict {
		t.Fatal("stale expected revision accepted")
	}
	if _, status = s.equip(p, 0, 2, 3); status != profileConflict {
		t.Fatal("zero request accepted")
	}
	s.release(p)
	s.Close()
	s = testProfileStore(t, dir, 4)
	p = &Peer{}
	resumed := mustAuth(t, s, p, 1, 1)
	if resumed.Revision != 2 || resumed.Equipped != 2 {
		t.Fatal("restart lost committed equip")
	}
	replay, status = s.equip(p, 1, 1, 2)
	if !bytes.Equal(first, profileState(status, 1, replay)) {
		t.Fatal("restart lost durable retry response")
	}
	final, status := s.equip(p, 4, 2, 3)
	if status != profileOK || final.Revision != 3 {
		t.Fatal("next transaction failed")
	}
	if _, status = s.equip(p, 1, 1, 2); status != profileConflict {
		t.Fatal("old transaction mutated newer state")
	}
	if _, status = s.equip(p, 5, 3, 4); status != profileUnsupported {
		t.Fatal("unsupported palette accepted")
	}
	if got, status := s.equip(p, 5, 3, 1); status != profileOK || got.Revision != 4 {
		t.Fatal("failed transaction consumed request ID")
	}
}
func TestProfileCredentialsOwnershipAndSingleSession(t *testing.T) {
	s := testProfileStore(t, t.TempDir(), 2)
	p := &Peer{}
	id, key := testCredentials(2)
	if _, status := s.authenticate(p, 1, id, key); status != profileUnknown {
		t.Fatal("unknown resume created account")
	}
	record := mustAuth(t, s, p, 0, 2)
	other := &Peer{}
	wrong := key
	wrong[0] ^= 1
	if _, status := s.authenticate(other, 0, id, wrong); status != profileBadCredentials {
		t.Fatal("bad bearer accepted")
	}
	if _, status := s.authenticate(other, 1, id, key); status != profileBusy {
		t.Fatal("duplicate live profile accepted")
	}
	if _, status := s.authenticate(p, 0, id, key); status != profileOK {
		t.Fatal("same session resume not idempotent")
	}
	nextID, nextKey := testCredentials(3)
	if _, status := s.authenticate(p, 0, nextID, nextKey); status != profileBusy {
		t.Fatal("active session changed identity")
	}
	if s.count != 1 {
		t.Fatal("identity switch created orphan account")
	}
	s.release(p)
	if _, status := s.authenticate(other, 1, id, key); status != profileOK {
		t.Fatal("disconnect did not release account")
	}
	// A semantically valid older ownership mask must still enforce ownership.
	record.Owned = 1
	s.mu.Lock()
	_, err := s.write(record)
	s.mu.Unlock()
	if err != nil {
		t.Fatal(err)
	}
	if _, status := s.equip(other, 1, 1, 2); status != profileNotOwned {
		t.Fatal("unowned palette equipped")
	}
	if _, status := s.equip(&Peer{}, 1, 1, 0); status != profileBadCredentials {
		t.Fatal("unauthenticated equip accepted")
	}
}
func TestProfileAtomicFailureDoesNotAcknowledgeOrMutate(t *testing.T) {
	s := testProfileStore(t, t.TempDir(), 4)
	p := &Peer{}
	record := mustAuth(t, s, p, 0, 4)
	s.beforeRename = func() error { return errors.New("simulated disk failure") }
	if got, status := s.equip(p, 1, 1, 2); status != profileStorage || got.Revision != 1 {
		t.Fatal("uncommitted mutation acknowledged")
	}
	id, _ := testCredentials(4)
	disk, err := s.read(hex.EncodeToString(id[:]))
	if err != nil || disk != record {
		t.Fatal("failed write damaged existing profile")
	}
	names, _ := os.ReadDir(s.dir)
	for _, name := range names {
		if len(name.Name()) >= 9 && name.Name()[:9] == ".profile-" {
			t.Fatal("failed write leaked temp file")
		}
	}
	s.beforeRename = nil
	if got, status := s.equip(p, 1, 1, 2); status != profileOK || got.Revision != 2 {
		t.Fatal("retry after disk error failed")
	}
}
func TestProfileStoreNeverResetsCorruption(t *testing.T) {
	for _, bad := range []string{"{bad", `{"schema":1}`, string(bytes.Repeat([]byte("x"), maxProfileFile+1))} {
		t.Run("corrupt", func(t *testing.T) {
			s := testProfileStore(t, t.TempDir(), 4)
			id, key := testCredentials(5)
			path := filepath.Join(s.dir, hex.EncodeToString(id[:])+".json")
			if err := os.WriteFile(path, []byte(bad), 0600); err != nil {
				t.Fatal(err)
			}
			if _, status := s.authenticate(&Peer{}, 0, id, key); status != profileStorage {
				t.Fatal("corrupt record replaced or accepted")
			}
			data, _ := os.ReadFile(path)
			if string(data) != bad {
				t.Fatal("corrupt record overwritten")
			}
		})
	}
	s := testProfileStore(t, t.TempDir(), 4)
	p := &Peer{}
	record := mustAuth(t, s, p, 0, 6)
	s.release(p)
	record.LastRequest = 2
	record.Revision = 5
	record.LastExpected = 3
	data, _ := json.Marshal(record)
	os.WriteFile(filepath.Join(s.dir, record.ID+".json"), data, 0600)
	id, key := testCredentials(6)
	if _, status := s.authenticate(p, 0, id, key); status != profileStorage {
		t.Fatal("corrupt transaction ledger accepted")
	}
}
func TestProfileStorePermissionsBoundsAndLock(t *testing.T) {
	dir := filepath.Join(t.TempDir(), "profiles")
	s := testProfileStore(t, dir, 1)
	if _, err := OpenProfileStore(dir, 1); err == nil {
		t.Fatal("two stores acquired same directory")
	}
	p := &Peer{}
	record := mustAuth(t, s, p, 0, 7)
	for _, path := range []string{dir, filepath.Join(dir, ".lock"), filepath.Join(dir, record.ID+".json")} {
		info, err := os.Stat(path)
		if err != nil || info.Mode().Perm()&0077 != 0 {
			t.Fatalf("nonprivate path%s", path)
		}
	}
	id, key := testCredentials(8)
	if _, status := s.authenticate(&Peer{}, 0, id, key); status != profileBusy {
		t.Fatal("store exceeded profile count bound")
	}
	s.Close()
	if _, err := OpenProfileStore(dir, 0); err == nil {
		t.Fatal("invalid profile limit accepted")
	}
	s = testProfileStore(t, dir, 1)
	if s.count != 1 {
		t.Fatal("restart lost profile count")
	}
	if _, status := s.authenticate(&Peer{}, 0, id, key); status != profileBusy {
		t.Fatal("restart bypassed count bound")
	}
	link := filepath.Join(t.TempDir(), "link")
	if err := os.Symlink(dir, link); err != nil {
		t.Fatal(err)
	}
	if _, err := OpenProfileStore(link, 2); err == nil {
		t.Fatal("symlink store directory accepted")
	}
}
func TestProfilesDoNotPersistBearerOrFollowLinks(t *testing.T) {
	s := testProfileStore(t, t.TempDir(), 4)
	p := &Peer{}
	record := mustAuth(t, s, p, 0, 9)
	_, secret := testCredentials(9)
	data, err := os.ReadFile(filepath.Join(s.dir, record.ID+".json"))
	if err != nil {
		t.Fatal(err)
	}
	hash := sha256.Sum256(secret[:])
	if !bytes.Contains(data, []byte(hex.EncodeToString(hash[:]))) {
		t.Fatal("digest missing")
	}
	if bytes.Contains(data, secret[:]) || bytes.Contains(data, []byte(hex.EncodeToString(secret[:]))) {
		t.Fatal("raw bearer secret stored")
	}
	id, key := testCredentials(10)
	target := filepath.Join(t.TempDir(), "outside")
	os.WriteFile(target, data, 0600)
	os.Symlink(target, filepath.Join(s.dir, hex.EncodeToString(id[:])+".json"))
	if _, status := s.authenticate(&Peer{}, 0, id, key); status != profileStorage {
		t.Fatal("profile file symlink accepted")
	}
}
func TestConcurrentProfileCreationHasOneActiveOwner(t *testing.T) {
	s := testProfileStore(t, t.TempDir(), 4)
	id, key := testCredentials(11)
	var wg sync.WaitGroup
	results := make(chan byte, 16)
	for i := 0; i < 16; i++ {
		wg.Add(1)
		go func() { defer wg.Done(); _, status := s.authenticate(&Peer{}, 0, id, key); results <- status }()
	}
	wg.Wait()
	close(results)
	successes := 0
	for status := range results {
		if status == profileOK {
			successes++
		} else if status != profileBusy {
			t.Fatalf("unexpected concurrent auth result%d", status)
		}
	}
	if successes != 1 || s.count != 1 || len(s.active) != 1 {
		t.Fatal("concurrent auth duplicated account/session")
	}
}
func TestProfileStateEncoding(t *testing.T) {
	b := profileState(profileConflict, 0x10203040, profileRecord{Revision: 3, Owned: 15, Equipped: 2, LastRequest: 7})
	if len(b) != 19 || b[0] != 1 || b[1] != profileConflict || binary.BigEndian.Uint32(b[2:]) != 0x10203040 || binary.BigEndian.Uint32(b[6:]) != 3 || binary.BigEndian.Uint32(b[10:]) != 15 || b[14] != 2 || binary.BigEndian.Uint32(b[15:]) != 7 {
		t.Fatal("STATE wire offsets changed")
	}
}

func TestProfilePostRenameSyncFailureCannotBeAcknowledgedByRetry(t *testing.T) {
	for _, create := range []bool{true, false} {
		t.Run(map[bool]string{true: "create", false: "equip"}[create], func(t *testing.T) {
			s := testProfileStore(t, t.TempDir(), 4)
			p := &Peer{}
			id, key := testCredentials(12)
			if !create {
				mustAuth(t, s, p, 0, 12)
			}
			syncCalls := 0
			s.syncDirectory = func() error {
				syncCalls++
				if !create && syncCalls == 1 {
					return nil
				}
				return errors.New("simulated directory fsync failure")
			}
			if create {
				if _, status := s.authenticate(p, 0, id, key); status != profileStorage {
					t.Fatal("create acknowledged failed directory fsync")
				}
				if s.count != 1 || len(s.active) != 0 {
					t.Fatal("post-rename create accounting wrong")
				}
				if _, status := s.authenticate(p, 1, id, key); status != profileStorage {
					t.Fatal("create retry bypassed durability barrier")
				}
			} else {
				if _, status := s.equip(p, 1, 1, 2); status != profileStorage {
					t.Fatal("equip acknowledged failed directory fsync")
				}
				if _, status := s.equip(p, 1, 1, 2); status != profileStorage {
					t.Fatal("equip retry bypassed durability barrier")
				}
				if _, status := s.equip(p, 1, 1, 3); status != profileStorage {
					t.Fatal("conflict exposed unconfirmed durable counter")
				}
				record, err := s.read(p.profileID)
				if err != nil || record.Revision != 2 || record.LastRequest != 1 {
					t.Fatal("test did not reach post-rename failure")
				}
			}
			s.syncDirectory = s.directory.Sync
			if create {
				if record, status := s.authenticate(p, 1, id, key); status != profileOK || record.Revision != 1 {
					t.Fatal("create did not recover after durable sync")
				}
			} else {
				if record, status := s.equip(p, 1, 1, 2); status != profileOK || record.Revision != 2 {
					t.Fatal("equip did not replay after durable sync")
				}
			}
		})
	}
}

func TestProfileRejectsDuplicateFieldsAndImpossibleRequestHistory(t *testing.T) {
	for _, duplicate := range []bool{true, false} {
		s := testProfileStore(t, t.TempDir(), 4)
		p := &Peer{}
		record := mustAuth(t, s, p, 0, 25)
		s.release(p)
		record.Revision = 4
		record.LastExpected = 3
		record.LastRequest = 2
		if duplicate {
			record.Revision = 1
			record.LastExpected = 0
			record.LastRequest = 0
		}
		data, _ := json.Marshal(record)
		if duplicate {
			data = append([]byte(`{"revision":1,`), data[1:]...)
		}
		os.WriteFile(filepath.Join(s.dir, record.ID+".json"), data, 0600)
		id, key := testCredentials(25)
		if _, status := s.authenticate(p, 0, id, key); status != profileStorage {
			t.Fatal("corrupt request history or duplicate field accepted")
		}
	}
}

func TestProfileRequestRateHasBoundedBurstAndRefill(t *testing.T) {
	p := &Peer{}
	for i := 0; i < 4; i++ {
		if !p.allowProfileRequest() {
			t.Fatal("initial bounded burst rejected")
		}
	}
	if p.allowProfileRequest() {
		t.Fatal("profile request burst unbounded")
	}
	p.profileLast = p.profileLast.Add(-1500 * time.Millisecond)
	if !p.allowProfileRequest() {
		t.Fatal("profile token bucket did not refill")
	}
	// Long idle periods refill only to the fixed burst ceiling.
	p.profileLast = p.profileLast.Add(-1000 * time.Second)
	for i := 0; i < 4; i++ {
		if !p.allowProfileRequest() {
			t.Fatal("idle refill did not restore bounded burst")
		}
	}
	if p.allowProfileRequest() {
		t.Fatal("idle refill exceeded burst ceiling")
	}
}
