"""Raise the Sky Pillar summit's upper paving and its two-tile stair.

Both summit layouts use the same stair and warp but differ in their rocks.
Keep the physical x/z positions and game collision unchanged; independent
depth stops the rise shifting actors, the doorway and rock artwork forward.
"""
from pathlib import Path

import voxel_landmark_stairs as stairs
import voxel_relief_fixes as vf

LAYOUTS = ('LAYOUT_SKY_PILLAR_TOP', 'LAYOUT_SKY_PILLAR_TOP_CLEAN')


def apply_relief(relief, selected=None):
    for name in LAYOUTS:
        if selected is not None and name not in selected:
            continue
        entry = vf.layout_entry(name)
        if (entry['width'], entry['height']) != (27, 24):
            raise ValueError(f'{name}: summit dimensions changed')
        blocks = vf.blocks(entry)
        for x, y, tile in ((11, 13, 0x29d), (12, 13, 0x29e),
                           (11, 14, 0x29d), (12, 14, 0x29e),
                           (16, 14, 0x24c)):
            if blocks[y * entry['width'] + x] & 0x3ff != tile:
                raise ValueError(f'{name}: stairs or doorway changed at {x},{y}')
        lid = vf.layout_index(name)
        previous = relief['layouts'].get(lid)
        if previous and (previous['cells'] or previous['base'] or previous.get('belt')):
            raise ValueError(f'{name}: summit already has relief; review it first')
        table = dict(w=27, h=24, flags=0, base=0, belt=0, ease=0,
                     level=False, cells={})
        relief['layouts'][lid] = table
        for y in range(2, 15):
            for x in range(27):
                rows = {2: (0, 4, 8, 12, 16),
                        13: (16, 14, 12, 10, 8),
                        14: (8, 6, 4, 2, 0)}.get(y, (16,) * 5)
                table['cells'][x, y] = [h for h in rows for _ in range(5)]
                key = (lid, x, y)
                if key in relief['depths'] or key in relief['cuts']:
                    raise ValueError(f'{name}: pre-existing cut or depth at {x},{y}')
                relief['depths'][key] = [0] * 25
                if x in (11, 12) and y in (13, 14):
                    relief['cuts'][key] = [vf.NO_VARIANT, 0, vf.NONE16,
                                           vf.NONE16, 0, stairs.STAIRS_FLAG]


def apply_relief_file(path, selected=None):
    if selected is not None and not set(LAYOUTS).intersection(selected):
        return
    path = Path(path)
    relief = vf.parse(path.read_bytes())
    apply_relief(relief, selected)
    path.write_bytes(vf.pack(relief))
    print('Sky Pillar summit: raised paving and stairs in both map states')
