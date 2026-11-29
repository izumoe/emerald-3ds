# Emerald online relay in Go

This server implements the port's framed protocol from
[`3ds_online_protocol.h`](../../3ds_port/include/3ds_online_protocol.h), using
only the Go standard library. It supports the original RFU rooms and shared
overworld presence. Room codes are private and expire for new joins after an
hour. Overworld rooms persist while any member remains; an RFU room closes
when its host leaves.

This is the native server implementation intended for capacity testing. The
[Python relay](../online_relay/README.md) remains the protocol reference and
small-room test backend. The native C client speaks the same wire protocol
to either implementation.

## Build and run

Use Go 1.23 or newer on a Unix host. The current CPU metrics use `getrusage`;
the server is tested on Linux. From this directory:

```sh
go build -trimpath -ldflags='-s -w' -o ../../3ds_port/build/online-relay .
../../3ds_port/build/online-relay --host 0.0.0.0 --port 24873 \
  --cert /path/to/server-chain.pem --key /path/to/server-key.pem
```

TLS 1.2 or newer is required by default. Use a certificate whose DNS name
matches the game's configured `server_name`, and install the corresponding
trusted CA in the game's configuration. See the
[client and certificate setup](../online_relay/README.md) for `online.ini`.
The game authenticates the server; this service has no player accounts or
permanent inventory.

`--insecure-loopback` is an explicit development mode. It accepts only a
numeric loopback listen address and refuses TLS arguments. The default
admission limits are 5,000 total connections, sixteen per address, sixty
connection attempts per address in a rolling minute, and 8,192 tracked IP
buckets. Pending TLS handshakes count toward the connection limits.

For a local plaintext test:

```sh
../../3ds_port/build/online-relay --host 127.0.0.1 --port 24873 --insecure-loopback
```

## Optional trainer profiles

Add `--profiles-dir /path/to/private-profiles` to the verified-TLS command to
enable the starter wardrobe. The server grants Original, Ocean, Sunset and
Plum palettes for free, stores ownership and confirmed equips durably, and
sends palette IDs to nearby clients that negotiate the v2 world extension.
Players open the dedicated wardrobe screen through a Poké Mart clerk's
Wardrobe choice; world connection controls remain under Options, General, Online.
Original v1 worlds and RFU traffic remain supported. The default server does
not create profiles; plaintext connections never receive an enabled capability.

Profile files are private runtime data. Keep the directory on persistent
storage and stop the relay before backing it up or restoring it. Its file lock
prevents two processes from using the same store concurrently. The default
`--max-profiles` is 100,000. This slice has no purchases, currency or capsule draws.
See [the wardrobe guide](../../3ds_port/docs/online_cosmetics_plan.md) for client
setup, credential backups and the next milestones.

## Capacity and bounded delivery

An overworld room permits 5,000 members by default. Each client advertises a
forty-player view in its HELLO. The relay selects up to forty visible players
in the same map within twenty-four tiles, using spatial bins and bounded
candidate sampling in dense areas. This approximates nearest players rather
than scanning every room member for every observer.

Snapshot scheduling runs at 5 Hz by default. Interest membership is sharded
across those ticks, so a given client's membership is refreshed approximately
once per second. New positions coalesce while waiting for a socket write.
Each peer has at most 256 reliable control frames and forty pending source
snapshots. JOIN controls precede their snapshots; LEFT removes pending
snapshots for that source. A slow client is disconnected instead of growing
the queue. Each reader and writer has finite network deadlines.

These limits define the implementation, not a deployment capacity guarantee.
Use the load harness and actual server measurements to establish sustainable
capacity on the intended machine. Neither a room's capacity nor a TCP
connection count alone establishes a usable snapshot rate.

Useful command-line limits:

- `--max-connections`, `--max-rooms`, `--world-capacity`
- `--max-connections-per-ip`, `--connection-attempts-per-minute`, `--max-ip-buckets`
- `--messages-per-second`, `--message-burst` (per connected client)
- `--interest-hz` (1–10, default 5)

Keep the ordinary defaults for deployment. A loopback load harness must
explicitly raise the per-IP admission limits to simulate thousands of clients
on one machine.

## Validation and local metrics

```sh
go test ./...
go test -race ./...
EMERALD_GO_RELAY=../../3ds_port/build/online-relay python3 test_wire.py
EMERALD_GO_RELAY=../../3ds_port/build/online-relay python3 ../../3ds_port/tests/cosmetics_client_test.py
```

The wire tests also reuse the port's compiled C/Mbed TLS client tests. They
require the host compiler, OpenSSL command-line tool and Python dependencies
described by the harness; test certificates and keys are temporary.

`--control-stdin` enables local newline-delimited JSON commands and emits a
`listening` record with the actual port and PID. It creates no administration
network endpoint. Commands are `{"command":"reset"}`,
`{"command":"stats"}` and `{"command":"stop"}`. Reset starts a new metrics
window and acknowledges with `{"type":"reset"}`. Stats emits
`type: "server_stats"`; stop closes the listener and connections before
emitting its final report.

Reports include confirmed peers, rooms, admitted connections, IP bucket count,
RSS, CPU time since reset, queue high-water marks, tick duration and scheduling
lag percentiles, candidate checks, and observed tick rate. Queued wire-byte
measurements include pending controls and encoded snapshot batches, excluding
the writer's current TLS write. The compatibility field `interest_cpu_ms`
reports elapsed wall time for an interest pass; `cpu_seconds` measures process
CPU time. RSS fields use Linux `/proc/self/status`;
they are zero on systems without that interface. Take a stats report before
stop for the steady performance window, and use the final report for cleanup.

See [load test instructions](LOAD_TESTING.md) for a reproducible verified-TLS
experiment and [recorded results](../../3ds_port/docs/shared_overworld_plan.md#recorded-checks)
for the measured 5,000-client workload.
