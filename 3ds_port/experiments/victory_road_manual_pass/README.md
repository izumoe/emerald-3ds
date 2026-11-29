# Victory Road: manual crossing studies

The original studies are **isolated, non-playable packs**. They take the
earlier level-aware experiment and join it to the actual surrounding relief.
The model pack for each study contains only one bridge. It must not replace
the game's complete `buildings.bin`.

The B1F crossing has since been rebuilt as a physical bridge in the normal
asset generator, with a separately positioned deck and independently blended
terrain depth. The [above/below illustration](../../docs/images/victory-road-manual/basement-physical-routes.png)
uses the actual host-rendered geometry and a manually placed character; it is
not a gameplay recording. Black beyond the map is the host backdrop. Host C
checks sample both levels and stairways at fractional positions, and the full
model pack passes the B1F chunk budget check. An emulator run crossed the
deck and walked beneath it; the player's existing x-ray effect shows when
the bridge covers them. Hardware traversal and the neighboring rock still
need review.

- **1F entrance**, bridge `(12,34)`–`(19,35)`: raised landings, two sloped
  stair flights, a separate deck with a bottom, and hand-adjusted rounded
  corners. [Before/after](../../docs/images/victory-road-manual/entrance-comparison.png) ·
  [Camera sweep](../../docs/images/victory-road-manual/entrance-sweep.gif)
- **B1F**, bridge `(23,8)`–`(28,9)`: a two-tile-high deck with raised
  landings, matching stairs and adjusted rock transitions.
  [One tile versus two](../../docs/images/victory-road-manual/basement-height-comparison.png) ·
  [Low-angle comparison](../../docs/images/victory-road-manual/basement-height-comparison-low.png) ·
  [Camera sweep](../../docs/images/victory-road-manual/basement-two-tile-sweep.gif)
  The older [one-tile B1F image](../../docs/images/victory-road-manual/basement-comparison.png)
  remains available as a historical reference.

The images combine a host dump of the existing scene with the isolated bridge
pack. They contain no actors, gameplay, 3DS stereo or final game lighting.
Magenta beyond a map edge is the host renderer's clear color. The review of
other crossings and all three floors is in
[Victory Road manual review](../../docs/victory_road_manual_review.md).

The landing height is an artistic assignment for game elevation label 4:
16 pixels (one tile) in the 1F study and **32 pixels (two tiles)** in B1F.
The B1F underside is 30 pixels above the nominal lower floor because the deck
is two pixels thick. Labels themselves are not physical heights; the 15 label
on shared bridge cells retains the actor's incoming elevation. Both models
have an underside and elevation-gated deck records.

The original studies use the drawn-depth convention: they shift a raised
bridge and its upper actor south by the height. That does not line up with a
lower actor in the same original map cell. The integrated B1F crossing fixes
this with a zero-depth-shift deck and local depth lattices for its landings;
unconverted bridges retain the old behavior. The physical B1F model uses a
textured backing below the landing edges to close exposed gaps.

`entrance.json` and `basement.json` contain the reviewed grid/cut edits and
their expected original map blocks and relief. The builder refuses a changed
input rather than silently overwriting later work. It preserves the rest of
the source relief and refuses output inside the game's voxel directory.
The earlier automatic profile provided a starting point; the cliff joins and
corner cross-sections were adjusted in these saved patches. The original B1F
patch remains as `basement-one-tile.json` for comparison.

## Reproduce

From the integration repository, with `build/production` prepared:

```sh
python3 3ds_port/experiments/victory_road_manual_pass/build_preview.py entrance \
  --pack /tmp/victory-entry-model.bin --relief /tmp/victory-entry-relief.bin
python3 3ds_port/experiments/victory_road_manual_pass/render_preview.py entrance \
  --pack /tmp/victory-entry-model.bin --relief /tmp/victory-entry-relief.bin \
  --output /tmp/victory-entry.png --yaw 35 --pitch 40
python3 3ds_port/experiments/victory_road_manual_pass/scan_preview.py entrance \
  --pack /tmp/victory-entry-model.bin --relief /tmp/victory-entry-relief.bin
python3 3ds_port/tests/victory_manual_pass_test.py
python3 3ds_port/experiments/victory_road_manual_pass/build_physical.py \
  --pack /tmp/victory-b1f-physical.bin --relief /tmp/victory-b1f-physical-relief.bin
python3 3ds_port/tests/victory_physical_walk_test.py
```

Use `basement` and separate temporary paths to reproduce the two-tile B1F
study, or `basement-one-tile` for the older version. The composite scan uses
both the normal scene and the study model. Sampling targets every four cells
in the B1F working box and testing yaw 0°, 35°, 75° and 145° found no possible
holes in that box after adding the backing. At 145°, six possible holes were
still visible outside the box; those same cells were present in the baseline
scene. For that angled, local check append `--yaw 145 --local-only` to the
scan command. The scanner also flags many side/deformed surfaces, including
stretched rock; intended slopes may be included. These are review candidates,
and a sample is no proof of watertightness from every angle.

The tests verify the original studies and the new physical deck lookup,
height/depth alignment, stair interpolation and map origins. A combined
full-pack host scene also passes the chunk budget check; this is not a
substitute for hardware testing.
