package main

import (
	"crypto/rand"
	"crypto/tls"
	"encoding/binary"
	"errors"
	"io"
	"math"
	"net"
	"os"
	"runtime"
	"sort"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"syscall"
	"time"
)

const (
	msgHello     = 1
	msgWelcome   = 2
	msgJoin      = 3
	msgAdvert    = 4
	msgData      = 5
	msgLeft      = 6
	msgError     = 7
	msgPing      = 8
	msgPong      = 9
	msgLeave     = 10
	msgPresence  = 11
	msgBatch     = 12
	errMalformed = 1
	errVersion   = 2
	errNoRoom    = 3
	errFull      = 4
	errBuild     = 5
	errRules     = 6
	errActivity  = 7
	errRate      = 8
	errTimeout   = 9
	errHostLeft  = 10
	errBusy      = 11
	errExpired   = 12
	errCapacity  = 13
	maxBody      = 256
	viewMax      = 40
	controlMax   = 256
	coordMax     = 65535 * 256
	alphabet     = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
)

type Config struct {
	ProfilesDir                                                                                   string
	MaxProfiles                                                                                   int
	MaxConnections, WorldCapacity, MaxConnectionsPerIP, AttemptsPerMinute, MaxIPBuckets, MaxRooms int
	HelloTimeout, IdleTimeout, Heartbeat, DrainTimeout, CodeTTL                                   time.Duration
	InterestHz, MessagesPerSecond, MessageBurst                                                   float64
}

func DefaultConfig() Config {
	return Config{MaxConnections: 5000, WorldCapacity: 5000, MaxConnectionsPerIP: 16, AttemptsPerMinute: 60, MaxIPBuckets: 8192, MaxRooms: 128, HelloTimeout: 5 * time.Second, IdleTimeout: 30 * time.Second, Heartbeat: 10 * time.Second, DrainTimeout: 2 * time.Second, CodeTTL: time.Hour, InterestHz: 5, MessagesPerSecond: 512, MessageBurst: 1024, MaxProfiles: defaultMaxProfiles}
}

type ipBucket struct {
	active, attempts int
	since            time.Time
	attemptTimes     []time.Time
}
type binKey struct {
	group, number byte
	x, y          int32
}
type bin struct {
	ids   []uint16
	slots map[uint16]int
}
type Room struct {
	mu                  sync.Mutex
	closed              bool // RFU rooms retire as soon as their host departs.
	code                string
	activity, requested byte
	capacity            int
	build               [32]byte
	rules               uint32
	created             time.Time
	peers               map[uint16]*Peer
	nextID              uint32
	bins                map[binKey]*bin
	tick                uint64
}
type Peer struct {
	version              byte
	secure               bool
	palette              byte   // protected by room.mu
	profileID            string // owned by the reader goroutine; store.mu protects active ownership
	profileLast          time.Time
	profileTokens        float64
	relay                *Relay
	conn                 net.Conn
	ip                   string
	room                 *Room
	id                   uint16
	advert               [27]byte
	hasAdvert            bool
	snapshot             [20]byte
	hasSnapshot, indexed bool
	key                  binKey
	x, y                 int32
	watchers             map[uint16]*Peer
	view                 [viewMax]uint16
	viewSeq              [viewMax]uint32
	viewHave             [viewMax]bool
	viewCount            int
	outMu                sync.Mutex
	controls             [controlMax][]byte
	outHead, outCount    int
	outBytes             int
	pending              map[uint16][22]byte
	wake                 chan struct{}
	done                 chan struct{}
	closing              atomic.Bool
	closeOnce            sync.Once
	reason               byte
}
type metrics struct {
	mu                                           sync.Mutex
	started                                      time.Time
	cpuBaseline                                  float64
	ticks                                        uint64
	tickMS, lagMS                                []float64
	maxQueue, maxPending, maxView, maxQueueBytes atomic.Uint64
	candidates                                   atomic.Uint64
}
type Relay struct {
	profiles    *ProfileStore
	profileErr  error
	cfg         Config
	mu          sync.Mutex
	rooms       map[string]*Room
	peers       map[*Peer]struct{}
	connections map[net.Conn]struct{}
	ips         map[string]*ipBucket
	listener    net.Listener
	stopped     bool
	stop        chan struct{}
	wg          sync.WaitGroup
	metrics     metrics
	offsets     [][2]int32
}

