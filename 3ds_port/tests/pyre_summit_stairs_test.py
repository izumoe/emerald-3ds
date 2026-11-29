"""Check the exported summit stair geometry and actor-height continuity."""

import os
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[2]
port = root / '3ds_port'
game = root if (root / 'data/layouts/layouts.json').exists() else root / 'build/production'
sys.path.insert(0, str(game / '3ds_port/scripts'))
import voxel_relief_fixes as vf

path = Path(os.environ.get('VOXEL_RELIEF', game / '3ds_port/romfs/voxel/relief.bin'))
relief = vf.parse(path.read_bytes())
lid = vf.layout_index('LAYOUT_MT_PYRE_SUMMIT')
assert lid == 303  # renderer's summit-specific stair material
cells = relief['layouts'][lid]['cells']
depths = relief['depths']
for y, rows in ((10, (32, 28, 24, 20, 16)),
                (14, (16, 14, 12, 10, 8)),
                (17, (8, 6, 4, 2, 0))):
    for x in (22, 23, 24):
        grid = cells[(x, y)]
        assert grid == [height for height in rows for _ in range(5)]
        if y != 17:
            assert depths[(lid, x, y)] == [16] * 25
        assert relief['cuts'][(lid, x, y)] == [vf.NO_VARIANT, 0, vf.NONE16,
                                               vf.NONE16, 0, 253]

# The neighboring corners keep their existing ground/backing but no longer
# use the masks that made the clear color visible beside the landing.
assert relief['cuts'][(lid, 19, 15)] == [vf.NO_VARIANT, 0, 1, vf.NONE16, 255, 1]
assert relief['cuts'][(lid, 27, 15)] == [vf.NO_VARIANT, 0, 1, 0x079, 240, 1]

# The eastern middle-terrace corner should join the raised path rather than
# dropping several vertices to zero. The matching west corner has the same
# shape reversed; both cells are blocked, so the walkable stair path is intact.
for y in (12, 13):
    west = cells[(21, y)]
    east = cells[(25, y)]
    assert east == [west[j*5+4-i] for j in range(5) for i in range(5)]
    assert [east[j*5] for j in range(5)] == [16] * 5
    assert relief['cuts'][(lid, 25, y)][1] == 16

# Both flights and the landing must join in height and depth. Actor positions
# use the height lattice; drawing the treads uses the independent depth.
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

print('PASS: summit flights have physical treads and continuous actor heights')
