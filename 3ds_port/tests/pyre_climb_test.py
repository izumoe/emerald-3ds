"""Check the exported Mt. Pyre climb's levels, treads and shared edges."""

import os
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[2]
game = root if (root / 'data/layouts/layouts.json').exists() else root / 'build/production'
sys.path.insert(0, str(game / '3ds_port/scripts'))
import voxel_relief_fixes as vf

path = Path(os.environ.get('VOXEL_RELIEF', game / '3ds_port/romfs/voxel/relief.bin'))
relief = vf.parse(path.read_bytes())
name = 'LAYOUT_MT_PYRE_EXTERIOR'
lid = vf.layout_index(name)
entry = vf.layout_entry(name)
w, h = entry['width'], entry['height']
cells = relief['layouts'][lid]['cells']
blocks = vf.blocks(entry)

# These samples follow the actual connected route from the entrance to the
# summit warp. Their heights are artistic physical levels, not GBA labels.
for point, expected in (((10, 42), 0), ((27, 37), 16), ((9, 28), 32),
                        ((24, 20), 48), ((19, 10), 64)):
    assert cells[point][12] == expected, point

stair_cells = 0
for y in range(h):
    for x in range(w):
        here = cells[(x, y)]
        assert relief['depths'][(lid, x, y)] == [0] * 25
        if x + 1 < w:
            right = cells[(x+1, y)]
            assert [here[i] for i in (4, 9, 14, 19, 24)] == [right[i] for i in (0, 5, 10, 15, 20)]
        if y + 1 < h:
            assert here[20:25] == cells[(x, y+1)][0:5]
        block = blocks[y*w+x]
        if (block & 0x3ff) in (0x0af, 0x0cf) and not ((block >> 10) & 3):
            assert relief['cuts'][(lid, x, y)] == [vf.NO_VARIANT, 0, vf.NONE16,
                                                    vf.NONE16, 0, 253]
            stair_cells += 1
assert stair_cells == 39
print('PASS: Mt. Pyre climb levels, stair cells and terrain edges are continuous')
