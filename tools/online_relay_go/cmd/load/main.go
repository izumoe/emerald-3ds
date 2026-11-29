// Command load exercises a relay over verified loopback or remote TLS sockets.
// It is a test client, never part of the game or the public relay listener.
package main

import (
	"bufio"
	"crypto/tls"
	"crypto/x509"
	"encoding/binary"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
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
	viewMax   = 40
	ringSize  = 64
	sampleMax = 100000
	coordMax  = 16776960
)

type config struct {
	address, ca, serverName, layout, output string
	clients, groups, concurrency            int
	publishHz                               float64
	duration, warmup                        time.Duration
	control                                 bool
}
type stamp struct {
	seq  atomic.Uint32
	sent atomic.Int64
}
type source struct {
	used  atomic.Bool
	slots [ringSize]stamp
}
type state struct {
	seq  uint32
	have bool
	last int64
}
type bot struct {
	load       *load
	index, id  int
	conn       *tls.Conn
	writeMu    sync.Mutex
	seq        uint32           // The assigned publisher group is its sole owner.
	members    map[uint16]state // The receiver is its sole owner.
	membership atomic.Int32
}
type load struct {
	cfg                                                                          config
	tls                                                                          *tls.Config
	epoch                                                                        time.Time
	bots                                                                         []*bot
	sources                                                                      []source
	stop                                                                         atomic.Bool
	generation                                                                   atomic.Uint32
	wg                                                                           sync.WaitGroup
	failures, published, batches, updates, joins, leaves, missing, maxMembership atomic.Uint64
	totalMissing                                                                 atomic.Uint64
	mu                                                                           sync.Mutex
	started                                                                      time.Time
	cpuStart                                                                     float64
	ages, intervals, lags                                                        []float64
	ageCursor, intervalCursor, lagCursor                                         uint64
	errors                                                                       []string
}

