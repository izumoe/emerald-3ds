# Granite Cave ladders

The 14 ladder warp tiles across 1F, B1F and B2F now have geometry. The
descending drawing has a recessed opening, with the ladder resting on its far
lip and extending down the inside wall. The
ascending drawings have raised, slightly leaning rails and rungs. The timber
colors come from the original ladder tile; the floor matches the surrounding
cave. The two connected floors remain separate maps, so the upper end of an
ascending ladder does not physically connect to a rendered ceiling.

This affects only Granite Cave's three approach layouts and their original
ladder metatiles. Collision and warp data remain the game's own. With the
prepared production tree and scene assets, check each warp tile and the
actual emitted geometry with:

```sh
python3 3ds_port/tests/granite_ladder_mesh_test.py
```

A staged emulator walk traversed the 1F to B1F ladder and returned. Review the
other ladder transitions, silhouettes and stereo on a 3DS; host mesh views
cannot verify the complete game interaction or hardware performance.
