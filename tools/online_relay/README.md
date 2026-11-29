# Emerald private relay

This is the first native-online transport experiment for Emerald 3DS. The
relay creates private rooms, checks the build, rules and activity, and carries
wireless-adapter messages or shared-overworld positions. The two activities
use separate protocol paths. It does not run the battle engine, load ROMs or
saves, or provide trade recovery. Gameplay activities are gated separately by
the client while testing is in progress.

Run with Python 3.11 or newer. No Python packages are required.

The standard-library event loop is the default. For a supported server platform,
an optional [uvloop](https://github.com/MagicStack/uvloop) backend uses native
event-loop and TLS I/O code while retaining the same relay protocol:

```sh
python3 -m pip install -r tools/online_relay/requirements-uvloop.txt
python3 tools/online_relay/relay.py --event-loop uvloop --host 0.0.0.0 \
  --cert server-chain.pem --key server-key.pem
```

The optional dependency is pinned to uvloop 0.23.0 (MIT). It runs on the server,
not on the 3DS. Selecting it without installing the dependency produces a clear
error; the relay does not silently switch backends. Performance results must
name the backend used.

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

## Room lifecycle

The creator is peer 1 and receives a random eight-character room code. Joining
requires the same activity, capacity, build ID and gameplay-rules value. The
default code lifetime is one hour; expiry prevents new joins without ending a
healthy existing session. In a link-activity room, the host leaving closes the
room and notifies the others. In a shared-overworld room, the creator can leave
while other players keep using the same code. A world room is removed when
its last member leaves. Rejoining allocates a new peer ID; it does not resume
an interrupted link activity.
Data already in flight to a departing guest is discarded using its retired
peer ID. It cannot reach a later joiner or close the remaining host's room.

Protocol v1 supports link capacities two through five, while the first in-game
experiment can impose a lower limit. Activity 7 is the dedicated shared
overworld: its HELLO capacity is a view request of 40, and the server's world
capacity is configured separately. Each room is isolated from other rooms.
The relay substitutes sender IDs itself and rejects invalid destinations.
The v1 wire format is specified in
[`3ds_online_protocol.h`](../../3ds_port/include/3ds_online_protocol.h).

## Shared-overworld interest and batching

The server keeps each player's latest signed Q8 position, map, facing, avatar,
motion and visibility. The position message is 20 bytes; cosmetic metadata
would use a separate future protocol addition. Positions are validated and
must advance their sequence, with wraparound permitted. Duplicate and older
snapshots are ignored. RFU data and advertisements are rejected in world rooms;
presence messages are rejected in link-activity rooms.

A player receives at most 40 nearby players from the same room and map, within
a 24-tile radius. The server indexes players in 16-tile spatial bins. Dense bins
use a stable, observer-specific sample of at most 64 IDs per bin and 256 total
candidates per query. The nearest 40 of that bounded candidate set are selected
with stable ID ties. This is approximate nearest selection in dense crowds;
it does not scan all 5,000 players for every observer.

Membership is recomputed once per second, staggered across five update phases
at the default 5 Hz state rate. Entry into a new interest set can therefore
take about a second while the server keeps up. Updated snapshots for already
selected players are delivered at 5 Hz. The transport uses a fixed deadline
schedule rather than adding a full sleep after every update's CPU work.

In world rooms, `PEER_JOIN` and `PEER_LEFT` indicate entry and exit from that
recipient's interest set, not the room's full roster. The same ID can leave
and re-enter interest. Positions replay their latest state after an interest
join. `PRESENCE_BATCH` carries up to 11 source-ID/snapshot entries in each wire
frame, so a full view of 40 uses four frames combined into one socket write.
Pending positions coalesce by source across queue batches. Reliable controls
form ordering barriers, and leaving interest discards that player's pending
positions before its leave notification.

## Connection and resource limits

Default limits are 128 rooms, 5,000 active connection handlers, 16 connections
per IP, 60 connection attempts per minute per IP, and 8,192 tracked IP rate
buckets. These are configured bounds and a scale target, not proof that any
particular machine can serve 5,000 clients. The caps include pending TLS
handshakes. HELLO must arrive within
five seconds; an established client must send something within 30 seconds.
The server pings every ten seconds. Each client has a 256-frame outgoing queue
and a message-rate budget; a slow consumer is disconnected without blocking
other rooms. Frame sizes are bounded before reading their bodies.

The following operator options adjust admission and world sizing:

```sh
python3 tools/online_relay/relay.py --cert server-chain.pem --key server-key.pem \
  --host 0.0.0.0 --max-connections 5000 --world-capacity 5000 \
  --interest-hz 5 --max-connections-per-ip 16 \
  --connection-attempts-per-minute 60 --max-ip-buckets 8192
```

Clients behind a shared network address count against the same IP limit.
The host's file-descriptor and memory limits also need to accommodate its TLS
connections. Peer IDs are never recycled inside a room; a room that exhausts
its 16-bit ID space rejects further joins until a new room is created.

The service is an implementation milestone, not a certification that online
battles, trades, timing games or a 5,000-client deployment are ready. Follow the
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

Presence tests additionally connect four real TCP clients, replay cached state,
check malformed/forged positions, sequence wraparound, activity isolation,
hidden players, map exit and same-ID interest re-entry, host departure,
coalescing and a 42-client room with a 40-player view.

## Measure interest selection CPU

```sh
python3 tools/online_relay/benchmark_interest.py --players 5000 --ticks 5
```

This deterministic benchmark creates clustered and spread populations,
warms all five membership phases, and measures steady interest selection,
the real peer queue operations and batch encoding. It asserts a view limit
of 40 and bounded candidate work. The JSON separates CPU times, emitted bytes
and estimated state bandwidth. It uses no sockets, TLS, console rendering or
physical devices; its results must not be presented as a 5,000-client network
load test. An actual TLS load test must measure delivery cadence, latency,
disconnects, queue growth and memory before that capacity can be claimed.