func NewRelay(cfg Config) *Relay {
	r := &Relay{cfg: cfg, rooms: make(map[string]*Room), peers: make(map[*Peer]struct{}), connections: make(map[net.Conn]struct{}), ips: make(map[string]*ipBucket), stop: make(chan struct{})}
	if cfg.ProfilesDir != "" {
		r.profiles, r.profileErr = OpenProfileStore(cfg.ProfilesDir, cfg.MaxProfiles)
	}
	for x := int32(-2); x <= 2; x++ {
		for y := int32(-2); y <= 2; y++ {
			r.offsets = append(r.offsets, [2]int32{x, y})
		}
	}
	sort.Slice(r.offsets, func(i, j int) bool {
		a, b := r.offsets[i], r.offsets[j]
		d, e := a[0]*a[0]+a[1]*a[1], b[0]*b[0]+b[1]*b[1]
		if d != e {
			return d < e
		}
		if a[0] != b[0] {
			return a[0] < b[0]
		}
		return a[1] < b[1]
	})
	r.ResetMetrics()
	return r
}
func maximum(a *atomic.Uint64, n int) {
	for old := a.Load(); uint64(n) > old; old = a.Load() {
		if a.CompareAndSwap(old, uint64(n)) {
			return
		}
	}
}
func packet(kind byte, payload []byte) []byte {
	out := make([]byte, len(payload)+3)
	binary.BigEndian.PutUint16(out, uint16(len(payload)+1))
	out[2] = kind
	copy(out[3:], payload)
	return out
}
func readFrame(c net.Conn) (byte, []byte, error) {
	var h [2]byte
	if _, e := io.ReadFull(c, h[:]); e != nil {
		return 0, nil, e
	}
	n := int(binary.BigEndian.Uint16(h[:]))
	if n < 1 || n > maxBody {
		return 0, nil, errors.New("frame bounds")
	}
	body := make([]byte, n)
	if _, e := io.ReadFull(c, body); e != nil {
		return 0, nil, e
	}
	return body[0], body[1:], nil
}
func idBytes(id uint16) []byte { return []byte{byte(id >> 8), byte(id)} }
func validCode(code []byte) bool {
	if len(code) != 8 {
		return false
	}
	for _, c := range code {
		if !strings.ContainsRune(alphabet, rune(c)) {
			return false
		}
	}
	return true
}
func newCode() (string, error) {
	var b [8]byte
	if _, e := rand.Read(b[:]); e != nil {
		return "", e
	}
	for i := range b {
		b[i] = alphabet[int(b[i])%len(alphabet)]
	}
	return string(b[:]), nil
}
func sequenceNewer(a, b uint32) bool { d := a - b; return d != 0 && d < 0x80000000 }

func (r *Relay) admit(c net.Conn, ip string) byte {
	r.mu.Lock()
	defer r.mu.Unlock()
	now := time.Now()
	if r.stopped {
		return errBusy
	}
	b := r.ips[ip]
	if b == nil {
		if len(r.ips) >= r.cfg.MaxIPBuckets {
			for k, v := range r.ips {
				if v.active == 0 && now.Sub(v.since) >= time.Minute {
					delete(r.ips, k)
				}
			}
		}
		if len(r.ips) >= r.cfg.MaxIPBuckets {
			return errBusy
		}
		b = &ipBucket{since: now}
		r.ips[ip] = b
	}
	first := 0
	for first < len(b.attemptTimes) && now.Sub(b.attemptTimes[first]) >= time.Minute {
		first++
	}
	if first > 0 {
		copy(b.attemptTimes, b.attemptTimes[first:])
		b.attemptTimes = b.attemptTimes[:len(b.attemptTimes)-first]
	}
	b.attempts = len(b.attemptTimes)
	if b.attempts >= r.cfg.AttemptsPerMinute {
		return errRate
	}
	b.attemptTimes = append(b.attemptTimes, now)
	b.since = now
	b.attempts++
	if len(r.connections) >= r.cfg.MaxConnections || b.active >= r.cfg.MaxConnectionsPerIP {
		return errBusy
	}
	b.active++
	r.connections[c] = struct{}{}
	r.wg.Add(1)
	return 0
}
func (r *Relay) release(c net.Conn, ip string) {
	r.mu.Lock()
	delete(r.connections, c)
	if b := r.ips[ip]; b != nil && b.active > 0 {
		b.active--
	}
	r.mu.Unlock()
}
func (r *Relay) Serve(l net.Listener, tlsConfig *tls.Config) error {
	if err := r.profileStartupError(); err != nil {
		l.Close()
		return err
	}
	r.mu.Lock()
	if r.listener != nil || r.stopped {
		r.mu.Unlock()
		l.Close()
		return errors.New("relay already served")
	}
	r.listener = l
	r.wg.Add(1)
	r.mu.Unlock()
	go func() { defer r.wg.Done(); r.interestLoop() }()
	for {
		raw, e := l.Accept()
		if e != nil {
			select {
			case <-r.stop:
				return nil
			default:
				return e
			}
		}
		ip, _, e := net.SplitHostPort(raw.RemoteAddr().String())
		if e != nil {
			raw.Close()
			continue
		}
		if reason := r.admit(raw, ip); reason != 0 {
			if tlsConfig == nil {
				raw.SetWriteDeadline(time.Now().Add(100 * time.Millisecond))
				raw.Write(packet(msgError, []byte{reason}))
			}
			raw.Close()
			continue
		}
		go func(c net.Conn) {
			defer r.wg.Done()
			defer r.release(c, ip)
			defer c.Close()
			transport := c
			if tlsConfig != nil {
				secure := tls.Server(c, tlsConfig)
				secure.SetDeadline(time.Now().Add(r.cfg.HelloTimeout))
				if secure.Handshake() != nil {
					return
				}
				secure.SetDeadline(time.Time{})
				transport = secure
			}
			r.handle(transport, ip)
		}(raw)
	}
}
func (r *Relay) Stop() {
	r.mu.Lock()
	if r.stopped {
		r.mu.Unlock()
		return
	}
	r.stopped = true
	close(r.stop)
	l := r.listener
	conns := make([]net.Conn, 0, len(r.connections))
	for c := range r.connections {
		conns = append(conns, c)
	}
	r.mu.Unlock()
	if l != nil {
		l.Close()
	}
	for _, c := range conns {
		c.Close()
	}
	r.wg.Wait()
	if r.profiles != nil {
		r.profiles.Close()
	}
}

