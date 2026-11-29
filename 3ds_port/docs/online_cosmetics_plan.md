# Trainer cosmetics shop and free capsule draws

The first shop covers trainer appearance. All currency is earned in game;
no real money changes hands. Gameplay items and battle advantages are outside
this first version.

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

- [ ] Finish shared-world movement, interest filtering and console memory tests.
- [ ] Choose the shop setting, currency and a small launch catalog.
- [ ] Implement stable profile identity, durable inventory and recovery.
- [ ] Implement direct purchases, preview and equip with shared base animations.
- [ ] Add validated appearance metadata to the interest stream.
- [ ] Implement free capsule draws, published odds and duplicate credit.
- [ ] Test lost replies, repeated requests, disconnects and asset-version mismatch.
- [ ] Record a mixed-outfit crowd and measure the 3DS texture/cache cost.
