package main

import (
	"bufio"
	"crypto/tls"
	"encoding/json"
	"flag"
	"fmt"
	"math"
	"net"
	"os"
	"os/signal"
	"sync"
	"syscall"
)

func main() {
	cfg := DefaultConfig()
	host := flag.String("host", "127.0.0.1", "listen address")
	port := flag.Int("port", 24873, "listen port (0 selects a free port)")
	cert := flag.String("cert", "", "TLS certificate PEM")
	key := flag.String("key", "", "TLS private key PEM")
	insecure := flag.Bool("insecure-loopback", false, "development plaintext on a numeric loopback address only")
	control := flag.Bool("control-stdin", false, "local stdin JSON control and stdout JSON metrics")
	admin := flag.Bool("admin-stdin", false, "alias for control-stdin")
	flag.IntVar(&cfg.MaxConnections, "max-connections", cfg.MaxConnections, "maximum admitted TCP connections, including TLS handshakes")
	flag.IntVar(&cfg.WorldCapacity, "world-capacity", cfg.WorldCapacity, "maximum overworld room members")
	flag.IntVar(&cfg.MaxConnectionsPerIP, "max-connections-per-ip", cfg.MaxConnectionsPerIP, "maximum admitted connections per address")
	flag.IntVar(&cfg.AttemptsPerMinute, "connection-attempts-per-minute", cfg.AttemptsPerMinute, "connection attempts per address per minute")
	flag.IntVar(&cfg.AttemptsPerMinute, "attempts-per-minute", cfg.AttemptsPerMinute, "alias for connection-attempts-per-minute")
	flag.IntVar(&cfg.MaxIPBuckets, "max-ip-buckets", cfg.MaxIPBuckets, "bounded IP admission rate buckets")
	flag.IntVar(&cfg.MaxRooms, "max-rooms", cfg.MaxRooms, "maximum private rooms")
	flag.Float64Var(&cfg.InterestHz, "interest-hz", cfg.InterestHz, "overworld snapshot ticks per second")
	flag.Float64Var(&cfg.MessagesPerSecond, "messages-per-second", cfg.MessagesPerSecond, "per-peer sustained incoming message rate")
	flag.Float64Var(&cfg.MessageBurst, "message-burst", cfg.MessageBurst, "per-peer incoming message burst")
	flag.StringVar(&cfg.ProfilesDir, "profiles-dir", "", "opt-in private durable palette profiles directory (TLS only)")
	flag.IntVar(&cfg.MaxProfiles, "max-profiles", cfg.MaxProfiles, "maximum durable profiles in the store")
	flag.Parse()
	fail := func(message string) { fmt.Fprintln(os.Stderr, message); os.Exit(2) }
	if *port < 0 || *port > 65535 {
		fail("port must be 0..65535")
	}
	for _, n := range []int{cfg.MaxConnections, cfg.WorldCapacity, cfg.MaxConnectionsPerIP, cfg.AttemptsPerMinute, cfg.MaxIPBuckets, cfg.MaxRooms} {
		if n < 1 || n > 65000 {
			fail("admission limits must be 1..65000")
		}
	}
	if math.IsNaN(cfg.InterestHz) || math.IsInf(cfg.InterestHz, 0) || cfg.InterestHz < 1 || cfg.InterestHz > 10 {
		fail("interest-hz must be 1..10")
	}
	if math.IsNaN(cfg.MessagesPerSecond) || math.IsInf(cfg.MessagesPerSecond, 0) || cfg.MessagesPerSecond <= 0 || cfg.MessagesPerSecond > 65000 || math.IsNaN(cfg.MessageBurst) || math.IsInf(cfg.MessageBurst, 0) || cfg.MessageBurst < 1 || cfg.MessageBurst > 65000 {
		fail("message rate and burst must be positive and at most65000")
	}
	if cfg.MaxProfiles < 1 || cfg.MaxProfiles > 1000000 {
		fail("max-profiles must be 1..1000000")
	}
	var tlsConfig *tls.Config
	if *insecure {
		ip := net.ParseIP(*host)
		if ip == nil || !ip.IsLoopback() || *cert != "" || *key != "" {
			fail("insecure mode requires numeric loopback and no TLS arguments")
		}
	} else {
		if *cert == "" || *key == "" {
			fail("cert and key are required unless insecure-loopback is explicit")
		}
		pair, e := tls.LoadX509KeyPair(*cert, *key)
		if e != nil {
			fail(e.Error())
		}
		tlsConfig = &tls.Config{Certificates: []tls.Certificate{pair}, MinVersion: tls.VersionTLS12}
	}
	listener, e := net.Listen("tcp", net.JoinHostPort(*host, fmt.Sprint(*port)))
	if e != nil {
		fail(e.Error())
	}
	relay := NewRelay(cfg)
	if err := relay.profileStartupError(); err != nil {
		listener.Close()
		fail(err.Error())
	}
	var output sync.Mutex
	emit := func(value any) { output.Lock(); defer output.Unlock(); json.NewEncoder(os.Stdout).Encode(value) }
	if *control || *admin {
		emit(map[string]any{"type": "listening", "port": listener.Addr().(*net.TCPAddr).Port, "pid": os.Getpid()})
	} else {
		fmt.Fprintf(os.Stderr, "Emerald relay listening on %s (TLS=%t)\n", listener.Addr(), tlsConfig != nil)
	}
	serveDone := make(chan error, 1)
	go func() { serveDone <- relay.Serve(listener, tlsConfig) }()
	commands := make(chan string, 1)
	if *control || *admin {
		go func() {
			scanner := bufio.NewScanner(os.Stdin)
			scanner.Buffer(make([]byte, 1024), 4096)
			for scanner.Scan() {
				var command struct {
					Command string `json:"command"`
				}
				if json.Unmarshal(scanner.Bytes(), &command) != nil {
					continue
				}
				commands <- command.Command
			}
			commands <- "stop"
		}()
	}
	signals := make(chan os.Signal, 1)
	signal.Notify(signals, syscall.SIGINT, syscall.SIGTERM)
	for {
		select {
		case command := <-commands:
			switch command {
			case "reset":
				relay.ResetMetrics()
				emit(map[string]any{"type": "reset"})
			case "stats":
				emit(relay.Stats())
			case "stop":
				relay.Stop()
				emit(relay.Stats())
				return
			}
		case <-signals:
			relay.Stop()
			return
		case e := <-serveDone:
			relay.Stop()
			if e != nil {
				fmt.Fprintln(os.Stderr, e)
				os.Exit(1)
			}
			return
		}
	}
}
