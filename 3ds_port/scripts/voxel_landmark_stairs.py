"""Guarded, walkable stair corrections for three outdoor landmarks.

Height lattices carry actors smoothly. Independent depth lattices make room
for actual treads without changing collision, warp cells, or other maps.
The renderer treats cut flag 253 as a stair cell. The Slateport doorway uses
a separate building mesh and its very shallow height lattice only for actors.
"""
from copy import deepcopy
from pathlib import Path

import voxel_relief_fixes as vf

STAIRS_FLAG = 253
LILY = 'LAYOUT_LILYCOVE_CITY'
MOSS = 'LAYOUT_MOSSDEEP_CITY'
SLATE = 'LAYOUT_SLATEPORT_CITY'


def _guard_tiles(name, expected):
    entry = vf.layout_entry(name)
    blocks = vf.blocks(entry)
    for (x, y), metatile in expected.items():
        if blocks[y * entry['width'] + x] & 0x3ff != metatile:
            raise ValueError(f'{name} {x},{y}: stair artwork changed; review it')


def _guard_row(cells, x, y, rows):
    grid = cells.get((x, y))
    expected = [height for height in rows for _ in range(5)]
    if grid != expected:
        raise ValueError(f'stair terrain at {x},{y} changed; review its heights')


def _blend_depths(relief, name, core, fade, target):
    """Open the flight along z, blending back on neighboring level ground."""
    lid = vf.layout_index(name)
    cells = relief['layouts'][lid]['cells']
    depths = relief.setdefault('depths', {})
    x0, y0, x1, y1 = core
    left, north, right, south = fade

    def factor(x, y):
        fx = min(1., max(0., (x - x0 + left) / left), max(0., (x1 + right - x) / right))
        fy = min(1., max(0., (y - y0 + north) / north), max(0., (y1 + south - y) / south))
        return fx * fy

    for (x, y), grid in cells.items():
        if not (x0-left-1 <= x <= x1+right and y0-north-1 <= y <= y1+south):
            continue
        key = (lid, x, y)
        if key in depths and depths[key] != grid:
            raise ValueError(f'{name} {x},{y}: independent depth already authored')
        out = [round(h + (target-h) * factor(x+i/4, y+j/4))
               for j in range(5) for i, h in enumerate(grid[j*5:j*5+5])]
        if out != grid:
            depths[key] = out


def _validate_seams(before, after, lid, name):
    """Keep formerly joined edges joined and do not fold a surface backward."""
    old = before['layouts'].get(lid, {'cells': {}})['cells']
    new = after['layouts'][lid]['cells']

    def grid(pack, cells, at, depth):
        height = cells.get(at, [0] * 25)
        return pack.get('depths', {}).get((lid, *at), height) if depth else height

    edges = ((1, 0, (4, 9, 14, 19, 24), (0, 5, 10, 15, 20)),
             (0, 1, (20, 21, 22, 23, 24), (0, 1, 2, 3, 4)))
    for x, y in new:
        for depth in (False, True):
            original = grid(before, old, (x, y), depth)
            result = grid(after, new, (x, y), depth)
            if depth:
                for j in range(4):
                    for i in range(5):
                        old_run = 4 + original[(j+1)*5+i] - original[j*5+i]
                        new_run = 4 + result[(j+1)*5+i] - result[j*5+i]
                        if new_run < 0 and new_run < old_run:
                            raise ValueError(f'{name} {x},{y}: depth folds backwards')
            for dx, dy, aa, bb in edges:
                neighbor = (x+dx, y+dy)
                a = grid(before, old, neighbor, depth)
                b = grid(after, new, neighbor, depth)
                if ([original[i] for i in aa] == [a[i] for i in bb]
                        and [result[i] for i in aa] != [b[i] for i in bb]):
                    raise ValueError(f'{name} {x},{y}: new {"depth" if depth else "height"} seam')


