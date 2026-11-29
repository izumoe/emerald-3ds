package main

import (
	"bytes"
	"crypto/sha256"
	"crypto/subtle"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"sync"
	"syscall"
	"time"
)

const (
	msgProfileCaps       = 13
	msgProfileAuth       = 14
	msgProfileState      = 15
	msgProfileEquip      = 16
	msgAppearance        = 17
	profileOK       byte = 0
)
const (
	profileBadCredentials byte = 1
	profileStorage        byte = 2
	profileUnknown        byte = 3
	profileNotOwned       byte = 4
	profileConflict       byte = 5
	profileUnsupported    byte = 6
	profileBusy           byte = 7
	maxProfileFile             = 4096
	defaultMaxProfiles         = 100000
)

type profileRecord struct {
	Schema       int    `json:"schema"`
	ID           string `json:"id"`
	SecretHash   string `json:"secret_sha256"`
	Revision     uint32 `json:"revision"`
	Owned        uint32 `json:"owned"`
	Equipped     byte   `json:"equipped"`
	LastRequest  uint32 `json:"last_request"`
	LastExpected uint32 `json:"last_expected"`
	LastPalette  byte   `json:"last_palette"`
}

type ProfileStore struct {
	mu              sync.Mutex
	dir             string
	directory, lock *os.File
	active          map[string]*Peer
	count, limit    int
	closed          bool
	// Test-only fault injection before replacement; production leaves this nil.
	beforeRename  func() error
	syncDirectory func() error
}

func privateFile(path string, flags int) (*os.File, error) {
	fd, err := syscall.Open(path, flags|syscall.O_CLOEXEC|syscall.O_NOFOLLOW, 0600)
	if err != nil {
		return nil, err
	}
	f := os.NewFile(uintptr(fd), path)
	info, err := f.Stat()
	if err != nil || !info.Mode().IsRegular() || info.Mode().Perm()&0077 != 0 {
		f.Close()
		if err != nil {
			return nil, err
		}
		return nil, errors.New("profile file must be regular and private")
	}
	return f, nil
}

