# Victory Road: level-aware cave experiment

This is an authoring and review tool, not a change to playable game assets.
The game labels map cells with elevations, but the numbers are **not** world
heights. For this experiment the Victory Road profile explicitly places label
3 at 0 pixels and label 4 at 16 pixels; those are adjustable artistic choices,
not inferred numerical distances. Label 1 (used by water) has no assigned
height. A new tileset needs its own profile and visual review.

The script reads the actual block data and collision and identifies separate
fixed-level areas, 0-elevation stairs and the known cave bridge tiles. It
looks at the landings at each end to propose the direction of a straight
stair flight. A 15-elevation bridge tile retains the actor's incoming label:
it is not a fifteenth floor. Where the map suggests both deck and lower
routes, the report lists candidate lower labels and suggests an
**elevation-gated** actor deck record. Those records are proposals; they are
not installed or proof the passage is walkable.

The included [1F plan](level-plan-1f.json), [B1F plan](level-plan-b1f.json)
and [B2F plan](level-plan-b2f.json) contain the detected components and any
unresolved cases. For the 1F trial the tool finds five bridges and seven stair
flights. At the bridge around (14,34), it finds deck label 4 and adjacent
candidate underpass label 3. The area lists intentionally stop at stairs and
bridges, rather than joining their different elevations into one floor.

`comparison.png` compares the existing terrain with the trial at the same
camera. `preview-reverse.png` shows the back of its right landing. The pink
at the edge of the image is the host renderer's background outside the map.
The trial closes the large void that the earlier plateau experiment exposed,
but the landing edges and bridge underside still need proper modelling.

## Reproduce

Run from the integration repository with a prepared `build/production` tree:

```sh
python3 3ds_port/scripts/voxel_cave_elevation.py plan LAYOUT_VICTORY_ROAD_1F \
  --output /tmp/victory-level-plan.json
python3 3ds_port/scripts/voxel_cave_elevation.py preview LAYOUT_VICTORY_ROAD_1F \
  --box 7,31,25,39 --output /tmp/victory-level-preview.bin
cd build/production
VOXEL_RELIEF=/tmp/victory-level-preview.bin python3 3ds_port/scripts/voxel_engine_view.py \
  view LAYOUT_VICTORY_ROAD_1F 13,36 /tmp/victory-level-preview.png --yaw 35 --dist 11
```

The preview is a copy of the normal relief: the selected layout's existing
terrain is cleared in the copy, then the window gets the proposed landings,
stair slopes, adjoining cliff strips and a thin visual bridge. The preview
requires whole stairs and bridges inside the window and refuses to write to
the game's voxel-assets directory. It is deliberately not an export for the
actual game.

## What remains

The terrain preview uses a heightfield for the bridge. Although it draws a
lower floor under a thin deck, a heightfield alone lifts an actor on the same
cell regardless of whether they walked above or below. A separate prototype now builds an independent bridge mesh and an
elevation-gated actor-deck table without applying terrain lift under the
bridge. It has only been exercised in isolation and has not been integrated
into a playable build.
Author and close the other cliff faces, protect existing models and events,
and check original-view art, both sides, traversal over and under the bridge,
Wally's encounter, and hardware performance. Extend only after those checks.

## Curved-rim trial

The first level preview raised the landing and the straight stair faces but
left the blocked curved-rim tiles flat. The profile now identifies the cave's
rim vocabulary, and the preview samples a shared height lattice around known
raised landings. The run of the nearest compatible stair determines the fall
toward the floor; unknown arrangements are left alone. It changes blocked
rock only, not the stairs, bridge cells or other walkable cells.

`curve-pass-comparison.png` compares the previous and revised previews at
the same camera. `curve-pass-reverse.png` and `curve-pass-low-angle.png` show
other angles, including the art that still stretches. `curve-pass-turn.gif`
is an animated host-rendered camera sweep, not a gameplay recording. In a host scan over
cells (7,31)–(24,38) at step 4, sampled holes remained zero and flagged side
faces went from 9 cells to 4; noncanonical/deformed surfaces remain and the
scan is not a substitute for inspecting the mesh. The original-view art
comparison reported zero differing pixels for the tested top 40 rows, and the
host chunk budget passed. Tests check joins between rim, landing, stairs and
unraised cells for this specific window. The exporter now rejects a preview
if a generated rim has a mismatched non-bridge edge; other areas can still
need manual work before they produce a valid preview.

This is still an isolated heightfield preview: the low angle makes the
remaining painted-on, stretched shapes clear. A separate bridge/deck
prototype is described below, but integration, other cliff shapes and in-game
review remain unfinished. Do not use the trial relief as a playable build.


## Separate bridge mesh prototype

`build_bridge_prototype.py` builds one temporary VXB pack and a separate relief
copy for the span at (12,34)–(19,35). The plank top and underside are separate
faces with a thin edge; the lower ground is supplied by the model footprint.
The underside is sheared by its thickness to preserve the original projected
outline. The model is 42 triangles. The deck records gate its six shared cells
on level 4, so a level-3 actor can stay beneath. A C host test calls the same
`VoxelBuildings_DeckAt` function the game uses and checks both cases. The
prototype relief has no additional bridge height, which prevents double lift.
The isolated original-view comparison found zero differing pixels in the top
40 rows; the isolated host chunk-budget check passed. These checks do not
verify walking, sprite clearance, camera transitions or 3DS performance.

The isolated pack contains only this bridge; it **must not replace** the game
pack. `bridge-model-composite.png`, `bridge-model-low.png` and
`bridge-model-turn.gif` are host-rendered composites: they combine the
existing game scene with the separate prototype pack so the other rock models
remain visible. They are not captures of a combined build or gameplay.

To reproduce:

```sh
python3 3ds_port/experiments/victory_road_levels/build_bridge_prototype.py \
  --pack /tmp/victory-bridge.bin --relief /tmp/victory-bridge-relief.bin
python3 3ds_port/experiments/victory_road_levels/render_bridge_prototype.py \
  --pack /tmp/victory-bridge.bin --relief /tmp/victory-bridge-relief.bin \
  --output /tmp/victory-bridge-preview.png
python3 3ds_port/tests/victory_bridge_deck_test.py
```

A separate manually shaped corner face was also tested. The straight-sided
version looked too square; a curved version changed the original drawing and
left a visible wedge. Neither is in the prototype. The landing corners still
need hand-authored geometry that closes against the existing surfaces, followed
by a combined pack and actual above/below traversal testing.