def apply_relief(relief, selected=None):
    """Apply to a parsed relief pack, checking the map and existing surfaces."""
    wanted = {LILY, MOSS, SLATE} if selected is None else {LILY, MOSS, SLATE} & set(selected)
    if not wanted:
        return
    before = deepcopy(relief)
    lily_tiles = {(x, y): mt for y, row in ((7, (0x219, 0x21a, 0x21b, 0x21c)),
                                            (8, (0x221, 0x222, 0x223, 0x224)))
                  for x, mt in zip(range(10, 14), row)}
    moss_tiles = {(x, y): mt for y in (18, 19, 21, 22)
                  for x, mt in zip(range(63, 66), (0x0af, 0x0cf, 0x0cf))}
    slate_tiles = {(x, y): mt for x in (30, 31)
                   for y, mt in ((25, 0x322), (26, 0x32a), (27, 0x332))}
    for name, tiles in ((LILY, lily_tiles), (MOSS, moss_tiles), (SLATE, slate_tiles)):
        if name in wanted:
            _guard_tiles(name, tiles)

    if LILY in wanted:
        lily_id = vf.layout_index(LILY)
        cells = relief['layouts'][lily_id]['cells']
        already_ramped = all(
            cells.get((x, 7)) == [h for h in (64, 62, 60, 58, 56) for _ in range(5)]
            and cells.get((x, 8)) == [h for h in (56, 54, 52, 50, 48) for _ in range(5)]
            for x in (11, 12)
        )
        if not already_ramped:
            for x in (11, 12):
                _guard_row(cells, x, 7, (64, 64, 64, 64, 64))
                _guard_row(cells, x, 8, (64, 60, 56, 52, 48))
            for y in (7, 8):
                for x in (10, 11, 12, 13):
                    original = cells[(x, y)]
                    result = []
                    for j in range(5):
                        target = 64 - 2 * ((y-7)*4 + j)
                        for i in range(5):
                            edge = original[j*5 + (4 if x == 10 else 0)]
                            factor = i/4 if x == 10 else (4-i)/4 if x == 13 else 1.
                            value = target if x in (11, 12) else original[j*5+i] + (target-edge)*factor
                            result.append(round(value/2)*2)  # this layout stores 2-pixel units
                    cells[(x, y)] = result
        _blend_depths(relief, LILY, (10, 7, 14, 9), (2, 2, 2, 2), 56)

    if MOSS in wanted:
        moss_id = vf.layout_index(MOSS)
        moss_cells = relief['layouts'][moss_id]['cells']
        for x in (63, 64, 65):
            for y, rows in ((18, (128, 124, 120, 116, 112)),
                            (19, (112, 108, 104, 100, 96)),
                            (21, (96, 92, 88, 84, 80)),
                            (22, (80, 76, 72, 68, 64))):
                _guard_row(moss_cells, x, y, rows)
        _blend_depths(relief, MOSS, (61, 18, 67, 23), (2, 4, 3, 4), 96)

    for name, xs, ys in ((LILY, range(11, 13), (7, 8)),
                         (MOSS, range(63, 66), (18, 19, 21, 22))):
        if name not in wanted:
            continue
        lid = vf.layout_index(name)
        for y in ys:
            for x in xs:
                old = relief['cuts'].get((lid, x, y))
                if old and (old[0] != vf.NO_VARIANT or old[3:] != [vf.NONE16, 0, 0]):
                    raise ValueError(f'{name} {x},{y}: existing cut needs review')
                relief['cuts'][(lid, x, y)] = [vf.NO_VARIANT, 0, vf.NONE16, vf.NONE16, 0, STAIRS_FLAG]

    if SLATE in wanted:
        slate_id = vf.layout_index(SLATE)
        entry = vf.layout_entry(SLATE)
        layout = relief['layouts'].setdefault(slate_id, {'w': entry['width'], 'h': entry['height'],
                                                         'flags': 0, 'base': 0, 'cells': {}})
        if layout['base'] != 0:
            raise ValueError('Slateport ground level changed; review the museum stairs')
        for x in (30, 31):
            across = (0, .5, 1, 1, 1) if x == 30 else (1, 1, 1, .5, 0)
            for y, rows in ((25, (0, 1, 2, 3, 4)), (26, (4, 4, 4, 4, 4)),
                            (27, (4, 2, 0, 0, 0))):
                if any(layout['cells'].get((x, y), [0] * 25)) or (slate_id, x, y) in relief['depths']:
                    raise ValueError(f'{SLATE} {x},{y}: existing terrain needs review')
                layout['cells'][(x, y)] = [round(h * f) for h in rows for f in across]
                relief['depths'][(slate_id, x, y)] = [0] * 25

    for name in wanted:
        _validate_seams(before, relief, vf.layout_index(name), name)


def apply_relief_file(path, selected=None):
    if selected is not None and not ({LILY, MOSS, SLATE} & set(selected)):
        return
    path = Path(path)
    relief = vf.parse(path.read_bytes())
    apply_relief(relief, selected)
    path.write_bytes(vf.pack(relief))
    print('Landmark stairs: Lilycove Museum, Mossdeep Space Center and Slateport Oceanic Museum')
