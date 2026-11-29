# Shared overworld prototype

Explore Hoenn with other trainers while keeping each player's story, NPCs,
camera and save independent. The population target is 5,000 connected clients
on a server, with at most 40 remote trainers delivered to and rendered by each
3DS. The recorded checks below establish the tested workload; deployment and
physical-console performance require separate measurements.

## Transport

Use the existing persistent TLS 1.2/TCP worker for the first implementation.
It already verifies the server's certificate and hostname on the native 3DS.
Movement uses a separate activity and message format from Emerald's RFU link
traffic. All I/O stays off the game thread.

WebSockets would be useful for a browser client, but add framing without
helping this native client. HTTP/3 requires a QUIC transport and additional
3DS integration; the existing TLS client is not an HTTP/3 implementation.
Measure real internet delay and TCP retransmission stalls before selecting
a second transport for disposable movement updates.

Clients publish movement at up to 10 Hz, with a one-second stationary
heartbeat. Each pending position replaces the previous one. The server sends
bounded batches of current positions, and clients interpolate those positions
without extrapolating indefinitely. Control and membership messages remain
ordered. Coalescing does not remove TCP's head-of-line blocking under loss.

## Population and interest

The server indexes visible players by map and spatial bin. A periodic interest
pass selects up to 40 nearby peers for each observer. Membership refreshes at
1 Hz, staggered across five ticks, while state delivery runs at 5 Hz. Dense bins use a bounded,
stable candidate sample: selection is approximately nearest within that sample,
not a global exact nearest-neighbour search. A client receives interest entry,
departure and state batches rather than a 5,000-player roster.

The movement payload is 20 bytes; its server-side source ID adds two bytes.
At 5 Hz, 5,000 observers each receiving 40 changing neighbours would produce
about 22 MB/s of snapshot payload alone. TLS, framing, membership updates and
other traffic add overhead. Stationary players send less. Measure CPU, memory,
traffic and tail latency with real sockets and TLS before claiming the target.

The first UI uses Create/Join world codes under Options, General, Online.
World codes persist while members remain, including after the creator leaves.
This is a test-room entry system; public server selection and account login
are later features. The original two-player battle rooms retain their own
capacity and host-departure rules.

## Client and rendering

Presence owns the online worker exclusively. Its peer IDs, state and events
cannot reach the emulated Wireless Adapter. Leave exploration before entering
an original link activity. Battle invitations need an explicit matchmaking
handoff or another connection before they can be added.

Remote trainers use dedicated atlas cells and geometry, consuming no game
ObjectEvent slots. The sprite atlas grows from 512 by 256 to 512 by 512,
adding 256 KiB of graphics memory. Forty compact avatar cells share original
male/female walking, running, cycling and surfing artwork. The renderer uses
the local sprites' foot anchors, terrain height, bridge offsets, lighting and
camera-relative facing.

With at least 96 MiB available at startup, the default linear heap increases
from 8 to 9 MiB so remote avatars can coexist with stereo held-screen copies.
Smaller application budgets keep 8 MiB, and explicit heap overrides are kept.
This is memory headroom, not a claim of measured physical-console performance.

Display only peers on the current map. Snap after map/elevation changes and
large teleports; hide stale peers. Hide presence during local battles,
dialogue, scripted cameras and map transitions. Other players have no collision
and cannot alter story flags, NPCs, encounter results or inventory.

The prototype keeps the existing 1X restriction while connected. HOME remains
available for social presence and leaves that connection; resume requires a
manual rejoin. Real RFU battles and trades keep their existing HOME restriction.

## Try the prototype

Run the [Go relay](../../tools/online_relay_go/README.md) on a reachable server,
then configure each game's `online.ini` and trusted CA using the
[client setup instructions](online_link_testing.md#configure-a-private-test-relay).
No public relay is configured in the download. Install the matching application
and data pack on both consoles.

While exploring, open Options, General, Online. One player creates a world;
the other joins using its eight-character code. Nearby shows the currently
visible same-map trainers, rather than the room's total population. Leave the
world from this menu before entering a link activity. Appearance uses the
original Brendan and May artwork. The optional TLS profile service adds four
owned clothing palettes in a dedicated Wardrobe screen at Poké Mart counters. Custom outfit
artwork, chat and world-to-battle invitations remain future work.

## Acceptance checklist

- [x] Two compiled 3DS clients see each other move through verified TLS.
- [ ] Join, leave, reconnect and creator departure preserve usable controls.
- [ ] Different maps, dialogue, battles, transitions and stale peers hide correctly.
- [ ] Check remote feet, facing and animation while walking, cycling and surfing.
- [x] Capture a scene with 30–40 remote trainers; measure texture and geometry budgets.
- [ ] Measure physical New 3DS performance with stereo and depth of field.
- [x] Measure 5,000 actual TLS connections, memory and snapshot tail latency.
- [ ] Measure deployment bandwidth and performance over the internet.
- [ ] Inject internet delay, jitter, loss, slow readers and reconnect bursts.
- [ ] Verify Nearby and original online battles after leaving world presence.
- [ ] Design and test battle invitation handoff.

The starter wardrobe and future shop are described in
[the cosmetics guide and roadmap](online_cosmetics_plan.md).

## Recorded checks

The native recording uses two compiled 3DS applications in separate Azahar
instances and 39 synthetic trainers, all on verified TLS. Each game reports
40 nearby peers. Walking, camera-relative facing and the independent cameras
are visible. Crossing Oldale Town's connection to Route 101 hides peers on the
other logical map, as required by this first same-map implementation.

The 9 MiB linear allocation leaves about 1.2 MiB free at initialization and
1.4 MiB in the recorded outdoor scene. Host sanitizer checks cover the atlas
and worst-case geometry for 40 riders and 40 surf mounts. These are emulator
and host results, not physical-console performance measurements.

The Python reference server held roughly 5 Hz for 1,000 dense TLS clients
(106 ms P95 snapshot age). At 5,000 clients it maintained connection and
40-peer bounds but missed the movement-rate gate. The latest uvloop run
received about 0.94 Hz with 1,029 ms P95 snapshot age and 293 MiB server RSS.
The Go relay passes the dense 5,000-client loopback gate with the native
client's maximum 10 Hz changing-state input and 5 Hz server delivery. All
5,000 verified TLS 1.2 clients connected in 3.19 seconds. Every client reported
40 neighbours at the end of the measured 30-second window, and no view exceeded
40 during validation. There were no protocol errors or missing send-time mappings.

| Measurement | Go relay with 5,000 moving clients |
| --- | --- |
| Published / server tick / sampled received rate | 10.006 / 5.000 / 4.997 Hz |
| Snapshot age, P50 / P95 / maximum | 95 / 162 / 234 ms |
| Server RSS / process CPU | 243.7 MiB / 1.37 CPU cores |
| Generator RSS / process CPU | 131.5 MiB / 0.81 CPU cores |
| Maximum queued controls / pending source snapshots | 48 / 40 |
| Maximum queued wire bytes per peer | 1,136 bytes |

Server and generator ran as separate processes on the same Linux host, sharing
a four-core CPU quota. TLS certificates and the localhost hostname were
verified. Only loopback admission budgets were raised; framing, message,
queue and view bounds stayed enabled. Age uses source/sequence send timestamps
and bounded samples, as described in the
[reproduction instructions](../../tools/online_relay_go/LOAD_TESTING.md).
These results establish this local workload, not sustained public-service or
physical-console capacity. The Go relay also passes 13 internal race-tested
checks and 17 external wire/native C client checks.
