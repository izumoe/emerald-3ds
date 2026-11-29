# Aqua Hideout and Weather Institute follow-up

This follows the [environment prop pass](environment_prop_pass.md) and the
[stair and sofa follow-up](interior_stair_review.md). These are targeted
interior changes, not a completed review of either whole story area. The
[before-and-after sheet](images/aqua-weather-interiors/before-after.png)
shows the same engine view for each pair; pink is the preview background.

| Location | Changes | Checks and remaining work |
|---|---|---|
| Aqua Hideout B2F | Added the six missing short and staggered cargo columns and corrected the partially repeated tall one. Raised the two small consoles; their fronts end in the back half of the original walkable approach tile. | On a copied emulator save, the nearby B2F teleporter was crossed both ways and a player walked up to a console. Check Matt's battle and the submarine's scripted departure, other floors' remaining cargo and stairs, and hardware. |
| Aqua Hideout B2F pool | Added a low, textured rock lip along the original bank. The water stays at its original height and uses its original live metatiles. | The emulator capture shows the water animating. This does not add a lower water level or establish correct behavior for the submarine's full departure; inspect the whole scene on 3DS. |
| Weather Institute 1F and 2F | Replaced the incompletely reused green seats with 13 small chairs and backs. The original chair tiles remain walkable, with an actor-height support at cushion level. | Walked onto and off a chair; staged the takeover, used the stairs in both directions and viewed an Aqua grunt on a chair. Recheck the earlier report of a floating character and the full scene on 3DS. |
| Weather Institute 2F partitions | Changed the partition-side sample from a floor-shadow grid to the actual wall art. | The grid no longer appears on the side in host views. Check the wall and changing camera angles on 3DS. |

The preview and emulator checks use staged copies of a save. They do not
establish correctness for every event state, camera, stereo setting or
physical-console performance. The hideout's other pool banks and steps,
and the full Weather Institute takeover, remain open.
Azahar also reported the same close-on-exit fault noted in the earlier
emulator passes; the recorded gameplay checks completed before exit.
At the tested camera angle, the game's checkerboard submarine-shadow sprite
appears as horizontal stripes on the water. Its departure and how that
dither renders on the 3DS remain separate checks.

The focused asset test checks each chair's original walkable collision and
the game-code support lookup, neighboring floor, the cargo footprints, both
console approaches and the pool rim's use of the actual water metatiles.
The new cargo and console faces also pass their selected original-art and
texture-density checks; the intentionally redrawn chairs and pool rim are
checked for density and placement rather than pixel-perfect reproduction.
The final combined pack has no missing or incorrect ground pixels in the
three changed layouts in the GBA-angle engine check; the intentionally
changed model geometry differs from the original flat drawing. Their fullest
chunks use 2,418, 2,958 and 6,138 of 9,344 vertices, respectively. The shared
lab and ship deck also fit their checked chunk budgets. A packed-data
comparison found no placement, model-size or triangle-count changes in
other layouts; this is not a full visual or event-state check.

The checked `buildings.bin` SHA-256 is
`4c951e92ea66bc657d0eb815f60163dde1be7318a138fcc544361535710eeb50`.
