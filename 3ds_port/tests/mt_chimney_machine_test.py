"""Check the crater backing and the freestanding meteorite machine."""

import os
from pathlib import Path
import sys
import tempfile

root = Path(__file__).resolve().parents[2]
game = root if (root / 'data/layouts/layouts.json').exists() else root / 'build/production'
sys.path.insert(0, str(game / '3ds_port/scripts'))
import gen_voxel_buildings as gen
import voxel_building_specs as specs
import voxel_engine_view as engine
import voxel_relief_fixes as vf

relief_path = Path(os.environ.get('VOXEL_RELIEF', game / '3ds_port/romfs/voxel/relief.bin'))
buildings_path = Path(os.environ.get('VOXEL_BUILDINGS', game / '3ds_port/romfs/voxel/buildings.bin'))
relief = vf.parse(relief_path.read_bytes())
lid = vf.layout_index('LAYOUT_MT_CHIMNEY')
assert relief['layouts'][lid]['belt'] == 2
# The terraces cut the crater from the drawing's own tiles; behind the machine
# the machine's own metatiles (its top 0x355, its face 0x304) give way to the
# clean cliff, or they would stretch the machine down the cliff.
assert relief['cuts'][(lid, 14, 5)] == [vf.NO_VARIANT, 16, vf.NONE16, 0x274, 0xff, 0]
assert relief['cuts'][(lid, 14, 6)] == [vf.NO_VARIANT, 112, 0x272, 0x31c, 0xff, 8]
for y in (7, 8):
    assert relief['cuts'][(lid, 14, y)][2] == 0x272
for y in (5, 6, 7, 8):
    record = relief['cuts'][(lid, 14, y)]
    assert 0x355 not in (record[2], record[3]) and 0x304 not in (record[2], record[3])
placements = engine.Buildings(str(buildings_path)).placements
assert any(p[0] == lid and p[2:4] == (14, 5) for p in placements)
assert any(p[0] == lid and p[2:4] == (16, 7) for p in placements)
assert any(p[0] == lid and p[2:4] == (23, 7) for p in placements)

# The two backing sheets must stay below every point of every original
# walkable cell that overlaps them in rendered x/z, including stair edges.
# Their anchor is on the lava-height cell, whose lift and depth are 112 px.
entry = vf.layout_entry('LAYOUT_MT_CHIMNEY')
blocks = vf.blocks(entry)
cells = relief['layouts'][lid]['cells']
assert cells[(16, 7)][12] == 112
assert relief['depths'].get((lid, 16, 7), cells[(16, 7)])[12] == 112
assert cells[(23, 7)][12] == 112
assert relief['depths'].get((lid, 23, 7), cells[(23, 7)])[12] == 112
for y in range(entry['height']):
    for x in range(12, 28):
        if blocks[y * entry['width'] + x] & 0xc00:
            continue
        height = cells.get((x, y), [0] * 25)
        depth = relief['depths'].get((lid, x, y), height)
        for j in range(5):
            for i in range(5):
                px, pz = x + i / 4, y + j / 4 + depth[j * 5 + i] / 16
                if 12 <= px <= 18 and 16 <= pz <= 22:
                    assert height[j * 5 + i] >= 108, (x, y, i, j, 'lower')
                if 12 <= px <= 15 and 15 <= pz <= 21:
                    assert height[j * 5 + i] >= 120, (x, y, i, j, 'upper')
                if 22 <= px <= 27 and 11 <= pz <= 19:
                    assert height[j * 5 + i] >= 108, (x, y, i, j, 'east')

# The model is a freestanding visual: it must not replace the slope or alter
# actor heights. Its own original-view proof must remain pixel-exact.
all_specs = specs.SPECS
try:
    names = {'mt_chimney_meteorite_machine', 'mt_chimney_crater_backing', 'mt_chimney_crater_backing_east'}
    specs.SPECS = [s for s in all_specs if s.get('name') in names]
    models = gen.build_models('mt_chimney')
finally:
    specs.SPECS = all_specs
assert {m.name for m in models} == names and all(m.owned == set() for m in models)
with tempfile.TemporaryDirectory(prefix='chimney-verify-') as tmp:
    gen.DIAGNOSTICS = tmp
    assert gen.verify(models, tmp, complete=False)
print('PASS: meteorite model and its crater backing')
