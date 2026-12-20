"""Check the exported summit stair geometry and actor-height continuity."""

import os
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[2]
port = root / '3ds_port'
game = root if (root / 'data/layouts/layouts.json').exists() else root / 'build/production'
sys.path.insert(0, str(game / '3ds_port/scripts'))
import voxel_relief_fixes as vf
import reliefbin

path = Path(os.environ.get('VOXEL_RELIEF', game / '3ds_port/romfs/voxel/relief.bin'))
blob = path.read_bytes()
relief = vf.parse(blob)
lid = vf.layout_index('LAYOUT_MT_PYRE_SUMMIT')
assert lid == 303  # renderer's summit-specific stair material
cells = relief['layouts'][lid]['cells']
depths = relief['depths']
# Each flight ramps one tile down its own cell; the step table cuts it into
# four treads, so no cell of the flight carries a depth record.
for y, rows in ((10, (48, 44, 40, 36, 32)),
                (14, (32, 28, 24, 20, 16)),
                (17, (16, 12, 8, 4, 0))):
    for x in (22, 23, 24):
        assert cells[(x, y)] == [height for height in rows for _ in range(5)]
        assert depths.get((lid, x, y)) is None
steps = reliefbin.load_steps_blob(blob)
for y in (10, 14, 17):
    for x in (22, 23, 24):
        assert steps[(lid, x, y)] == 0xe0e0

# The neighboring corners keep the terrain solve's cuts.
assert relief['cuts'][(lid, 19, 15)] == [8, 16, 1, vf.NONE16, 0, 1]
assert relief['cuts'][(lid, 27, 15)] == [7, 16, 1, 0x70, 0, 17]

# The eastern middle-terrace corner mirrors the western one; the walkable
# stair path is intact.
for y in (12, 13):
    west = cells[(21, y)]
    east = cells[(25, y)]
    assert east == [west[j*5+4-i] for j in range(5) for i in range(5)]
assert relief['cuts'][(lid, 25, 12)] == [7, 32, 1, 0x70, 0, 17]
assert relief['cuts'][(lid, 25, 13)] == [vf.NO_VARIANT, 16, 1, vf.NONE16, 0, 0]

# Both flights and the landing must join in height and depth. Actor positions
# use the height lattice.
for y in range(10, 18):
    for x in (22, 23, 24):
        for data in (cells, {(a, b): d for (i, a, b), d in depths.items() if i == lid}):
            here = data.get((x, y), cells.get((x, y), [0] * 25))
            if x < 24:
                right = data.get((x+1, y), cells.get((x+1, y), [0] * 25))
                assert [here[i] for i in (4, 9, 14, 19, 24)] == [right[i] for i in (0, 5, 10, 15, 20)]
            if y < 17:
                below = data.get((x, y+1), cells.get((x, y+1), [0] * 25))
                assert here[20:25] == below[0:5]

print('PASS: summit flights carry stepped treads and continuous actor heights')
