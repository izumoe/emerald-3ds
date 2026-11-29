# Granite Cave and Rusturf stair refinement

The B2F Granite Cave Everstone landing now has a level top and a simpler,
joined front profile. The 5-by-5 height grids in its hand-authored patch no
longer add the generated rock's extra bumps above the one-tile platform. The
front corners taper to the surrounding cave, and the stair keeps its original
smooth actor-height ramp. A staged emulator walk reached the landing and
collected the original hidden Everstone.

Rusturf Tunnel's three stair tiles `(8,3)`, `(4,6)` and `(29,10)` previously
used drawn depth equal to their height. This put the top and bottom of each
stair at the same world depth. They now have a half-tile run and four treads.
The surrounding rock uses the same half-depth rule throughout the tunnel,
so the walls lean at the same angle as the stairs instead of standing upright.
The outer rock belt follows the same displacement to meet the map edge. The
original height grids, collision, map cells, warps and events are unchanged;
actors sample the revised depth alongside the terrain. The rescue scene,
alternative camera angles and stereo on a physical console need playtesting.

Both cave drawings use four painted light bands. Their new mesh sampling puts
one band on each tread and the dark rows on its riser. The change is restricted
to the two layouts and their actual stair metatiles; Mt. Pyre's different
stair artwork and other maps retain their own sampling.

The Granite adjustments live in `assets/voxel/caves/granite_manual.json` and
the saved relief data. Rusturf's original and revised cell data, original map
blocks and map digest are recorded in `assets/voxel/caves/rusturf_stairs.json`;
the playable edits are in `relief_fixes.json`. The tests check the map and
height digests, every terrain depth grid and unaffected event locations.

With the prepared production tree and generated relief in place:

```sh
python3 3ds_port/scripts/author_story_cave_relief.py --check
python3 3ds_port/tests/story_cave_relief_test.py
python3 3ds_port/tests/cave_stairs_test.py
python3 3ds_port/tests/cave_stairs_mesh_test.py
python3 3ds_port/tests/landmark_stairs_runtime_test.py
```

The stair test samples the real runtime's actor heights and depths. The mesh
test examines the actual emitted triangles and texture coordinates for every
new flight, and checks for dropped chunks. Host views do not replace a review
of camera angles, cave lighting, story actors or stereo performance on a 3DS.