func maximum(value *atomic.Uint64, n uint64) {
	for old := value.Load(); n > old; old = value.Load() {
		if value.CompareAndSwap(old, n) {
			return
		}
	}
}
func (l *load) fail(format string, args ...any) {
	if l.stop.Load() {
		return
	}
	l.failures.Add(1)
	l.mu.Lock()
	defer l.mu.Unlock()
	if len(l.errors) < 20 {
		l.errors = append(l.errors, fmt.Sprintf(format, args...))
	}
}
func frame(kind byte, payload []byte) []byte {
	data := make([]byte, 3+len(payload))
	binary.BigEndian.PutUint16(data, uint16(len(payload)+1))
	data[2] = kind
	copy(data[3:], payload)
	return data
}
func readFrame(conn net.Conn, buffer *[256]byte) (byte, []byte, error) {
	var header [2]byte
	if _, e := io.ReadFull(conn, header[:]); e != nil {
		return 0, nil, e
	}
	n := int(binary.BigEndian.Uint16(header[:]))
	if n < 1 || n > 256 {
		return 0, nil, fmt.Errorf("invalid frame length %d", n)
	}
	if _, e := io.ReadFull(conn, buffer[:n]); e != nil {
		return 0, nil, e
	}
	return buffer[0], buffer[1:n], nil
}
func (b *bot) write(data []byte) error {
	b.writeMu.Lock()
	defer b.writeMu.Unlock()
	if e := b.conn.SetWriteDeadline(time.Now().Add(5 * time.Second)); e != nil {
		return e
	}
	for len(data) > 0 {
		n, e := b.conn.Write(data)
		if e != nil {
			return e
		}
		if n == 0 {
			return io.ErrNoProgress
		}
		data = data[n:]
	}
	return nil
}
func validSnapshot(data []byte) bool {
	if len(data) != 20 || data[6] > 15 || data[7] < 1 || data[7] > 4 || data[16] > 1 || data[17] > 4 || data[18] > 1 || data[19] != 0 {
		return false
	}
	x, y := int32(binary.BigEndian.Uint32(data[8:12])), int32(binary.BigEndian.Uint32(data[12:16]))
	return x >= -coordMax && x <= coordMax && y >= -coordMax && y <= coordMax
}
func appendSample(values *[]float64, cursor *uint64, value float64) {
	if len(*values) < sampleMax {
		*values = append(*values, value)
	} else {
		(*values)[*cursor%sampleMax] = value
	}
	*cursor++
}
func (l *load) connect(index int, code string) (*bot, string, error) {
	dialer := &net.Dialer{Timeout: 15 * time.Second, KeepAlive: 30 * time.Second}
	conn, e := tls.DialWithDialer(dialer, "tcp", l.cfg.address, l.tls)
	if e != nil {
		return nil, "", e
	}
	ok := false
	defer func() {
		if !ok {
			conn.Close()
		}
	}()
	if conn.ConnectionState().Version != tls.VersionTLS12 {
		return nil, "", errors.New("TLS version is not1.2")
	}
	hello := make([]byte, 48)
	hello[0] = 1
	hello[2] = 7
	hello[3] = viewMax
	for i := 4; i < 36; i++ {
		hello[i] = 1
	}
	if code != "" {
		hello[1] = 1
		copy(hello[40:], code)
	}
	b := &bot{load: l, index: index, conn: conn, members: make(map[uint16]state, viewMax)}
	if e = b.write(frame(1, hello)); e != nil {
		return nil, "", e
	}
	conn.SetReadDeadline(time.Now().Add(10 * time.Second))
	var buffer [256]byte
	kind, payload, e := readFrame(conn, &buffer)
	if e != nil {
		return nil, "", e
	}
	if kind != 2 || len(payload) != 12 {
		return nil, "", fmt.Errorf("expected WELCOME, got %d %x", kind, payload)
	}
	b.id = int(binary.BigEndian.Uint16(payload))
	if b.id < 1 || b.id > l.cfg.clients || binary.BigEndian.Uint16(payload[2:]) != 1 {
		return nil, "", errors.New("invalid allocated identity")
	}
	room := string(payload[4:])
	for _, letter := range room {
		if !strings.ContainsRune("ABCDEFGHJKLMNPQRSTUVWXYZ23456789", letter) {
			return nil, "", errors.New("invalid room code")
		}
	}
	if code != "" && room != code {
		return nil, "", errors.New("room code changed")
	}
	if !l.sources[b.id].used.CompareAndSwap(false, true) {
		return nil, "", errors.New("identity reused")
	}
	conn.SetReadDeadline(time.Time{})
	ok = true
	l.wg.Add(1)
	go b.receive()
	return b, room, nil
}
func (b *bot) receive() {
	defer b.load.wg.Done()
	l := b.load
	var buffer [256]byte
	var batchNumber uint64
	generation := l.generation.Load()
	for !l.stop.Load() {
		b.conn.SetReadDeadline(time.Now().Add(30 * time.Second))
		kind, payload, e := readFrame(b.conn, &buffer)
		if e != nil {
			l.fail("peer%d read: %v", b.id, e)
			return
		}
		now := time.Since(l.epoch).Nanoseconds()
		if fresh := l.generation.Load(); fresh != generation {
			for id, value := range b.members {
				value.last = 0
				b.members[id] = value
			}
			generation = fresh
		}
		switch kind {
		case 3, 6:
			if len(payload) != 2 {
				l.fail("peer%d membership length", b.id)
				return
			}
			id := binary.BigEndian.Uint16(payload)
			_, known := b.members[id]
			if kind == 3 {
				if id == 0 || int(id) > l.cfg.clients || int(id) == b.id || known || len(b.members) >= viewMax {
					l.fail("peer%d invalid JOIN%d", b.id, id)
					return
				}
				b.members[id] = state{}
				l.joins.Add(1)
				maximum(&l.maxMembership, uint64(len(b.members)))
			} else {
				if !known {
					l.fail("peer%d LEFT for unknown%d", b.id, id)
					return
				}
				delete(b.members, id)
				l.leaves.Add(1)
			}
			b.membership.Store(int32(len(b.members)))
		case 12:
			if len(payload) < 1 || payload[0] < 1 || payload[0] > 11 || len(payload) != 1+int(payload[0])*22 {
				l.fail("peer%d BATCH shape", b.id)
				return
			}
			batchNumber++
			var seen [11]uint16
			for i := 0; i < int(payload[0]); i++ {
				entry := payload[1+i*22 : 1+(i+1)*22]
				id := binary.BigEndian.Uint16(entry)
				data := entry[2:]
				value, known := b.members[id]
				if !known || !validSnapshot(data) {
					l.fail("peer%d BATCH membership/fields", b.id)
					return
				}
				for j := 0; j < i; j++ {
					if seen[j] == id {
						l.fail("peer%d duplicate BATCH identity", b.id)
						return
					}
				}
				seen[i] = id
				seq := binary.BigEndian.Uint32(data)
				delta := seq - value.seq
				if value.have && (delta == 0 || delta >= 0x80000000) {
					l.fail("peer%d stale/duplicate sequence from%d", b.id, id)
					return
				}
				value.seq = seq
				value.have = true
				if (b.id*31+int(id))%128 == 0 {
					if value.last != 0 {
						l.mu.Lock()
						appendSample(&l.intervals, &l.intervalCursor, float64(now-value.last)/1e9)
						l.mu.Unlock()
					}
					value.last = now
				}
				b.members[id] = value
				if batchNumber%8 == 0 && i == 0 {
					slot := &l.sources[id].slots[seq%ringSize]
					before := slot.seq.Load()
					sent := slot.sent.Load()
					if before == seq && slot.seq.Load() == seq && sent <= now && sent > 0 {
						l.mu.Lock()
						appendSample(&l.ages, &l.ageCursor, float64(now-sent)/1e9)
						l.mu.Unlock()
					} else {
						l.missing.Add(1)
						l.totalMissing.Add(1)
					}
				}
			}
			l.batches.Add(1)
			l.updates.Add(uint64(payload[0]))
		case 8:
			if len(payload) != 0 {
				l.fail("peer%d PING payload", b.id)
				return
			}
			if e := b.write(frame(9, nil)); e != nil {
				l.fail("peer%d PONG: %v", b.id, e)
				return
			}
		case 9:
			if len(payload) != 0 {
				l.fail("peer%d PONG payload", b.id)
				return
			}
		case 7:
			l.fail("peer%d relay ERROR %x", b.id, payload)
			return
		default:
			l.fail("peer%d unexpected type%d", b.id, kind)
			return
		}
	}
}
func (b *bot) publish() error {
	b.seq++
	seq := b.seq
	var packet [23]byte
	binary.BigEndian.PutUint16(packet[:], 21)
	packet[2] = 11
	data := packet[3:]
	binary.BigEndian.PutUint32(data, seq)
	x, y, number := 0, 0, 1
	switch b.load.cfg.layout {
	case "dense":
		x = 8*256 + (b.index*73+int(seq)*26)%(8*256)
		y = 8*256 + (b.index*127+int(seq)*11)%(8*256)
	case "spread":
		x = (b.index%100)*8*256 + int(seq)*26%256
		y = (b.index/100)*8*256 + int(seq)*11%256
	case "maps":
		x = 8*256 + (b.index*73+int(seq)*26)%(8*256)
		y = 8*256 + (b.index*127+int(seq)*11)%(8*256)
		number = 1 + b.index%100
	}
	data[5] = byte(number)
	data[7] = byte(1 + seq%4)
	binary.BigEndian.PutUint32(data[8:], uint32(x))
	binary.BigEndian.PutUint32(data[12:], uint32(y))
	data[16] = byte(b.index % 2)
	data[17] = 1
	data[18] = 1
	slot := &b.load.sources[b.id].slots[seq%ringSize]
	slot.seq.Store(0)
	slot.sent.Store(time.Since(b.load.epoch).Nanoseconds())
	slot.seq.Store(seq)
	if e := b.write(packet[:]); e != nil {
		return e
	}
	b.load.published.Add(1)
	return nil
}
func (l *load) publishers() {
	start := time.Now().Add(20 * time.Millisecond)
	period := time.Duration(float64(time.Second) / l.cfg.publishHz)
	for group := 0; group < l.cfg.groups; group++ {
		l.wg.Add(1)
		go func(group int) {
			defer l.wg.Done()
			target := start.Add(time.Duration(group) * period / time.Duration(l.cfg.groups))
			for !l.stop.Load() {
				if delay := time.Until(target); delay > 0 {
					time.Sleep(delay)
				}
				if l.stop.Load() {
					return
				}
				lag := time.Since(target).Seconds()
				l.mu.Lock()
				appendSample(&l.lags, &l.lagCursor, math.Max(0, lag))
				l.mu.Unlock()
				for index := group; index < len(l.bots); index += l.cfg.groups {
					if l.stop.Load() {
						return
					}
					if e := l.bots[index].publish(); e != nil {
						l.fail("peer%d publish: %v", l.bots[index].id, e)
						return
					}
				}
				target = target.Add(period)
				if time.Since(target) > period {
					target = time.Now()
				}
			}
		}(group)
	}
}
func cpuSeconds() float64 {
	var r syscall.Rusage
	if syscall.Getrusage(syscall.RUSAGE_SELF, &r) != nil {
		return 0
	}
	return float64(r.Utime.Sec+r.Stime.Sec) + float64(r.Utime.Usec+r.Stime.Usec)/1e6
}
func memory() (int64, int64) {
	data, e := os.ReadFile("/proc/self/status")
	if e != nil {
		return 0, 0
	}
	var rss, peak int64
	for _, line := range strings.Split(string(data), "\n") {
		fields := strings.Fields(line)
		if len(fields) < 2 {
			continue
		}
		value, _ := strconv.ParseInt(fields[1], 10, 64)
		switch fields[0] {
		case "VmRSS:":
			rss = value
		case "VmHWM:":
			peak = value
		}
	}
	return rss, peak
}
func percentiles(values []float64, factor float64) map[string]any {
	result := map[string]any{"p50": nil, "p95": nil, "max": nil}
	if len(values) == 0 {
		return result
	}
	values = append([]float64(nil), values...)
	sort.Float64s(values)
	for name, p := range map[string]float64{"p50": .5, "p95": .95, "max": 1} {
		index := int(math.Ceil(float64(len(values))*p)) - 1
		result[name] = values[max(0, index)] * factor
	}
	return result
}
func (l *load) reset() {
	l.mu.Lock()
	l.started = time.Now()
	l.cpuStart = cpuSeconds()
	l.ages = nil
	l.intervals = nil
	l.lags = nil
	l.ageCursor = 0
	l.intervalCursor = 0
	l.lagCursor = 0
	l.mu.Unlock()
	// Failures and their messages persist across warmup and measurement reset.
	l.published.Store(0)
	l.batches.Store(0)
	l.updates.Store(0)
	l.joins.Store(0)
	l.leaves.Store(0)
	l.missing.Store(0)
	l.maxMembership.Store(0)
	for _, bot := range l.bots {
		maximum(&l.maxMembership, uint64(bot.membership.Load()))
	}
	l.generation.Add(1)
}
func (l *load) stats(raw bool) map[string]any {
	l.mu.Lock()
	ages := append([]float64{}, l.ages...)
	intervals := append([]float64{}, l.intervals...)
	lags := append([]float64{}, l.lags...)
	messages := append([]string{}, l.errors...)
	elapsed := time.Since(l.started).Seconds()
	cpu := cpuSeconds() - l.cpuStart
	l.mu.Unlock()
	rss, peak := memory()
	minMembers, maxMembers, totalMembers := viewMax, 0, 0
	for _, bot := range l.bots {
		n := int(bot.membership.Load())
		minMembers = min(minMembers, n)
		maxMembers = max(maxMembers, n)
		totalMembers += n
	}
	mean := 0.0
	for _, interval := range intervals {
		mean += interval
	}
	var hz any
	if len(intervals) > 0 && mean > 0 {
		hz = float64(len(intervals)) / mean
	}
	result := map[string]any{"type": "worker_stats", "worker": 0, "pid": os.Getpid(), "generator": "go", "clients": len(l.bots), "elapsed": elapsed, "cpu_seconds": cpu, "rss_kib": rss, "peak_rss_kib": peak, "gomaxprocs": runtime.GOMAXPROCS(0), "goroutines": runtime.NumGoroutine(), "age_ms": percentiles(ages, 1000), "state_interval_ms": percentiles(intervals, 1000), "loop_lag_ms": percentiles(lags, 1000), "sampled_state_hz": hz, "errors": messages,
		"stats":              map[string]any{"failures": l.failures.Load(), "published": l.published.Load(), "batches": l.batches.Load(), "updates": l.updates.Load(), "joins": l.joins.Load(), "leaves": l.leaves.Load(), "age_samples": len(ages), "age_missing": l.totalMissing.Load(), "window_age_missing": l.missing.Load(), "max_membership": l.maxMembership.Load()},
		"current_membership": map[string]any{"min": minMembers, "max": maxMembers, "mean": float64(totalMembers) / float64(len(l.bots))},
		"geometry":           "dense: same map, 8x8 tile square; spread: 8-tile grid; maps: 100 maps; Q8 tile positions; each capture moves and turns",
		"publish_target_hz":  l.cfg.publishHz,
		"timing":             fmt.Sprintf("%d persistent publisher groups; each %g Hz; independent phases evenly spread over %g ms; one receiver per connection", l.cfg.groups, l.cfg.publishHz, 1000/l.cfg.publishHz), "tls": "TLS 1.2; explicit CA and DNS hostname verified", "ring_slots_per_source": ringSize, "samples_max": sampleMax}
	if raw {
		result["age_samples_raw"] = ages
		result["state_intervals_raw"] = intervals
	}
	return result
}
func (l *load) close() {
	if !l.stop.CompareAndSwap(false, true) {
		return
	}
	for _, bot := range l.bots {
		if bot != nil {
			bot.conn.Close()
		}
	}
	done := make(chan struct{})
	go func() { l.wg.Wait(); close(done) }()
	select {
	case <-done:
	case <-time.After(5 * time.Second):
	}
}
func emit(value any) {
	if e := json.NewEncoder(os.Stdout).Encode(value); e != nil {
		fmt.Fprintln(os.Stderr, e)
		os.Exit(1)
	}
}
func run(cfg config) error {
	ca, e := os.ReadFile(cfg.ca)
	if e != nil {
		return e
	}
	roots := x509.NewCertPool()
	if !roots.AppendCertsFromPEM(ca) {
		return errors.New("CA must contain a valid PEM certificate")
	}
	l := &load{cfg: cfg, tls: &tls.Config{RootCAs: roots, ServerName: cfg.serverName, MinVersion: tls.VersionTLS12, MaxVersion: tls.VersionTLS12}, epoch: time.Now(), sources: make([]source, cfg.clients+1), bots: make([]*bot, cfg.clients)}
	defer l.close()
	connectStarted := time.Now()
	first, code, e := l.connect(0, "")
	if e != nil {
		return e
	}
	l.bots[0] = first
	jobs := make(chan int)
	var wg sync.WaitGroup
	var firstError error
	var errorMu sync.Mutex
	for worker := 0; worker < cfg.concurrency; worker++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for index := range jobs {
				bot, _, e := l.connect(index, code)
				if e != nil {
					errorMu.Lock()
					if firstError == nil {
						firstError = e
					}
					errorMu.Unlock()
					continue
				}
				l.bots[index] = bot
			}
		}()
	}
	for index := 1; index < cfg.clients; index++ {
		jobs <- index
	}
	close(jobs)
	wg.Wait()
	if firstError != nil {
		for _, bot := range l.bots {
			if bot != nil {
				bot.conn.Close()
			}
		}
		l.bots = nil
		return firstError
	}
	l.reset()
	l.publishers()
	emit(map[string]any{"type": "connected", "worker": 0, "clients": len(l.bots), "connection_seconds": time.Since(connectStarted).Seconds(), "pid": os.Getpid(), "generator": "go"})
	if cfg.control {
		scanner := bufio.NewScanner(os.Stdin)
		scanner.Buffer(make([]byte, 1024), 4096)
		for scanner.Scan() {
			var command struct {
				Command string `json:"command"`
			}
			if e := json.Unmarshal(scanner.Bytes(), &command); e != nil {
				return e
			}
			switch command.Command {
			case "reset":
				l.reset()
				emit(map[string]any{"type": "reset"})
			case "stats":
				emit(l.stats(true))
			case "stop":
				result := l.stats(true)
				result["type"] = "finished"
				l.close()
				emit(result)
				return nil
			default:
				return errors.New("unknown local control command")
			}
		}
		return scanner.Err()
	}
	time.Sleep(cfg.warmup)
	l.reset()
	time.Sleep(cfg.duration)
	result := l.stats(false)
	published := float64(l.published.Load()) / float64(cfg.clients) / result["elapsed"].(float64)
	result["published_hz_per_client"] = published
	stateHz, _ := result["sampled_state_hz"].(float64)
	passed := l.failures.Load() == 0 && l.totalMissing.Load() == 0 && l.maxMembership.Load() <= viewMax && published >= cfg.publishHz*.9 && stateHz >= 4.5
	result["passed"] = passed
	if cfg.output != "" {
		data, e := json.MarshalIndent(result, "", "  ")
		if e != nil {
			return e
		}
		if e = os.WriteFile(cfg.output, append(data, '\n'), 0600); e != nil {
			return e
		}
	}
	emit(result)
	if !passed {
		return errors.New("load run did not meet validation/cadence targets")
	}
	return nil
}
func main() {
	cfg := config{}
	flag.StringVar(&cfg.address, "address", "127.0.0.1:24873", "relay TCP address")
	flag.StringVar(&cfg.ca, "ca", "", "trusted CA PEM path (required)")
	flag.StringVar(&cfg.serverName, "server-name", "localhost", "verified DNS hostname/SNI")
	flag.StringVar(&cfg.layout, "layout", "dense", "dense, spread or maps")
	flag.StringVar(&cfg.output, "output", "", "optional standalone JSON report")
	flag.IntVar(&cfg.clients, "clients", 100, "TLS clients,2..5000")
	flag.IntVar(&cfg.groups, "groups", 16, "persistent staggered publisher groups,8..16")
	flag.Float64Var(&cfg.publishHz, "publish-hz", 10, "changing snapshots per second per client,5..20; native default 10")
	flag.IntVar(&cfg.concurrency, "connect-concurrency", 32, "bounded parallel TLS handshakes,1..64")
	flag.DurationVar(&cfg.duration, "duration", 20*time.Second, "steady measurement duration")
	flag.DurationVar(&cfg.warmup, "warmup", 3*time.Second, "warmup duration")
	flag.BoolVar(&cfg.control, "control-stdin", false, "local stdin JSON reset/stats/stop; stdout JSON responses")
	flag.Parse()
	if cfg.ca == "" || cfg.clients < 2 || cfg.clients > 5000 || cfg.groups < 8 || cfg.groups > 16 || cfg.concurrency < 1 || cfg.concurrency > 64 || cfg.publishHz < 5 || cfg.publishHz > 20 || math.IsNaN(cfg.publishHz) || cfg.duration < time.Second || cfg.duration > 120*time.Second || cfg.warmup < 0 || (cfg.layout != "dense" && cfg.layout != "spread" && cfg.layout != "maps") {
		fmt.Fprintln(os.Stderr, "invalid load configuration")
		os.Exit(2)
	}
	if e := run(cfg); e != nil {
		fmt.Fprintln(os.Stderr, e)
		os.Exit(1)
	}
}
