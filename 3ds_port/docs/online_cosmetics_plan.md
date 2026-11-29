# Trainer cosmetics shop and free capsule draws

The first shop covers trainer appearance. Any future currency will be earned
in game; no real money changes hands. Gameplay items and battle advantages
are outside this first version.

## Starter wardrobe

The first implementation provides four free overworld palette styles:
Original, Ocean, Sunset and Plum. They change clothing accents on the original
Brendan and May artwork, keeping skin, hair, eyes and outlines intact. Walking,
running, cycling and surfing riders share the same style. Surf mounts retain
their original colors. This pass applies to voxel overworld sprites; battle
pictures, trainer cards and the flat GBA renderer retain their original art.

In Oldale's Poké Mart, enter the new door in the back wall and talk to the
boutique attendant. The attendant opens a separate wardrobe screen with a
trainer preview and owned styles. The hanging catalog displays open that same
screen with their matching style selected for preview. Select a palette to preview it locally,
then Equip to send the owned choice to the relay. The screen shows Saving
until the server confirms it. Back restores the confirmed style and returns
to the attendant's conversation. Nearby players only receive that confirmed
choice. Preview remains available offline; changing the equipped style
requires an authenticated shared-world connection through Options, General,
Online.

Oldale's regular clerk retains Buy, Sell and Quit. Other normal Marts still
offer Wardrobe beside those choices as a fallback until they receive their
own boutique rooms. That fallback returns to the clerk menu when closed;
other vendors and decoration shops keep their original choices.

The relay grants all four starter styles when creating a profile. There is no
currency, purchase, capsule machine or gameplay reward in this slice.

## Oldale boutique and room rollout

Oldale is the first physical room. The
[map generator](../scripts/gen_boutique_maps.py) clones its Mart layout to add
the back-wall door, then appends the boutique map and layout. The existing
shared Mart layout, other Marts and original map/layout IDs remain intact.
An older save inside Oldale Mart is migrated from the shared layout to its
new layout when loaded.

The boutique has an attendant, a counter, mirror, bench and hanging outfit
cutouts in the four catalog palettes. The displays use the same clothing color
ramps as the actual trainer recolors. A small aisle between the racks makes
each display reachable; inspecting it previews its style without equipping it.
All four current styles are free and owned after profile creation. Display
interactions do not charge currency or imply a purchase. The room keeps a
clear route between the entrance and the attendant. Its south exit has a fixed return warp to
Oldale Mart's back-wall door. The attendant's script pauses while the native
wardrobe is open, resumes after closing or failed opening, and releases the
player through its normal goodbye dialogue.

For later Marts, append a separate logical boutique map for each Mart, with a
fixed return warp to that Mart. Rooms may share geometry, layouts and artwork;
their map identity and return destination must remain distinct. Do not reuse
one global room whose exit depends on the last Mart visited. Keep the new
maps/layouts append-only so saves and generated asset packs retain stable IDs.
Only Oldale has this physical-room implementation so far.

- [x] Add Oldale's back-wall door, boutique room and attendant script.
- [x] Append map/layout IDs and preserve other Marts and existing warp IDs.
- [x] Give the boutique a fixed return to Oldale Mart and migrate older Oldale saves.
- [x] Connect the attendant to the wardrobe with cancellation and failed-open cleanup.
- [x] Keep clerk-menu fallback in other normal Marts during room rollout.
- [x] Record the current door, hanging catalog displays, wardrobe and return-warp sequence in the emulator.
- [ ] Check the boutique entry, collisions, camera framing and return on a physical 3DS.
- [ ] Add separate logical rooms for the remaining Marts.

## Enable profiles on a relay

Build the [Go relay](../../tools/online_relay_go/README.md), then add a private
profile directory to its normal verified-TLS configuration:

```sh
online-relay --host 0.0.0.0 --port 24873 \
  --cert /path/to/server-chain.pem --key /path/to/server-key.pem \
  --profiles-dir /path/to/private-profiles
```