func (p *Peer) wakeWriter() {
	select {
	case p.wake <- struct{}{}:
	default:
	}
}
func (p *Peer) send(kind byte, payload []byte) bool {
	if p.closing.Load() {
		return false
	}
	data := packet(kind, payload)
	p.outMu.Lock()
	if p.closing.Load() {
		p.outMu.Unlock()
		return false
	}
	if p.outCount == controlMax {
		p.outMu.Unlock()
		p.close(errBusy)
		return false
	}
	p.controls[(p.outHead+p.outCount)%controlMax] = data
	p.outCount++
	p.outBytes += len(data)
	maximum(&p.relay.metrics.maxQueueBytes, p.outBytes+len(p.pending)*22+((len(p.pending)+10)/11)*4)
	maximum(&p.relay.metrics.maxQueue, p.outCount)
	p.outMu.Unlock()
	p.wakeWriter()
	return true
}
func (p *Peer) sendPresence(id uint16, snapshot [20]byte) {
	if p.closing.Load() {
		return
	}
	var entry [22]byte
	binary.BigEndian.PutUint16(entry[:], id)
	copy(entry[2:], snapshot[:])
	p.outMu.Lock()
	if !p.closing.Load() {
		if _, exists := p.pending[id]; exists || len(p.pending) < viewMax {
			p.pending[id] = entry
			maximum(&p.relay.metrics.maxQueueBytes, p.outBytes+len(p.pending)*22+((len(p.pending)+10)/11)*4)
			maximum(&p.relay.metrics.maxPending, len(p.pending))
		} else {
			p.outMu.Unlock()
			p.close(errBusy)
			return
		}
	}
	p.outMu.Unlock()
	p.wakeWriter()
}
func (p *Peer) discardPresence(id uint16) { p.outMu.Lock(); delete(p.pending, id); p.outMu.Unlock() }
func (p *Peer) close(reason byte) {
	p.closeOnce.Do(func() {
		p.outMu.Lock()
		p.reason = reason
		p.closing.Store(true)
		p.outMu.Unlock()
		p.conn.SetReadDeadline(time.Now())
		p.wakeWriter()
	})
}
func (p *Peer) output() ([]byte, bool) {
	p.outMu.Lock()
	defer p.outMu.Unlock()
	closing := p.closing.Load()
	if p.outCount == 0 && len(p.pending) == 0 && !closing {
		return nil, false
	}
	out := make([]byte, 0, 2048)
	for p.outCount > 0 {
		data := p.controls[p.outHead]
		p.controls[p.outHead] = nil
		p.outHead = (p.outHead + 1) % controlMax
		p.outCount--
		out = append(out, data...)
	}
	if !closing {
		var entries [viewMax][22]byte
		n := 0
		for _, entry := range p.pending {
			entries[n] = entry
			n++
		}
		for offset := 0; offset < n; offset += 11 {
			end := offset + 11
			if end > n {
				end = n
			}
			body := make([]byte, 1+(end-offset)*22)
			body[0] = byte(end - offset)
			for i := offset; i < end; i++ {
				copy(body[1+(i-offset)*22:], entries[i][:])
			}
			out = append(out, packet(msgBatch, body)...)
		}
	}
	clear(p.pending)
	p.outBytes = 0
	if closing && p.reason != 0 {
		out = append(out, packet(msgError, []byte{p.reason})...)
		p.reason = 0
	}
	return out, closing
}
func (p *Peer) writeLoop() {
	defer close(p.done)
	defer p.conn.Close()
	heartbeat := time.NewTicker(p.relay.cfg.Heartbeat)
	defer heartbeat.Stop()
	for {
		select {
		case <-p.wake:
		case <-heartbeat.C:
			p.send(msgPing, nil)
		}
		for {
			data, closing := p.output()
			if len(data) > 0 {
				p.conn.SetWriteDeadline(time.Now().Add(p.relay.cfg.DrainTimeout))
				for len(data) > 0 {
					n, e := p.conn.Write(data)
					if e != nil || n == 0 {
						return
					}
					data = data[n:]
				}
			}
			if closing {
				return
			}
			p.outMu.Lock()
			more := p.outCount > 0 || len(p.pending) > 0
			p.outMu.Unlock()
			if !more {
				break
			}
		}
	}
}
func (r *Relay) handle(c net.Conn, ip string) {
	p := &Peer{relay: r, conn: c, ip: ip, pending: make(map[uint16][22]byte, viewMax), wake: make(chan struct{}, 1), done: make(chan struct{}), watchers: make(map[uint16]*Peer)}
	if secure, ok := c.(*tls.Conn); ok {
		p.secure = secure.ConnectionState().HandshakeComplete
	}
	go p.writeLoop()
	reason := byte(0)
	defer func() {
		r.detach(p)
		if r.profiles != nil {
			r.profiles.release(p)
		}
		r.mu.Lock()
		delete(r.peers, p)
		r.mu.Unlock()
		p.close(reason)
		select {
		case <-p.done:
		case <-time.After(r.cfg.DrainTimeout + time.Second):
			c.Close()
			<-p.done
		}
	}()
	c.SetReadDeadline(time.Now().Add(r.cfg.HelloTimeout))
	kind, body, e := readFrame(c)
	if e != nil {
		if _, ok := e.(net.Error); ok {
			reason = errTimeout
		} else if !errors.Is(e, io.EOF) && !errors.Is(e, io.ErrUnexpectedEOF) {
			reason = errMalformed
		}
		return
	}
	if kind != msgHello {
		reason = errMalformed
		return
	}
	if reason = r.hello(p, body); reason != 0 {
		return
	}
	r.mu.Lock()
	r.peers[p] = struct{}{}
	r.mu.Unlock()
	tokens, last := r.cfg.MessageBurst, time.Now()
	for !p.closing.Load() {
		c.SetReadDeadline(time.Now().Add(r.cfg.IdleTimeout))
		kind, body, e = readFrame(c)
		if e != nil {
			if timeout, ok := e.(net.Error); ok && timeout.Timeout() {
				reason = errTimeout
			} else if !errors.Is(e, io.EOF) && !errors.Is(e, io.ErrUnexpectedEOF) {
				reason = errMalformed
			}
			return
		}
		now := time.Now()
		tokens += now.Sub(last).Seconds() * r.cfg.MessagesPerSecond
		if tokens > r.cfg.MessageBurst {
			tokens = r.cfg.MessageBurst
		}
		last = now
		if tokens < 1 {
			reason = errRate
			return
		}
		tokens--
		if kind == msgLeave && len(body) == 0 {
			return
		}
		if reason = r.message(p, kind, body); reason != 0 {
			return
		}
	}
}
func (r *Relay) hello(p *Peer, b []byte) byte {
	if len(b) != 48 {
		return errMalformed
	}
	if b[0] != 1 && !(b[0] == 2 && b[2] == 7) {
		return errVersion
	}
	p.version = b[0]
	action, activity, capacity := b[1], b[2], b[3]
	if action > 1 || activity > 7 || (activity == 7 && capacity != 40) || (activity != 7 && (capacity < 2 || capacity > 5)) {
		return errMalformed
	}
	var build [32]byte
	copy(build[:], b[4:36])
	rules := binary.BigEndian.Uint32(b[36:40])
	code := string(b[40:48])
	var room *Room
	r.mu.Lock()
	if r.stopped {
		r.mu.Unlock()
		return errBusy
	}
	if action == 0 {
		if code != string(make([]byte, 8)) {
			r.mu.Unlock()
			return errMalformed
		}
		if len(r.rooms) >= r.cfg.MaxRooms {
			r.mu.Unlock()
			return errBusy
		}
		for {
			var e error
			code, e = newCode()
			if e != nil {
				r.mu.Unlock()
				return errBusy
			}
			if r.rooms[code] == nil {
				break
			}
		}
		actual := int(capacity)
		if activity == 7 {
			actual = r.cfg.WorldCapacity
		}
		room = &Room{code: code, activity: activity, requested: capacity, capacity: actual, build: build, rules: rules, created: time.Now(), peers: make(map[uint16]*Peer), nextID: 2, bins: make(map[binKey]*bin)}
		r.rooms[code] = room
	} else {
		if !validCode(b[40:48]) {
			r.mu.Unlock()
			return errMalformed
		}
		room = r.rooms[code]
		if room == nil {
			r.mu.Unlock()
			return errNoRoom
		}
	}
	room.mu.Lock()
	r.mu.Unlock()
	defer room.mu.Unlock()
	if room.closed {
		return errNoRoom
	}
	if action == 1 {
		if time.Since(room.created) >= r.cfg.CodeTTL {
			return errExpired
		}
		if room.build != build {
			return errBuild
		}
		if room.rules != rules {
			return errRules
		}
		if room.activity != activity {
			return errActivity
		}
		if activity != 7 && room.requested != capacity {
			return errCapacity
		}
		if len(room.peers) >= room.capacity {
			return errFull
		}
		if room.nextID > 65535 {
			return errBusy
		}
		p.id = uint16(room.nextID)
		room.nextID++
	} else {
		p.id = 1
	}
	p.room = room
	welcome := make([]byte, 12)
	binary.BigEndian.PutUint16(welcome, p.id)
	binary.BigEndian.PutUint16(welcome[2:], 1)
	copy(welcome[4:], code)
	p.send(msgWelcome, welcome)
	if p.version == 2 {
		enabled := byte(0)
		if p.profilesEnabled() {
			enabled = 1
		}
		p.send(msgProfileCaps, []byte{1, enabled})
	}
	if activity != 7 {
		for _, other := range room.peers {
			p.send(msgJoin, idBytes(other.id))
			if other.hasAdvert {
				payload := append(idBytes(other.id), other.advert[:]...)
				p.send(msgAdvert, payload)
			}
			other.send(msgJoin, idBytes(p.id))
		}
	}
	room.peers[p.id] = p
	return 0
}
func validPresence(b []byte) bool {
	if len(b) != 20 {
		return false
	}
	x, y := int32(binary.BigEndian.Uint32(b[8:12])), int32(binary.BigEndian.Uint32(b[12:16]))
	return b[6] <= 15 && b[7] >= 1 && b[7] <= 4 && x >= -coordMax && x <= coordMax && y >= -coordMax && y <= coordMax && b[16] <= 1 && b[17] <= 4 && b[18] <= 1 && b[19] == 0
}
func (r *Relay) message(p *Peer, kind byte, b []byte) byte {
	if kind == msgProfileAuth || kind == msgProfileEquip {
		return r.profileMessage(p, kind, b)
	}
	room := p.room
	if room == nil {
		return errMalformed
	}
	room.mu.Lock()
	defer room.mu.Unlock()
	if room.activity == 7 && (kind == msgAdvert || kind == msgData) || room.activity != 7 && kind == msgPresence {
		return errActivity
	}
	switch kind {
	case msgAdvert:
		if len(b) != 27 || b[0] > 1 || (b[1] > 3 && b[1] != 255) || b[2] > 1 {
			return errMalformed
		}
		copy(p.advert[:], b)
		p.hasAdvert = true
		for _, other := range room.peers {
			if other != p {
				other.send(msgAdvert, append(idBytes(p.id), b...))
			}
		}
	case msgData:
		if len(b) < 3 || len(b) > 162 {
			return errMalformed
		}
		id := binary.BigEndian.Uint16(b)
		other := room.peers[id]
		if other == p {
			return errMalformed
		}
		if other == nil || other.closing.Load() {
			if id >= 2 && uint32(id) < room.nextID {
				return 0
			}
			return errMalformed
		}
		other.send(msgData, append(idBytes(p.id), b[2:]...))
	case msgPresence:
		if !validPresence(b) {
			return errMalformed
		}
		sequence := binary.BigEndian.Uint32(b)
		if p.hasSnapshot && !sequenceNewer(sequence, binary.BigEndian.Uint32(p.snapshot[:])) {
			return 0
		}
		copy(p.snapshot[:], b)
		p.hasSnapshot = true
		r.indexPresence(p)
	case msgPing:
		if len(b) != 0 {
			return errMalformed
		}
		p.send(msgPong, nil)
	case msgPong:
		if len(b) != 0 {
			return errMalformed
		}
	default:
		return errMalformed
	}
	return 0
}
func floorBin(x int32) int32 {
	const width = 16 * 256
	if x < 0 {
		return (x - width + 1) / width
	}
	return x / width
}
func (r *Relay) removeBin(p *Peer) {
	if !p.indexed {
		return
	}
	bucket := p.room.bins[p.key]
	if bucket != nil {
		index, ok := bucket.slots[p.id]
		if ok {
			last := bucket.ids[len(bucket.ids)-1]
			bucket.ids[index] = last
			bucket.slots[last] = index
			bucket.ids = bucket.ids[:len(bucket.ids)-1]
			delete(bucket.slots, p.id)
			if len(bucket.ids) == 0 {
				delete(p.room.bins, p.key)
			}
		}
	}
	p.indexed = false
}
func (r *Relay) indexPresence(p *Peer) {
	b := p.snapshot
	p.x = int32(binary.BigEndian.Uint32(b[8:12]))
	p.y = int32(binary.BigEndian.Uint32(b[12:16]))
	key := binKey{b[4], b[5], floorBin(p.x), floorBin(p.y)}
	visible := b[18] != 0
	if p.indexed && (!visible || key != p.key) {
		r.removeBin(p)
	}
	if visible && !p.indexed {
		bucket := p.room.bins[key]
		if bucket == nil {
			bucket = &bin{slots: make(map[uint16]int)}
			p.room.bins[key] = bucket
		}
		bucket.slots[p.id] = len(bucket.ids)
		bucket.ids = append(bucket.ids, p.id)
		p.key = key
		p.indexed = true
	}
}

