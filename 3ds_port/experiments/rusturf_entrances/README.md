# Rusturf Tunnel exterior entrances

Route 116's mountain and the Verdanturf approach already have terrain relief;
the Rusturf Tunnel interior has separately authored relief. This pass targets
the three exterior tunnel mouths: Route 116 at (47,8) and (65,10), and
Verdanturf at (8,1). It gives the previously flat black opening a shallow
recess with a dark back, rock sides and a small overlap behind the contour to
keep grass from showing through at oblique angles. It does not change map
collision, warp coordinates or the tunnel interior.

The model reads the original two-tile mouth, keeps its outline at the normal
projection and shades only its hidden rock surfaces. The reference-model
verification reported zero wrong, missing or extra pixels and zero texture
density faults. The combined model pack preserves all 8,123 previous
placement/geometry pairs and adds exactly the three mouths. The host
renderer reports no dropped chunks on Route 116, Verdanturf or inside
Rusturf Tunnel; a re-solve of the two exterior maps preserved their existing
relief around the new models. Normal-view comparisons match the original
pixels at all six doorway tiles, and match the previous build across both
exterior maps (with trees excluded from that comparison). Other parts of
these maps still have pre-existing differences and faults. The host
rendering omits the rest of the world beyond the map boundary (magenta in
some screenshots); it is not a gameplay or 3DS performance test.

[Route 116 before/after angle preview](../../docs/images/rusturf-entrances/route116-comparison.gif) ·
[Route 116 west](../../docs/images/rusturf-entrances/route116-final.png) ·
[Route 116 east](../../docs/images/rusturf-entrances/route116-east-final.png) ·
[Verdanturf, reframed to keep the isolated-map edge out of view](../../docs/images/rusturf-entrances/verdanturf-reframed.png)

`build_mouth_prototype.py` generates a small isolated model pack and relief
copy for diagnostics. It contains only the entrance model and must not
replace the full game pack. `render_mouth_prototype.py` combines that model's
scene with the existing pack for before/after review. Normal builds instead
use `scripts/voxel_cave_mouth.py` through `voxel_building_specs.py` and the
six matching relief removals in `assets/voxel/relief_fixes.json`.

```sh
python3 3ds_port/experiments/rusturf_entrances/build_mouth_prototype.py \
  --pack /tmp/rusturf-mouth.bin --relief /tmp/rusturf-relief.bin
python3 3ds_port/experiments/rusturf_entrances/render_mouth_prototype.py \
  --pack /tmp/rusturf-mouth.bin --relief /tmp/rusturf-relief.bin \
  --output /tmp/rusturf-preview.png --at 47,9 --yaw 32 --pitch 35 --dist 6.5
python3 3ds_port/tests/rusturf_mouth_test.py
```

Still needed: an in-game walk into and out of all three entrances, with the
camera at normal and oblique angles, and a console performance check. The
model is a first pass; it is not a continuation of the actual tunnel interior
through the warp.