The directory is locked against simultaneous relay processes. Records use
atomic replacement and filesystem synchronization; the server stores a hash
of each bearer key, ownership and equipped state. Keep this directory on
persistent storage. Stop the relay before backing it up or restoring it.
`--max-profiles` bounds retained profiles, with a default of 100,000.

Without that option, shared exploration works and the wardrobe reports that
profiles are unavailable. The Python reference server also advertises profiles
as unavailable. Neither plaintext loopback mode nor an unavailable profile
service receives the client's credentials.

## Device identity and recovery

The game keeps credentials and the last confirmed wardrobe in a separate
`SD:/3ds/emerald3ds/profiles/` directory. A profile belongs to the configured
relay endpoint, TLS name and CA certificate contents, independently of the
Emerald save. Changing the trusted CA or endpoint selects a separate identity.
Only one connection can authenticate a given profile at a time.

Back up the whole client profile directory privately when moving SD cards.
Its files contain bearer credentials: anyone with a copy can use that profile.
The game writes credentials before authentication and reserves an equip
request before sending it. Two alternating checked records support interrupted
writes. Authentication reconciles the server's durable request counter, so
restoring an older backup does not reuse an accepted request ID. Losing every
valid credential copy has no email or password recovery path in this version.

The last confirmed style can render offline after a cold boot. Server
ownership remains authoritative: a client cache cannot grant an online style.
Unknown appearance catalogs fall back to the original palette. Movement keeps
its existing 20-byte format; versioned appearance messages carry palette IDs
separately, with no additional avatar textures.

## Equipment slots

The wardrobe is planned around three independent parts: **Hat**, **Shirt**
and **Pants**. A player can combine pieces instead of selecting one outfit
colorway. Browsing a part changes only its local draft; the other two retain their
draft choices. Hat/Shirt/Pants tabs sit above the item list, beside the full
trainer preview. Left/Right changes the part, Up/Down selects an item, and L/R
rotates the trainer. **Equip outfit** confirms the complete combination as one
operation; cancelling discards all drafts and restores the confirmed outfit.

Boutique racks should display individual catalog items, grouped by part.
Interacting with a hanging item should open its part and matching preview.
Show owned state or a price before any purchase, and require a separate
confirmation to spend currency. Unlocks and equipped choices must be tracked
per part on the relay. A saved whole-outfit colorway needs a tested migration into the three-slot
format without losing profile credentials or request counters. Compare the
rendered result: the old remap colors some shorts but leaves dark trouser
shades unchanged, so copying one color ID into all three parts may change the
existing look.

The current implementation still equips one whole-outfit palette. Splitting
the original sprite artwork needs explicit clothing masks: headwear and torso
share palette entries, while some trouser colors are also used by hair and
eyes. Part previews must work consistently in the wardrobe and the overworld,
including walking, running, cycling and surfing.

A slot-based profile needs a new negotiated schema. Preserve existing profile
identity, ownership, request counters and queued request semantics during the
upgrade; an old pending palette request must not become a different outfit
under the same request ID. Keep the old appearance until its visual migration
has been checked. Older clients should continue to explore with a safe default
appearance when they cannot understand the newer catalog.

## Player experience

The later shop will extend the boutique with browsing, outfit previews and
equipping owned items. Planned free capsule draws would offer random cosmetics
alongside direct purchases, so players could also save for a chosen look.
Currency, earning rates, prices and draw odds remain design choices; neither
purchases nor capsule draws are implemented.

Start with trainer palette variants and a small set of outfits that share the
existing animation frames. Add hats, bags and accessories after checking their
anchors in all four directions and at the cinematic camera angles. Equipment
must look coherent while standing, walking, running, cycling and surfing.

Suggested duplicate handling: an already-owned draw grants a fixed amount of
cosmetic credit toward a chosen item. Show the draw pool, odds, owned state
and duplicate credit before spending. Keep unlocks permanent and equipping
free. There are no paid rolls or purchase prompts.

## Ownership and server records

Starter unlocks already belong to a stable bearer profile, independently of
the temporary peer ID assigned when entering a world. Recovery beyond an SD
credential backup still needs a design before broader inventory distribution.