func OpenProfileStore(dir string, limit int) (*ProfileStore, error) {
	if limit < 1 {
		return nil, errors.New("profile limit must be positive")
	}
	// Remember newly created ancestors so the directory itself survives power loss,
	// in addition to each later profile-file replacement.
	absolute, err := filepath.Abs(dir)
	if err != nil {
		return nil, err
	}
	var missing []string
	for path := absolute; ; path = filepath.Dir(path) {
		if _, e := os.Lstat(path); e == nil {
			break
		} else if !errors.Is(e, os.ErrNotExist) {
			return nil, e
		}
		missing = append(missing, path)
	}
	if err := os.MkdirAll(dir, 0700); err != nil {
		return nil, err
	}
	for _, path := range missing {
		parent, e := os.Open(filepath.Dir(path))
		if e != nil {
			return nil, e
		}
		e = parent.Sync()
		parent.Close()
		if e != nil {
			return nil, e
		}
	}
	info, err := os.Lstat(dir)
	if err != nil || !info.IsDir() || info.Mode()&os.ModeSymlink != 0 {
		return nil, errors.New("profiles directory must be a real directory")
	}
	if err = os.Chmod(dir, 0700); err != nil {
		return nil, err
	}
	directory, err := os.Open(dir)
	if err != nil {
		return nil, err
	}
	lock, err := privateFile(filepath.Join(dir, ".lock"), syscall.O_RDWR|syscall.O_CREAT)
	if err != nil {
		directory.Close()
		return nil, err
	}
	if err = syscall.Flock(int(lock.Fd()), syscall.LOCK_EX|syscall.LOCK_NB); err != nil {
		lock.Close()
		directory.Close()
		return nil, errors.New("profiles directory already in use")
	}
	s := &ProfileStore{dir: dir, directory: directory, lock: lock, limit: limit, active: make(map[string]*Peer), syncDirectory: directory.Sync}
	scan, err := os.Open(dir)
	if err != nil {
		s.Close()
		return nil, err
	}
	defer scan.Close()
	for {
		names, e := scan.Readdirnames(128)
		for _, name := range names {
			if len(name) == 37 && filepath.Ext(name) == ".json" {
				raw, de := hex.DecodeString(name[:32])
				if de != nil || len(raw) != 16 || hex.EncodeToString(raw) != name[:32] {
					s.Close()
					return nil, errors.New("invalid profile filename")
				}
				s.count++
				if s.count > limit {
					s.Close()
					return nil, errors.New("profile store exceeds configured limit")
				}
			}
		}
		if e == io.EOF {
			break
		}
		if e != nil {
			s.Close()
			return nil, e
		}
	}
	if err = s.syncDirectory(); err != nil {
		s.Close()
		return nil, err
	}
	return s, nil
}
func (s *ProfileStore) Close() {
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.closed {
		return
	}
	s.closed = true
	s.directory.Close()
	syscall.Flock(int(s.lock.Fd()), syscall.LOCK_UN)
	s.lock.Close()
}
func (s *ProfileStore) read(id string) (profileRecord, error) {
	var record profileRecord
	f, err := privateFile(filepath.Join(s.dir, id+".json"), syscall.O_RDONLY)
	if err != nil {
		return record, err
	}
	defer f.Close()
	data, err := io.ReadAll(io.LimitReader(f, maxProfileFile+1))
	if err != nil || len(data) > maxProfileFile {
		return record, errors.New("profile file exceeds bound")
	}
	decoder := json.NewDecoder(bytes.NewReader(data))
	decoder.DisallowUnknownFields()
	if err = decoder.Decode(&record); err != nil {
		return record, err
	}
	if decoder.Decode(new(any)) != io.EOF {
		return record, errors.New("trailing profile data")
	}
	hash, err := hex.DecodeString(record.SecretHash)
	if err != nil || len(hash) != 32 || record.Schema != 1 || record.ID != id || record.Revision == 0 || record.Owned == 0 || record.Owned & ^uint32(15) != 0 || record.Equipped > 3 || record.Owned&(1<<record.Equipped) == 0 {
		return record, errors.New("corrupt profile fields")
	}
	if record.LastRequest == 0 {
		if record.Revision != 1 || record.LastExpected != 0 || record.LastPalette != 0 || record.Equipped != 0 {
			return record, errors.New("corrupt initial profile")
		}
	} else if record.Revision < 2 || record.LastRequest < record.Revision-1 || record.LastExpected != record.Revision-1 || record.LastPalette != record.Equipped {
		return record, errors.New("corrupt profile transaction")
	}
	canonical, _ := json.Marshal(record)
	if !bytes.Equal(bytes.TrimSpace(data), canonical) {
		return record, errors.New("noncanonical or corrupt profile record")
	}
	return record, nil
}
func (s *ProfileStore) write(record profileRecord) (committed bool, err error) {
	data, err := json.Marshal(record)
	if err != nil {
		return false, err
	}
	temp, err := os.CreateTemp(s.dir, ".profile-*")
	if err != nil {
		return false, err
	}
	name := temp.Name()
	defer os.Remove(name)
	defer temp.Close()
	if err = temp.Chmod(0600); err != nil {
		return false, err
	}
	if _, err = temp.Write(data); err != nil {
		return false, err
	}
	if err = temp.Sync(); err != nil {
		return false, err
	}
	if err = temp.Close(); err != nil {
		return false, err
	}
	if s.beforeRename != nil {
		if err = s.beforeRename(); err != nil {
			return false, err
		}
	}
	if err = os.Rename(name, filepath.Join(s.dir, record.ID+".json")); err != nil {
		return false, err
	}
	return true, s.syncDirectory()
}
func profileState(status byte, request uint32, record profileRecord) []byte {
	b := make([]byte, 19)
	b[0], b[1], b[14] = 1, status, record.Equipped
	binary.BigEndian.PutUint32(b[2:], request)
	binary.BigEndian.PutUint32(b[6:], record.Revision)
	binary.BigEndian.PutUint32(b[10:], record.Owned)
	binary.BigEndian.PutUint32(b[15:], record.LastRequest)
	return b
}
func (s *ProfileStore) authenticate(p *Peer, action byte, id [16]byte, secret [32]byte) (profileRecord, byte) {
	s.mu.Lock()
	defer s.mu.Unlock()
	var empty profileRecord
	if s.closed {
		return empty, profileStorage
	}
	key := hex.EncodeToString(id[:])
	if p.profileID != "" && p.profileID != key {
		return empty, profileBusy
	}
	hash := sha256.Sum256(secret[:])
	record, err := s.read(key)
	if errors.Is(err, os.ErrNotExist) {
		if action == 1 {
			return empty, profileUnknown
		}
		if s.count >= s.limit {
			return empty, profileBusy
		}
		record = profileRecord{Schema: 1, ID: key, SecretHash: hex.EncodeToString(hash[:]), Revision: 1, Owned: 15}
		committed, e := s.write(record)
		if committed {
			s.count++
		}
		if e != nil {
			return empty, profileStorage
		}
	} else if err != nil {
		return empty, profileStorage
	}
	stored, _ := hex.DecodeString(record.SecretHash)
	if subtle.ConstantTimeCompare(stored, hash[:]) != 1 {
		return empty, profileBadCredentials
	}
	if holder := s.active[key]; holder != nil && holder != p {
		return empty, profileBusy
	}
	if p.profileID != "" && p.profileID != key {
		return empty, profileBusy
	}
	if s.syncDirectory() != nil {
		return empty, profileStorage
	}
	s.active[key] = p
	p.profileID = key
	return record, profileOK
}
func (s *ProfileStore) equip(p *Peer, request, expected uint32, palette byte) (profileRecord, byte) {
	s.mu.Lock()
	defer s.mu.Unlock()
	var empty profileRecord
	if s.closed {
		return empty, profileStorage
	}
	if p.profileID == "" || s.active[p.profileID] != p {
		return empty, profileBadCredentials
	}
	record, err := s.read(p.profileID)
	if err != nil || s.syncDirectory() != nil {
		return empty, profileStorage
	}
	if request == record.LastRequest && request != 0 {
		if expected == record.LastExpected && palette == record.LastPalette {
			return record, profileOK
		}
		return record, profileConflict
	}
	if request == 0 || request < record.LastRequest || expected != record.Revision || record.Revision == ^uint32(0) {
		return record, profileConflict
	}
	if palette > 3 {
		return record, profileUnsupported
	}
	if record.Owned&(1<<palette) == 0 {
		return record, profileNotOwned
	}
	old := record
	record.Revision++
	record.Equipped = palette
	record.LastRequest = request
	record.LastExpected = expected
	record.LastPalette = palette
	if _, err = s.write(record); err != nil {
		return old, profileStorage
	}
	return record, profileOK
}
func (s *ProfileStore) release(p *Peer) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.active[p.profileID] == p {
		delete(s.active, p.profileID)
	}
	p.profileID = ""
}

