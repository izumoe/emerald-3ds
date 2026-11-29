# Victory Road: manual bridge experiment (not shipped)

The collision-wide cave pass cannot interpret the drawing as a cave: it raises
blocked tiles as smooth mounds, while leaving bridge decks, stairs and
walkable ledges flat. It stretches cliff art and loses the relationships
between features. The current mountain terrace solver also sees Victory Road
1F as one terrace, because its classifications are tuned to the outdoor
mountain tileset. It does not infer the cave's stairs and levels.

`preview.py` is an isolated, manually placed 16-pixel plateau on the 1F bridge
around x=8–24, y=32–38. It demonstrates that lifting the deck and stairs can
make the composition read as three-dimensional. `before.png` and
`trial-front.png` use the same camera; `trial-reverse-gap.png` shows the
failure from the opposite side. The bright pink is the host renderer's void.
This relief is **not suitable for the game**: it opens holes, stretches the
rock, and was not tested with actors or gameplay. The trial is intentionally
not hooked into the normal asset build.

The bridge does carry useful elevation data in the original map: its two
landing rows use elevation 4, the surrounding lower floor uses elevation 3,
and parts of the bridge use 15 (the engine’s special elevation value). This
is a stronger starting signal than collision, but the special value and the
underpass still need to be checked against the game’s movement rules.

The next implementation should begin with this single bridge and its two
landings, using separate authored surfaces: a walkable bridge deck, top
terraces, exposed rock faces with closed end caps, and stair transitions.
The deck must respect the original map's elevation/collision data for actors
on and under the bridge. The project already has elevation-aware bridge decks
and actor lift in `scripts/voxel_bridge.py`, `scripts/gen_voxel_buildings.py`,
and `src/voxel/voxel_entities.c`; those provide a place to start, but their
applicability to Victory Road needs to be verified. Heightfield relief alone
cannot represent both a bridge and ground below at one location. The existing
relief projection and artwork cuts also need consideration at terrace joins.

Before extending the technique to the rest of Victory Road, inspect both
sides of the bridge, transitions onto each stair, Wally's encounter and the
underpass, compare the original-view art, then walk them in an emulator and
check the 3DS renderer budget. A reusable cave solution should classify the
cave's own tile vocabulary into floor, ledge tops, cliff faces, stairs and
bridges, derive connected levels, and allow hand-authored corrections; it
should not infer height from collision alone.

A subsequent level-aware script and new preview are documented in
[`../victory_road_levels/README.md`](../victory_road_levels/README.md).
They remain experimental and are not installed into game assets.