Future purchases and draws must have the server validate prices, earned
currency, unlock ownership and equipped catalog IDs. A capsule draw must
record its outcome and currency change as one durable operation. Give each
purchase/draw request an idempotency ID so a lost reply or repeated button
press cannot spend twice or award a second outcome.
On reconnect, return the recorded outcome. Save deletion or another game save
must not accidentally reset or duplicate the online cosmetic inventory.

Currency rewards need a defined trust model. A client reporting arbitrary
Pokédollars or play time from a personal save is not a verified server reward.
Decide which online activities can award currency and test repeated claims.

## Appearance and memory

Keep movement packets stable. Add separate, infrequent, versioned appearance
metadata with catalog IDs for body, outfit, palette and accessories. Send it
when a trainer enters another player's interest range or changes equipment.
The server validates the equipped IDs against owned inventory. Unknown catalog
versions fall back to a supported base trainer.

Ship approved artwork in the normal asset pack and share animation frames and
atlas regions. Load/cache the appearance combinations needed for nearby
trainers, with a bounded cache and a common fallback. Never allocate a full
unique texture set for every connected account. Forty visible trainers remain
the client budget even when the server holds thousands of profiles.

## Implementation order

- [x] Verify the starter wardrobe in compiled clients, including restart and reconnect.
- [x] Verify profiles, inventory, request retries and backup recovery tests.
- [x] Verify a mixed-style crowd without increasing the avatar atlas budget.
- [x] Verify the clerk-menu wardrobe fallback and returning to Buy/Sell/Quit.
- [x] Implement Oldale's separate boutique room and attendant entry; current recording and physical checks remain above.
- [ ] Measure physical New 3DS memory and performance with shared exploration.
- [ ] Load-test profile login bursts and equip writes alongside 5,000-player presence.
- [ ] Choose earned currency, reward rules and additional outfit artwork.
- [ ] Implement direct purchases with previews and owned-state labels.
- [ ] Implement free capsule draws, published odds and duplicate credit.
- [ ] Add recovery beyond an SD credential backup before broader distribution.

## Recorded checks

Two compiled 3DS applications in Azahar verified private previews, rollback on
exit and acknowledged equips: Ocean Brendan and Plum May appear consistently
on both clients. A second recording adds 39 authenticated synthetic peers;
each game reports 40 nearby trainers with mixed palettes. The existing avatar
atlas and geometry budgets are unchanged. An earlier Mart build and matching
PAK also restored the confirmed Plum style after a cold boot, outside the Mart
before joining any world.

The earlier clerk-fallback recording opens Wardrobe through the Oldale clerk,
rotates the large trainer preview, equips Plum, cancels and reopens the service,
then opens the original Buy screen. That recording predates the new physical
boutique and does not verify its door or attendant sequence. The clerk fallback
remains in other normal shops using the shared Mart layout. Host tests cover
both 3DS and non-3DS clerk menus, repeated entry, failed opening, window/task
cleanup and held-script input restoration. Recording and physical-console
checks of the new Oldale room remain outstanding.

Host checks cover palette isolation/fades, all four directions of the original
walk/run/bike/surf artwork, forty mounted avatars, wardrobe controls and real
profile file recovery. Five threaded C/Mbed TLS integration cases cover profile
and server restart, pending replay, older backups, disabled capabilities,
plaintext credential refusal and malformed/unknown appearances. The Go server
passes 29 tests under the race detector, alongside the existing transport and
wire checks. These are host and emulator results; physical SD power-loss and
console performance remain separate checks. The earlier 5,000-client presence
benchmark did not include profile authentication or disk transactions.

The boutique recording uses the compiled client and matching PAK: it enters
through Oldale Mart, visits all four hanging catalog displays, previews and
equips styles, talks to the attendant and returns to that Mart. The cleared
rack aisle was checked against the packed map bytes and walked in-game.
Older Oldale Mart saves load the new door; a native save inside the boutique
also cold-boots with its room identity intact. These checks used disposable
save copies in Azahar. Physical 3DS verification remains outstanding.