type candidate struct {
	distance int64
	id       uint16
}

func better(a, b candidate) bool {
	if a.distance != b.distance {
		return a.distance < b.distance
	}
	return a.id < b.id
}
func (r *Relay) nearby(p *Peer) ([viewMax]uint16, int) {
	var result [viewMax]uint16
	if !p.indexed {
		return result, 0
	}
	var top [viewMax]candidate
	n, considered := 0, 0
	const radius = int64(24 * 256)
	const unit = int64(16 * 256)
	for _, offset := range r.offsets {
		key := binKey{p.key.group, p.key.number, p.key.x + offset[0], p.key.y + offset[1]}
		bucket := p.room.bins[key]
		if bucket == nil {
			continue
		}
		dx := max(int64(key.x)*unit-int64(p.x), int64(p.x)-int64(key.x+1)*unit, 0)
		dy := max(int64(key.y)*unit-int64(p.y), int64(p.y)-int64(key.y+1)*unit, 0)
		if dx*dx+dy*dy > radius*radius {
			continue
		}
		count := min(len(bucket.ids), 64, 256-considered)
		start := int(uint32(p.id) * 0x9e3779b1 % uint32(len(bucket.ids)))
		for k := 0; k < count; k++ {
			considered++
			id := bucket.ids[(start+k)%len(bucket.ids)]
			if id == p.id {
				continue
			}
			other := p.room.peers[id]
			if other == nil || other.closing.Load() {
				continue
			}
			dx, dy := int64(other.x)-int64(p.x), int64(other.y)-int64(p.y)
			value := candidate{dx*dx + dy*dy, id}
			if value.distance > radius*radius {
				continue
			}
			if n < viewMax {
				top[n] = value
				child := n
				n++
				for child > 0 {
					parent := (child - 1) / 2
					if !better(top[parent], top[child]) {
						break
					}
					top[parent], top[child] = top[child], top[parent]
					child = parent
				}
			} else if better(value, top[0]) {
				top[0] = value
				parent := 0
				for {
					child := parent*2 + 1
					if child >= n {
						break
					}
					if child+1 < n && better(top[child], top[child+1]) {
						child++
					}
					if !better(top[parent], top[child]) {
						break
					}
					top[parent], top[child] = top[child], top[parent]
					parent = child
				}
			}
		}
		if considered >= 256 {
			break
		}
	}
	r.metrics.candidates.Add(uint64(considered))
	for i := 0; i < n; i++ {
		result[i] = top[i].id
	}
	sort.Slice(result[:n], func(i, j int) bool { return result[i] < result[j] })
	return result, n
}
func removeView(observer *Peer, id uint16) {
	for i := 0; i < observer.viewCount; i++ {
		if observer.view[i] == id {
			copy(observer.view[i:], observer.view[i+1:observer.viewCount])
			copy(observer.viewSeq[i:], observer.viewSeq[i+1:observer.viewCount])
			copy(observer.viewHave[i:], observer.viewHave[i+1:observer.viewCount])
			observer.viewCount--
			observer.discardPresence(id)
			observer.send(msgLeft, idBytes(id))
			return
		}
	}
}
func (r *Relay) updateView(p *Peer) {
	selected, count := r.nearby(p)
	var sequences [viewMax]uint32
	var known [viewMax]bool
	for i := 0; i < p.viewCount; i++ {
		id := p.view[i]
		present := false
		for j := 0; j < count; j++ {
			if selected[j] == id {
				present = true
				sequences[j] = p.viewSeq[i]
				known[j] = p.viewHave[i]
				break
			}
		}
		if !present {
			if other := p.room.peers[id]; other != nil {
				delete(other.watchers, p.id)
			}
			p.discardPresence(id)
			p.send(msgLeft, idBytes(id))
		}
	}
	for i := 0; i < count; i++ {
		id := selected[i]
		present := false
		for j := 0; j < p.viewCount; j++ {
			if p.view[j] == id {
				present = true
				break
			}
		}
		if !present {
			p.send(msgJoin, idBytes(id))
			p.sendAppearance(p.room.peers[id])
			p.room.peers[id].watchers[p.id] = p
		}
	}
	p.view, p.viewCount, p.viewSeq, p.viewHave = selected, count, sequences, known
	maximum(&r.metrics.maxView, count)
}
func (r *Relay) interestTick() {
	r.mu.Lock()
	rooms := make([]*Room, 0, len(r.rooms))
	for _, room := range r.rooms {
		if room.activity == 7 {
			rooms = append(rooms, room)
		}
	}
	r.mu.Unlock()
	for _, room := range rooms {
		room.mu.Lock()
		phases := uint64(math.Ceil(r.cfg.InterestHz))
		if phases < 1 {
			phases = 1
		}
		phase := room.tick % phases
		room.tick++
		for _, p := range room.peers {
			if p.closing.Load() {
				continue
			}
			if uint64(p.id)%phases == phase {
				r.updateView(p)
			}
			for i := 0; i < p.viewCount; i++ {
				other := room.peers[p.view[i]]
				if other == nil || !other.hasSnapshot || other.closing.Load() {
					continue
				}
				sequence := binary.BigEndian.Uint32(other.snapshot[:])
				if !p.viewHave[i] || p.viewSeq[i] != sequence {
					p.sendPresence(other.id, other.snapshot)
					p.viewHave[i] = true
					p.viewSeq[i] = sequence
				}
			}
		}
		room.mu.Unlock()
	}
}
func (r *Relay) interestLoop() {
	period := time.Duration(float64(time.Second) / r.cfg.InterestHz)
	ticker := time.NewTicker(period)
	defer ticker.Stop()
	for {
		select {
		case <-r.stop:
			return
		case scheduled := <-ticker.C:
			started := time.Now()
			r.interestTick()
			elapsed := time.Since(started).Seconds() * 1000
			lag := started.Sub(scheduled).Seconds() * 1000
			r.metrics.mu.Lock()
			r.metrics.ticks++
			if len(r.metrics.tickMS) == 1024 {
				copy(r.metrics.tickMS, r.metrics.tickMS[1:])
				copy(r.metrics.lagMS, r.metrics.lagMS[1:])
				r.metrics.tickMS = r.metrics.tickMS[:1023]
				r.metrics.lagMS = r.metrics.lagMS[:1023]
			}
			r.metrics.tickMS = append(r.metrics.tickMS, elapsed)
			r.metrics.lagMS = append(r.metrics.lagMS, lag)
			r.metrics.mu.Unlock()
		}
	}
}
func (r *Relay) detach(p *Peer) {
	room := p.room
	if room == nil {
		return
	}
	room.mu.Lock()
	if room.peers[p.id] != p {
		room.mu.Unlock()
		return
	}
	r.removeBin(p)
	delete(room.peers, p.id)
	if room.activity == 7 {
		for _, observer := range p.watchers {
			removeView(observer, p.id)
		}
		for i := 0; i < p.viewCount; i++ {
			if other := room.peers[p.view[i]]; other != nil {
				delete(other.watchers, p.id)
			}
		}
	} else if p.id == 1 {
		room.closed = true
		for _, other := range room.peers {
			other.close(errHostLeft)
		}
		clear(room.peers)
	} else {
		for _, other := range room.peers {
			other.send(msgLeft, idBytes(p.id))
		}
	}
	empty := len(room.peers) == 0
	room.mu.Unlock()
	if empty {
		r.mu.Lock()
		room.mu.Lock()
		if len(room.peers) == 0 && r.rooms[room.code] == room {
			delete(r.rooms, room.code)
		}
		room.mu.Unlock()
		r.mu.Unlock()
	}
	p.room = nil
}