func (p *Peer) profilesEnabled() bool { return p.version == 2 && p.secure && p.relay.profiles != nil }
func (p *Peer) allowProfileRequest() bool {
	now := time.Now()
	if p.profileLast.IsZero() {
		p.profileTokens = 4
	} else {
		p.profileTokens += now.Sub(p.profileLast).Seconds() * 2
		if p.profileTokens > 4 {
			p.profileTokens = 4
		}
	}
	p.profileLast = now
	if p.profileTokens < 1 {
		return false
	}
	p.profileTokens--
	return true
}
func (r *Relay) profileMessage(p *Peer, kind byte, b []byte) byte {
	if p.version != 2 || p.room == nil || p.room.activity != 7 {
		return errActivity
	}
	request := uint32(0)
	switch kind {
	case msgProfileAuth:
		if len(b) != 50 || b[0] != 1 || b[1] > 1 {
			return errMalformed
		}
	case msgProfileEquip:
		if len(b) != 10 || b[0] != 1 {
			return errMalformed
		}
		request = binary.BigEndian.Uint32(b[1:])
		if request == 0 {
			return errMalformed
		}
	default:
		return errMalformed
	}
	if !p.profilesEnabled() {
		p.send(msgProfileState, profileState(profileUnsupported, request, profileRecord{}))
		return 0
	}
	if !p.allowProfileRequest() {
		p.send(msgProfileState, profileState(profileBusy, request, profileRecord{}))
		return 0
	}
	var record profileRecord
	var status byte
	if kind == msgProfileAuth {
		var id [16]byte
		var secret [32]byte
		copy(id[:], b[2:18])
		copy(secret[:], b[18:])
		record, status = r.profiles.authenticate(p, b[1], id, secret)
	} else {
		record, status = r.profiles.equip(p, request, binary.BigEndian.Uint32(b[5:]), b[9])
	}
	// All disk operations above run outside global/room locks. Only published palette is shared.
	p.send(msgProfileState, profileState(status, request, record))
	if status == profileOK {
		room := p.room
		room.mu.Lock()
		changed := p.palette != record.Equipped
		p.palette = record.Equipped
		if changed {
			for _, observer := range p.watchers {
				observer.sendAppearance(p)
			}
		}
		room.mu.Unlock()
	}
	return 0
}
func (observer *Peer) sendAppearance(subject *Peer) {
	if observer.version != 2 {
		return
	}
	b := []byte{1, byte(subject.id >> 8), byte(subject.id), 1, subject.palette}
	observer.send(msgAppearance, b)
}
func (r *Relay) profileStartupError() error {
	if r.profileErr != nil {
		return fmt.Errorf("profiles: %w", r.profileErr)
	}
	return nil
}
