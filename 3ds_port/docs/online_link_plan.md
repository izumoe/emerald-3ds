# Online trading, battles and minigames

Implementation plan for bringing Emerald's original link activities to the internet.
The first release targets private rooms between players using this fork.
It covers the existing Union Room, Trade Center, Colosseum and minigame
counters. Shared overworld exploration is outside this plan.

The separate [shared overworld prototype](shared_overworld_plan.md) covers
seeing other trainers while exploring, its 5,000-connection target and
40-peer client budget. [Trainer cosmetics](online_cosmetics_plan.md) have
their own profile, inventory and appearance milestones.

The implementation uses an internet transport built into the port, backed
by a small relay service. Players use the original activities and game rules,
with a short room selection step at their existing counters. The first
prototype implements private two-player Colosseum rooms with verified TLS.
Two compiled 3DS builds have completed a single battle through this transport
in separate Azahar instances. Trading and minigames remain on Nearby until
their later acceptance gates pass. Setup is in [Testing the online link
prototype](online_link_testing.md).

## What already exists

The port already implements experimental nearby wireless play. The
[original implementation review](https://github.com/ZallaxDev/emerald-3ds/pull/76)
reports local hardware trades, battles, Berry Blender, Pokemon Jump, contests
and Battle Tower link battles, plus emulator tests with additional players.
Those results establish a starting point, not internet support for this build.

In this fork:

- `include/3ds_local.h` exposes sessions, peer discovery, advertisements,
  message delivery and disconnect events.
- `src/3ds_local.c` selects one backend before a session. `src/3ds_nearby.c`
  retains the UDS radio implementation; `src/3ds_online.c` supplies the native
  socket and Mbed TLS backend.
- `src/3ds_rfu_adapter.c` emulates the GBA Wireless Adapter. Its host can wait
  for replies before advancing link traffic; battles also have a direct channel
  carrying complete battle messages. Internet delay must be measured here.
- `patches/pokeemerald/0055-local-wireless.patch` connects the game's original
  counters to sessions. It provides the place to add Nearby / Online selection.
- `scripts/gen_build_id.py` currently hashes the executable and data ABI.
  Start with identical app/data builds; retain that compatibility check.

External tools such as [3DS Link](https://github.com/gionko/3DS-Link) are useful
references and possible experiments. Its current title selector excludes
homebrew IDs, and our forwarder launches a 3DSX through Luma's loader. Plugin
compatibility would need separate work. A native transport gives this fork
control over room entry, disconnects and trade recovery.

## How players enter a session

At the normal counter, choose **Nearby** or **Online**. Online offers
**Create room** and **Join room**, with a short room code to share with friends.
After connecting, the original activity continues. For example, the Trade
Center still presents the party, the offered Pokemon and the confirmation.
The Union Room can serve as the original social lobby once direct activities
are reliable.

Rooms carry an activity type, capacity and compatibility information. Show a
clear reason for a full room, wrong code, incompatible build or unavailable
connection. A room for one activity cannot be joined through another counter.
Retain the original story, party, Pokemon and participant requirements.

Start with private, expiring room codes, without account registration or a
public lobby browser. Allow a configurable relay address for development and
self hosting; normal players should not need router port forwarding.

## Implementation order and acceptance gates

### 1. Establish the local baseline and transport boundary

- [ ] Re-test a complete local trade and battle on the current build, plus
  the minigame entry paths. Record existing defects separately.
- [x] Introduce a transport interface for session lifecycle, advertisements,
  peers, send/receive and disconnects. Keep the wireless adapter above it.
- [x] Route Nearby through the existing UDS implementation and select one
  backend before entering a session. Host lifecycle tests cover backend
  switching and generation changes.
- [ ] Re-test Nearby over the physical UDS radio after this refactor.
- [ ] Audit game-speed shortcuts and frame-based connection deadlines. Link
  play needs consistent game timing and real elapsed-time network deadlines.
  Original battle rules and 1X speed are enforced and regression tested;
  session entry uses elapsed time. RFU timing under internet delay remains.

### 2. Connect two builds through a private relay

- [x] Implement a relay and native client using a bounded, framed, ordered
  socket stream for the first experiment. Evaluate a maintained 3DS-compatible
  TLS library and certificate verification in this milestone.
- [x] Implement room creation, joining, peer IDs, advertisements, heartbeats,
  explicit leave, expiry and build/protocol checks. Reject incompatible
  battle-affecting enhancement settings too; a matching executable alone does
  not guarantee matching runtime rules.
- [x] Run network I/O on a worker with bounded queues. Validate packet types,
  lengths, recipients and room membership on both client and relay. Rate-limit
  room/code attempts and bound server memory per connection.
- [x] Connect two emulators through the compiled native client with verified
  TLS 1.2. Both entered the same room and discovered the correct partner.
- [ ] Connect a New 3DS and an emulator, then two physical consoles on
  different internet connections.

**Gate:** both players see the correct partner and can enter, cancel, leave
and rejoin without freezing the game. An Azahar room test of the existing UDS
backend alone does not prove the new socket backend works.

The relay forwards session messages; battle logic remains in the game. Do not
store full saves or ROM content on the service. Trade recovery may require a
small durable transaction record, designed in milestone 4.

### 3. Complete two-player battles

- [x] Complete a Colosseum two-player single battle using the existing battle
  message channel and original rules in two Azahar instances over verified
  TLS on loopback. The test included move selection, fainting and replacement.
- [ ] Complete a two-player double battle. Its room entry is implemented.
- [ ] Exercise switching, fainting, status, held items, move selection,
  cancellation and the normal post-battle save path. Compare both clients'
  battle state to detect divergence.
- [ ] Handle a partner leaving, losing Wi-Fi, closing the lid, terminating the
  game or losing power. End the match with an understandable error and return
  to a usable counter. Rejoining starts a fresh activity initially.

**First playable deliverable:** two matching builds join by room code, finish
a battle, leave and start another. Measure internet delay before committing
to a final transport or promising support for the timing games.

### Prototype validation so far

Two separate Azahar instances ran the compiled ARM application against a
private loopback relay. Both verified the CA and hostname and negotiated
TLS 1.2. Room entry, original partner discovery and acceptance, a complete
single battle, fainting, replacement and return to the Colosseum passed.
A repeated room entry and exit returned both players to usable field controls.
The captures use disposable saves with shortened battle HP; the original
playthrough save was unchanged.

The shared C client and TLS configuration pass seven integration tests, and
the relay passes 23. Additional checks cover malformed RFU fragments,
transport switching, menu gates, original link rules and publication safety.
Physical UDS and infrastructure Wi-Fi, sleep, internet latency, doubles and
mid-battle disconnect recovery remain acceptance work.

### 4. Make trading recoverable

- [ ] Inspect the original trade and save sequence before designing recovery.
  Identify every persistent write, acknowledgement and irreversible step.
- [ ] Give each trade a transaction ID and bind it to the participating saves
  and offered Pokemon. Persist the agreed outcome before applying it, and
  make repeated delivery of the same outcome harmless.
- [ ] Design a durable transaction journal and recovery on next launch.
  Resolve what happens when only one player has saved, the server restarts,
  or a console stays offline. Do not claim that two independent save files
  update atomically; an interrupted trade may need to remain pending until
  its outcome can be established.
- [ ] Verify exact Pokemon identity, OT, PID, IVs, held items, mail and original
  trade evolutions, together with ordinary eligibility restrictions.
- [ ] Interrupt tests before confirmation, during exchange, during each save,
  after commit and during recovery. Repeat with an interrupted journal write
  and a server restart, checking that recovery does not silently lose or
  duplicate Pokemon.

**Gate:** release trading only after the failure cases have a demonstrated,
understandable outcome. Test with disposable saves during development.

### 5. Validate each minigame under internet delay

| Activity | Initial test | What decides readiness |
| --- | --- | --- |
| Berry Blender | Two players, then additional participants | Timing, contributions, berry consumption and final Pokeblock results agree. |
| Pokemon Jump | Two players, then larger groups | Jump timing, difficulty, score, rewards and play-again agree. |
| Dodrio Berry-Picking | At least three players | The original minimum is respected; shared columns, picks, score and rewards agree. |

- [ ] Measure each activity independently. Being turn-based makes battles a
  different networking problem from a game that judges button timing.
- [ ] Preserve existing host roles; investigate buffering or scheduling only
  where measurements show it is necessary. Increasing timeouts alone cannot
  make a timing game responsive. If a mode still plays poorly, keep it
  unavailable online until its timing is addressed.
- [ ] Test cancellation, insufficient participants, a host leaving, one player
  stalling, reward delivery and starting the next round.

### 6. Extend the original activities

- [ ] Finish Union Room discovery and invitations over the same private rooms.
- [ ] Add four-player multi battles, link contests and Battle Tower link multi
  battles, testing each original save and reward path.
- [ ] Assess record mixing as a follow-up, including exactly which persistent
  records are exchanged. It is not required for the first release.
- [ ] Verify participant limits per activity before increasing room capacity.
  Cross-language compatibility needs its own protocol/data review later.

## Test conditions for every supported mode

Use isolated saves and cover emulator-to-emulator, console-to-emulator and
console-to-console sessions. First measure a normal connection; then inject
50, 100, 200 and 400 ms round-trip delay, variable jitter and 1–5 percent packet
loss. These are investigation points, not promised supported latency limits.
Test abrupt disconnects, server restarts, invalid packets and repeated joins.

Record responsiveness, queue growth, session failures, memory use and frame
time on a New 3DS. Include stereo plus depth of field, since that is the user's
normal demanding setup. A stalled connection must not stall rendering or UI.
Check that local wireless still works after online play and after sleep.

For each gameplay milestone, provide a recording of both clients showing the
same session, including entry and exit. Label emulator and physical-console
results separately so the review shows what was actually exercised.

Next, validate physical Wi-Fi and Nearby switching, complete doubles and
exercise the battle failure cases under injected delay. Safe trades and the
timing games follow their separate acceptance gates.
