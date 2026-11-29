# More recessed cave entrances

This pass extends the Rusturf mouth technique to seven permanent entrances:

- Granite Cave on Route 106;
- both ends of Fiery Path on Route 112;
- Meteor Falls on Routes 114 and 115;
- both Victory Road entrances at Ever Grande.

Each has its own original rock palette and a shallow, dark recessed back.
Their two original metatiles and warp coordinates are checked explicitly;
the original normal-view outline and colours are preserved. A flat relief
foundation at the path's actual height keeps the models seated on raised
terraces, including Ever Grande's negative local relief. The entrance does
not physically extend through the warp into the next map.

Island Cave looks similar but is changed by a puzzle flag, so it is not in
this static batch. Mt. Pyre's entrance is on a much flatter hillside and
needs terrain work before the mouth can be modelled convincingly.

`build_prototype.py` creates an isolated pack and a relief copy for review;
it must not replace the combined game pack. `render_prototype.py` combines
that pack's entrance models with the existing host scene for inspection; it
is not gameplay footage. [Preview sheet](../../docs/images/cave-mouths/cave-mouths-prototype.png).
The [camera sweep](../../docs/images/cave-mouths/cave-mouths-turntable.gif)
uses the combined pack. The normal build uses `voxel_cave_mouth.py`, its
explicit building specs and the corresponding fixes in `relief_fixes.json`.

The rebuilt pack retained all 8,126 earlier placement/geometry pairs and
added the seven intended placements. A host-renderer budget check passed for
all affected maps, and normal-view comparisons with the prior build matched
across all five maps with trees excluded. All 14 doorway tiles also matched
the source art. These checks do not replace gameplay or hardware review.

```sh
python3 3ds_port/experiments/cave_mouths/build_prototype.py \
  --pack /tmp/cave-mouths.bin --relief /tmp/cave-mouths-relief.bin
python3 3ds_port/experiments/cave_mouths/render_prototype.py \
  --layout LAYOUT_ROUTE114 --at 8,64 --yaw 35 --pitch 40 --dist 6 \
  --pack /tmp/cave-mouths.bin --relief /tmp/cave-mouths-relief.bin \
  --output /tmp/meteor-preview.png
python3 3ds_port/tests/cave_mouth_batch_test.py
```

The host's bright magenta is a diagnostic clear colour around the isolated
map, not an authored sky or a representation of game-world borders. A
walkthrough at several angles and a hardware performance check remain
necessary before the new meshes can be marked as console reviewed.
