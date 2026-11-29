# Emerald private relay

This is the first native-online transport experiment for Emerald 3DS. The
relay creates private rooms, checks the build, rules and activity, and forwards
wireless-adapter messages between members. It does not run the battle engine,
load ROMs or saves, or provide trade recovery. The supported in-game activities
are gated separately by the client while gameplay testing is in progress.

Run with Python 3.11 or newer. No Python packages are required.

## Run a local development relay

```sh
python3 tools/online_relay/relay.py --insecure-loopback --host 127.0.0.1 --port 24873
```

Plaintext is available only with `--insecure-loopback`, and only when bound
to a literal loopback address. The CLI rejects non-loopback addresses in this
mode. This is for same-machine host tests and emulator experiments.

## Run a TLS relay

```sh
python3 tools/online_relay/relay.py --host 0.0.0.0 --port 24873 --cert server-chain.pem --key server-key.pem
```

TLS 1.2 or newer is required. The certificate must identify the configured
server hostname and be trusted by the client. Certificate verification and
native 3DS compatibility must be established before an internet test; a
successful host-side TLS test alone does not establish console compatibility.
Certificate and key files belong outside the repository.

The server prints its listening address and transport mode. Room codes and
Pokemon payloads are not logged. There is no built-in public lobby list or
account system. There is no running public service supplied by this code.

## Room lifecycle and limits

The creator is peer 1 and receives a random eight-character room code. Joining
requires the same activity, capacity, build ID and gameplay-rules value. The
default code lifetime is one hour; expiry prevents new joins without ending a
healthy existing session. The host leaving closes its room and notifies the
other members. A guest leaving keeps the room open. Rejoining allocates a new
peer ID; it does not resume an interrupted activity.
Data already in flight to a departing guest is discarded using its retired
peer ID. It cannot reach a later joiner or close the remaining host's room.

Protocol v1 supports capacities two through five, while the first in-game
experiment can impose a lower limit. Each room is isolated from other rooms.
The relay substitutes the sender ID itself and rejects invalid destinations.
The v1 wire format is specified in
[`3ds_online_protocol.h`](../../3ds_port/include/3ds_online_protocol.h).

Default limits are 128 rooms, 256 active connection handlers, 16 connections
per IP, 60 connection attempts per minute per IP, and 512 tracked IP rate
buckets. These caps include pending TLS handshakes. HELLO must arrive within
five seconds; an established client must send something within 30 seconds.
The server pings every ten seconds. Each client has a 256-frame outgoing queue
and a message-rate budget; a slow consumer is disconnected without blocking
other rooms. Frame sizes are bounded before reading their bodies.

The service is an implementation milestone, not a certification that online
battles, trades or timing games are ready. Follow the
[online link plan](../../3ds_port/docs/online_link_plan.md) for gameplay and
save-recovery acceptance gates.

## Verify the relay

```sh
python3 -m unittest discover -s tools/online_relay -p 'test_*.py' -v
```

Tests use actual loopback streams and disposable in-memory room state. They
cover fragmented/coalesced frames, the peer roster, cached advertisements,
maximum data messages, build/rules/activity/capacity mismatches, room isolation,
expired codes, disconnect/rejoin, heartbeat timeout, malformed messages, rate
limits, queue overflow and cancelled-close cleanup. TLS tests generate a
temporary certificate with the local `openssl` command, verify a successful
connection, reject an untrusted certificate and wrong hostname, and check
pending-handshake limits. The generated private key is deleted with its
temporary directory.
