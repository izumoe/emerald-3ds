# Story-controlled cave entrances

This pass models six physical entrances: Island Cave, Desert Ruins, Ancient
Tomb, Magma Hideout, the Sky Pillar approach and Artisan Cave's west
entrance. Desert Ruins is placed in both Route 111 layouts, including the
one without Mirage Tower.

The three Regi entrances and Magma Hideout each have two models: the
recessed opening and the original closed rock. Their placements are guarded
by the upper metatile in the live map, so the game chooses the correct model
when its existing scripts change the tiles. Both models sit on a flat relief
foundation at the path's height. The existing events, flags, collision and
warps are unchanged. Artisan Cave's west entrance and the Sky Pillar
approach are permanent recessed mouths. The east entrance still needs an
atlas-budget fix: adding it caused texture changes on a nearby building.

Two cliff corners directly above Magma Hideout also use their full rock
tiles to close a pre-existing gap. A sampled host scan reduced visible hole
pixels in that area from 6,709 to 33; other Jagged Pass terrain faults remain.

The isolated pack and relief copy below are for host inspection only. They
must not replace the full game assets. `state_preview.py` can temporarily
substitute the two closed metatiles in the host dump; this checks rendering
of both states but does not execute the game's event scripts or save flags.
The [open/closed preview sheet](../../docs/images/story-cave-mouths/story-door-states.png)
shows the four switched locations using the combined host renderer.
The [camera sweep](../../docs/images/story-cave-mouths/story-caves-sweep.gif)
shows four of the open entrances.

```sh
python3 3ds_port/experiments/story_cave_mouths/build_prototype.py \
  --pack /tmp/story-caves.bin --relief /tmp/story-caves-relief.bin
python3 3ds_port/experiments/story_cave_mouths/state_preview.py \
  --layout LAYOUT_ROUTE105 --at 9,21 --state closed \
  --pack /tmp/story-caves.bin --relief /tmp/story-caves-relief.bin \
  --output /tmp/island-closed.png
python3 3ds_port/tests/story_cave_mouth_test.py
python3 3ds_port/tests/voxel_building_when_test.py
```

Host tests compare the opening and closed-state art in the original
projection, confirm the matching live condition is packed for each model,
and render the expected model for each simulated state. The combined pack
preserves all 8,133 previous placement/geometry pairs. Full-map host
comparisons in both states matched the prior build, except for the 22 pixels
corrected at the two Jagged Pass cliff corners; the east Frontier map also
matched the prior build. These comparisons exclude trees. Walk through the
actual events in game, including opening Magma Hideout on camera, and check
the changes on hardware before marking the entrances reviewed.
