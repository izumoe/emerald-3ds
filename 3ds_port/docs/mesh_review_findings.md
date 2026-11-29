# Mesh review: first programmatic pass

The [layout inventory](mesh_inventory.md) and [sortable CSV](mesh_inventory.csv)
combine the local production build's packed building and terrain data with map
headers, collision cells and the maintained status notes. Run
`python 3ds_port/scripts/voxel_mesh_inventory.py` after regenerating the data.
The binary hashes in the generated report identify exactly what was inspected.

This is a starting queue, not a visual approval. A placed model may cover only
a single prop; a blocked cell without a model may be deliberately flat, a wall,
water, a door or inaccessible space. Generic trees and signs, runtime effects,
map-script changes and the current state of conditional placements are not
fully represented. The local production binaries may lag later source edits.

## Start here

1. **Granite Cave and Steven:** a first pass models 41 blocked rock clusters
   across the three approach floors (17, 18 and 6). Generated relief now raises
   their blocked rock. A hand-supported 1F border closes the back seam in a
   staged emulator view; one B2F landing now has flatter rock, shaped corners
   and individually textured stair treads, with the original hidden Everstone
   still accessible. Staged walks show each floor;
   B1F also shows the actual Flash transition. Review side textures and other
   map edges, model the remaining flat stairs and ledges, and check hardware.
   Steven's room has stepped walls, shelves, an upright entrance and two rock
   models. Review the approach and Steven's walking, darkness and conversation
   camera in-game before advancing to the cave walls.
2. **Petalburg Woods:** the six packed placements are reused entrance fence
   segments; the host view also shows trees, signs and terrain relief. Inspect
   the story encounter route, canopy, borders and remaining flat props.
3. **Oceanic Museum:** freestanding exhibits, the back walls and the open
   reception counters have first-pass models. Review the stairwell, side walls,
   wall displays and the Stern confrontation with the actor and battle staging.
4. **Mt. Chimney:** a trial raised machine revealed machine artwork stretched
   into the crater relief and new edge gaps. The trial was not retained; repair
   the crater and machine together. The scan below gives starting coordinates.
5. **Mossdeep Space Center:** reused desks and stools now have first-pass rear
   window walls and an upstairs railing. Review the stairwell and remaining
   room shell, plus the Steven and Magma scene.
6. **Weather crisis route:** prioritize the known Weather Institute faults,
   Mt. Pyre summit, the partial hideouts, Seafloor Cavern and Cave of Origin.
   Seafloor now has a first-pass terrain treatment, not a completed art review.

The Mt. Pyre indoor pass adds individually raised grave models on all six
floors (264 placements in the focused export), including the pale and blue
memorials. Each floor also has selected wall runs, with passages kept open.
The remaining walls and stairwells still need work. A separate exterior
blocked-rock pass adds depth, but walkable levels and the summit need work.
Victory Road has first-pass rock clusters and blocked-rock terrain relief;
its walkable cave floor remains flat. These are not console approvals.

Shared layouts such as the Pokémon Centers, Marts and common houses deserve
an early furniture pass: one corrected shared model can affect many maps, but
the individual placements and walkable cells still need checking.

### Story cave relief: first pass

The entrance and nine Seafloor rooms, three Victory Road floors, three Granite Cave
approach floors, eight Magma
Hideout rooms, Aqua Hideout 1F, four previously flat Meteor Falls layouts and
the Mt. Pyre exterior have a first pass on selected blocked rock cells. The authoring profile is
`3ds_port/scripts/author_story_cave_relief.py`; its map-specific grids are
saved in `relief_fixes.json`. The generated part joins the rock lattice at
shared edges and eases it to unchanged walkable ground; water, currents,
stairs, doors and machinery are outside that selection. A separate guarded
Granite Cave hand pass raises a B2F landing and stair and supports one existing
1F boulder at the border. The B2F hidden Everstone remains in its original
cell and was collected in an emulator. Other selected cells avoid packed model
footprints and declared events; Wally's two scripted Victory Road positions
were checked separately. Granite's profile uses its own curved-wall tiles and
leaves Steven's separately authored room untouched.
Host checks of the generated pass found no overlapping model or event cells, no budget overruns,
and no sampled hole cells at pitch 40 with an eight-cell scan step. The scan
did flag side and deformed surfaces, so it is not a visual sign-off.

All 27 layouts passed the host chunk and static-model budget check. The host
original-view comparisons matched their previous output: the small pre-existing
waterfall differences in Victory Road B2F and Meteor Falls 1F 2R and existing
Mt. Pyre exterior edge differences were identical.
Four sampled scans reported zero possible-hole cells but many side and
deformed-surface candidates; for example, the Kyogre chamber scan at step 6
flagged 36 side and 129 deformed cells. These are review leads, not distinct
confirmed defects, but the stretched rock visible in the previews means this
is not a finished terrain treatment. Inspect angles, stair landings, moving
objects and story cameras in-game, then measure console performance.