func (r *Relay) ResetMetrics() {
	r.metrics.mu.Lock()
	r.metrics.started = time.Now()
	r.metrics.cpuBaseline = cpuSeconds()
	r.metrics.ticks = 0
	r.metrics.tickMS = nil
	r.metrics.lagMS = nil
	r.metrics.mu.Unlock()
	r.metrics.maxQueue.Store(0)
	r.metrics.maxQueueBytes.Store(0)
	r.metrics.maxPending.Store(0)
	r.metrics.maxView.Store(0)
	r.metrics.candidates.Store(0)
}
func percentiles(values []float64) map[string]float64 {
	if len(values) == 0 {
		return map[string]float64{"p50": 0, "p95": 0, "max": 0}
	}
	sort.Float64s(values)
	return map[string]float64{"p50": values[len(values)/2], "p95": values[(len(values)-1)*95/100], "max": values[len(values)-1]}
}
func procMemory() (int64, int64) {
	data, e := os.ReadFile("/proc/self/status")
	if e != nil {
		return 0, 0
	}
	var rss, peak int64
	for _, line := range strings.Split(string(data), "\n") {
		f := strings.Fields(line)
		if len(f) < 2 {
			continue
		}
		n, _ := strconv.ParseInt(f[1], 10, 64)
		if f[0] == "VmRSS:" {
			rss = n
		}
		if f[0] == "VmHWM:" {
			peak = n
		}
	}
	return rss, peak
}
func cpuSeconds() float64 {
	var usage syscall.Rusage
	if syscall.Getrusage(syscall.RUSAGE_SELF, &usage) != nil {
		return 0
	}
	return float64(usage.Utime.Sec+usage.Stime.Sec) + float64(usage.Utime.Usec+usage.Stime.Usec)/1e6
}
func (r *Relay) Stats() map[string]any {
	r.mu.Lock()
	peers, rooms, connections, buckets := len(r.peers), len(r.rooms), len(r.connections), len(r.ips)
	r.mu.Unlock()
	r.metrics.mu.Lock()
	elapsed := time.Since(r.metrics.started).Seconds()
	ticks := r.metrics.ticks
	cpuBaseline := r.metrics.cpuBaseline
	tickMS := append([]float64(nil), r.metrics.tickMS...)
	lagMS := append([]float64(nil), r.metrics.lagMS...)
	r.metrics.mu.Unlock()
	rss, peak := procMemory()
	var mem runtime.MemStats
	runtime.ReadMemStats(&mem)
	return map[string]any{"type": "server_stats", "peers": peers, "rooms": rooms, "connections": connections, "ip_buckets": buckets, "elapsed": elapsed, "cpu_seconds": cpuSeconds() - cpuBaseline, "rss_kib": rss, "peak_rss_kib": peak, "go_heap_kib": mem.HeapAlloc / 1024, "goroutines": runtime.NumGoroutine(), "gomaxprocs": runtime.GOMAXPROCS(0), "num_cpu": runtime.NumCPU(), "max_queue_bytes_per_peer": r.metrics.maxQueueBytes.Load(), "max_queue_frames": r.metrics.maxQueue.Load(), "max_pending_presence": r.metrics.maxPending.Load(), "max_interest": r.metrics.maxView.Load(), "interest_cpu_ms": percentiles(tickMS), "loop_lag_ms": percentiles(lagMS), "observed_interest_hz": float64(ticks) / max(elapsed, 0.000001), "interest_candidate_checks": r.metrics.candidates.Load(), "limits": map[string]any{"max_connections": r.cfg.MaxConnections, "world_capacity": r.cfg.WorldCapacity, "view": viewMax, "queue_frames": controlMax, "interest_hz": r.cfg.InterestHz}}
}
