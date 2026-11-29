# Trainer cosmetics shop and free capsule draws

The first shop covers trainer appearance. All currency is earned in game;
no real money changes hands. Gameplay items and battle advantages are outside
this first version.

## Starter wardrobe

The first implementation provides four free overworld palette styles:
Original, Ocean, Sunset and Plum. They change clothing accents on the original
Brendan and May artwork, keeping skin, hair, eyes and outlines intact. Walking,
running, cycling and surfing riders share the same style. Surf mounts retain
their original colors. This pass applies to voxel overworld sprites; battle
pictures, trainer cards and the flat GBA renderer retain their original art.

Talk to a Poké Mart clerk and choose Wardrobe beside Buy, Sell and Quit. The
wardrobe opens its own screen with a trainer preview and owned styles. Select
a palette to preview it locally, then Equip to send the owned choice to the
relay. The screen shows Saving until the server confirms it. Back returns to
the clerk and restores the confirmed style. Nearby players only receive that
confirmed choice. Preview remains available offline; changing the equipped
style requires an authenticated shared-world connection through Options,
General, Online.

The relay grants all four starter styles when creating a profile. There is no
currency, purchase, capsule machine or gameplay reward in this slice.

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

## Player experience

Use a Hoenn shop or changing-room service with three actions: browse cosmetics,
try an outfit, and equip owned items. A free capsule machine offers random
cosmetics alongside direct purchases, so players can also save for a chosen
look. The exact shopkeeper, currency name, earning rates and draw odds remain
design choices.

Start with trainer palette variants and a small set of outfits that share the
existing animation frames. Add hats, bags and accessories after checking their
anchors in all four directions and at the cinematic camera angles. Equipment
must look coherent while standing, walking, running, cycling and surfing.

Suggested duplicate handling: an already-owned draw grants a fixed amount of
cosmetic credit toward a chosen item. Show the draw pool, odds, owned state
and duplicate credit before spending. Keep unlocks permanent and equipping
free. There are no paid rolls or purchase prompts.

## Ownership and server records

Permanent unlocks belong to a stable player profile, not the temporary peer ID
assigned when entering a world. Account identity and profile recovery must be
designed before awarding a persistent online inventory.

The server validates prices, earned currency, unlock ownership and equipped
catalog IDs. A capsule draw records its outcome and currency change as one
durable operation. Give each purchase/draw request an idempotency ID so a lost
reply or repeated button press cannot spend twice or award a second outcome.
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
- [x] Open a dedicated wardrobe through Mart clerks and verify returning to Buy/Sell/Quit.
- [ ] Measure physical New 3DS memory and performance with shared exploration.
- [ ] Load-test profile login bursts and equip writes alongside 5,000-player presence.
- [ ] Choose the in-world shop setting, earned currency and outfit artwork.
- [ ] Implement direct purchases with previews and owned-state labels.
- [ ] Implement free capsule draws, published odds and duplicate credit.
- [ ] Add recovery beyond an SD credential backup before broader distribution.

## Recorded checks

Two compiled 3DS applications in Azahar verified private previews, rollback on
exit and acknowledged equips: Ocean Brendan and Plum May appear consistently
on both clients. A second recording adds 39 authenticated synthetic peers;
each game reports 40 nearby trainers with mixed palettes. The existing avatar
atlas and geometry budgets are unchanged. A cold boot using the downloadable
Mart build and matching PAK restores the confirmed Plum style outside the Mart
before joining any world.

The Mart recording opens Wardrobe through the real Oldale clerk, rotates the
large trainer preview, equips Plum, cancels and reopens the service, then opens
the original Buy screen. The entry appears only
in normal shops using the Mart layout. Other vendors and decoration shops keep
their existing menus. Host tests cover both 3DS and non-3DS builds, repeated
entry, failed opening, window/task cleanup and held-script input restoration.

Host checks cover palette isolation/fades, all four directions of the original
walk/run/bike/surf artwork, forty mounted avatars, wardrobe controls and real
profile file recovery. Five threaded C/Mbed TLS integration cases cover profile
and server restart, pending replay, older backups, disabled capabilities,
plaintext credential refusal and malformed/unknown appearances. The Go server
passes 29 tests under the race detector, alongside the existing transport and
wire checks. These are host and emulator results; physical SD power-loss and
console performance remain separate checks. The earlier 5,000-client presence
benchmark did not include profile authentication or disk transactions.
