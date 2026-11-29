# Field quality-of-life pass

This pass keeps information in the PokéNav and Pokédex and uses the original
game's progress. The move-service calls use the game's own move rules; the
information screens do not change Pokémon, learnsets or evolution rules.

## Fly from the map

After selecting a visited destination, the map offers **FLY** after the
Feather Badge when a party member knows Fly.
The existing *HMs Without Move* option also permits it with HM02 in the bag,
using the same party selection rule as that option. The ordinary restrictions
on Fly's location, visited destinations, scripts, link play, and movement
still apply. Selecting a destination opens a separate Yes/No confirmation.
This confirmation also applies when Fly was started from the party or bag.

## Notes on the map

After receiving the PokéNav, **BERRIES** in the map's `...` menu opens notes
grouped by route, berry, and whether they are growing or ready. This uses the existing save data:
original berries are frozen until the player sees them, while a planted
berry starts growing immediately. Consequently an unseen original berry is
not disclosed, including on an existing save. A tree that disappears or is
picked no longer appears; no tracking data is written. The footer reports an
Egg waiting at the Day Care, or Pokémon staying there, and the closest party
Egg's general hatching stage using the game's own summary thresholds.

The optional **Area Wild List** marks caught species with the Pokédex's own
Poké Ball symbol. Names remain hidden until that species has been seen.

## PC box search

Choose **SEARCH BOXES** at a PC and type part of a nickname, species, type,
or held item. Search is case-insensitive, and the results show the box name
and the Pokémon's row and column. Tap a result to open the normal storage
menu with that box selected. Eggs are searchable by their visible name, but
the search does not reveal their species or other hidden details.

## Key-item shortcuts

Register key items in the bag as usual. The current item and up to three
previously registered items are available from the bottom-screen **Y**
button; tap it to choose among them. The physical Y button still uses the
current item directly. Deselecting an item removes it from the shortcuts;
an item that is no longer in the bag is not offered.

The extra shortcuts are stored in a marked, otherwise unused part of the
game save, so they follow that save and take effect after saving normally.
The game's normal rules still decide whether an item can be used.

## Pokédex notes

The bottom-screen Pokédex has a **NOTES** tab for a caught species. Its first
page gives evolution methods; additional pages show the original level-up
learnset. An evolution target that has not been seen is shown as `???`.
If *Trade Evo Lv. 40* is enabled, the displayed trade methods include its
level-up alternative and any required held item. This is a reference, not an
additional way to teach a move or evolve a Pokémon. The new tab is available
in the port's touch-screen Pokédex, not the classic menu.

## Pokémon Center PC calls

After speaking to the Move Tutor in Fallarbor, Pokémon Center PCs offer
**CALL MOVE REMINDER**. The call uses the original party selection, relearnable
move list and move-learning screens, and takes one Heart Scale only after a
move is learned. Cancelling, choosing an Egg or finding no relearnable move
costs nothing.

After speaking to the Move Deleter in Lilycove, the PCs separately offer
**CALL MOVE DELETER**. It uses the original move picker, confirmation and
safeguards, including the protection for the party's last Surf user.

Emerald does not normally remember that either person was met, so the port
uses a separate otherwise unused persistent flag for each. Existing saves need
to speak to each person once more to unlock their call.

## Optional type hints

**Options → Battle → Rules → Type Hints** is off by default. In single
battles, the move menu describes the Gen III type-chart relationship as
even, strong, weak, or immune. It is explicitly a type hint, not a damage
prediction: hidden abilities and other effects are not disclosed. Double
battles, status and fixed-damage moves, and moves with changing or unusual
typing are left without a hint rather than given a misleading one.