The Mt. Pyre exterior's existing terrace solver was also tried in isolation;
its output exposed large gaps at scenic angles and was not retained. A
separate blocked-rock first pass was kept, but its scan flagged 390 deformed
and 490 flat cells at step 10. The exterior's actual walkable elevations,
summit and Aqua Hideout's interior water banks still need modelling work.

### Petalburg Woods: first inspection

The six building placements at `(12,5)`, `(16,5)`, `(14,38)`, `(18,38)`,
`(34,38)` and `(38,38)` are the short entrance fence segments. Host views of
the north and south entrances show those fences standing, together with the
generic trees and signs. The blocked-tile scan also finds ordinary tree
art, low ledges and 30 visually blank `0x205` cells at map boundaries; a
blocked cell alone is therefore not a reason to put a mesh there. Inspect
the low ledges and encounter route with the actual story camera before
changing them. The host view does not check actors or the full tree canopy.

## Engine and terrain checks

The host build's `voxel_engine_view.py check` was run on 14 selected story
layouts: Petalburg Woods; Steven's room; both Oceanic Museum floors; Meteor
Falls 1F 1R; Mt. Chimney; Weather Institute 1F; Mt. Pyre summit; Aqua Hideout
B1F; both Space Center floors; Seafloor Cavern room 9; Sky Pillar summit; and
Victory Road 1F. It reported no dropped chunk triangles or static-model budget
overruns. This selected-layout run does **not** check connected-map page-arena
budgets, visual quality, dynamic states or actual console memory.

`voxel_view_scan.py LAYOUT_MT_CHIMNEY --step 6 --pitches 40 --list 100`
flagged 17 cells with possible holes, 18 with exposed sides and 58 with flat
rock. Its pixels are accumulated over sampled views; they are not unique
screen pixels or confirmed defects. Cell `(15,11)` accounted for 335 flagged
hole pixels across seven views; inspect that area and nearby crater edges in
the game before changing geometry. The scanner returned its expected nonzero
status because it found candidates.

![Mt. Chimney host scan: textured view above, surface classification and flags below](images/mt-chimney-mesh-scan.png)

The image is an unlit host-renderer diagnostic at target `(12,12)`, pitch 40
and distance 13. It is not a console screenshot; the lower panel is a surface
classification with fault overlays, not the game's final colors.

A separate [machine trial](images/mt-chimney-machine-trial.png) raised the
machine at `(14,5)`, but the existing terrain stretches its artwork onto the
cliff and the trial exposed gaps where the model meets that terrain. Magenta
in this host view is the diagnostic clear color. The trial mesh was removed;
it is a reference for the terrain repair, not a shipped result.

The same scanner was run on three more story maps at pitch 40, sampling every
eight cells:

| Layout | Possible hole cells | Exposed-side cells | Deformed-surface cells | Flat-rock cells |
|---|---:|---:|---:|---:|
| Petalburg Woods | 0 | 0 | 0 | 0 |
| Meteor Falls 1F 1R | 12 | 110 | 67 | 0 |
| Mt. Pyre summit | 77 | 141 | 175 | 208 |

The scanner judges the geometry and terrain roles it knows, so the zeroes in
Petalburg Woods do **not** mean the map is complete or that no flat props are
missing. The other counts identify review locations, not confirmed faults;
intended slopes and deliberately flat surfaces can be flagged. These runs do
not inspect cutscene camera paths or all adjustable camera angles.

## Review before marking complete

For each candidate, inspect the actual art and map state, identify the missing
or defective surface, then check placement, collisions, actors, neighboring
maps and the relevant camera paths. Re-run the appropriate engine scan after
changes and review on a 3DS before marking the status ✅.

### Victory Road level-aware experiment

The cave mound pass above does not model walkable ledges or bridge
underpasses. `scripts/voxel_cave_elevation.py` now reads the original level
labels, cave stair/bridge tiles and collision. Its Victory Road profile
assigns trial physical heights explicitly; the labels themselves are not
heights. It reports ambiguous bridge crossings and proposes gated deck
records, and can create an isolated visual relief trial. The 1F bridge trial
and instructions are in `experiments/victory_road_levels/README.md`.
**It is not installed or gameplay-ready:** bridge actors need separate deck
handling, and the landing joins and rest of the cave still need modelling.

The later [manual review](victory_road_manual_review.md) covers all three
floors and adds isolated entrance and B1F crossing studies. The studies join
their terrain to the surrounding relief, but they remain previews and are
not included in the playable game assets.
