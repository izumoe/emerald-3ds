"""First-pass blocked-rock relief around Mt. Pyre's Route 122 entrance.

The old automatic terrace solver counted the island's repeated rock fill as
hundreds of levels. This bounded height field instead rises gradually inside
the connected island, up to three tiles high, while preserving the shore,
water and walkable entrance. The six entrance-model cells stay level so the
model's ground and the player's doorway do not float above the grass.
"""
from collections import deque
import hashlib
from pathlib import Path

import voxel_relief_fixes as vf

LAYOUT = 'LAYOUT_ROUTE122'
MAP_SHA256 = 'ae966105f4ec3b21aeb164719f77c28870b49f1ad004af4090570b8bf0156544'
ROCK = {0x06c, 0x070, 0x071, 0x072, 0x073, 0x074, 0x075, 0x078, 0x079,
        0x07a, 0x07b, 0x07c, 0x07d, 0x089, 0x090, 0x091, 0x092, 0x0a1,
        0x0a9, 0x0be, 0x0bf}


def apply_relief(relief, selected=None):
    if selected is not None and LAYOUT not in selected:
        return
    entry = vf.layout_entry(LAYOUT)
    data = (Path(vf.ROOT) / entry['blockdata_filepath']).read_bytes()
    if hashlib.sha256(data).hexdigest() != MAP_SHA256:
        raise ValueError('Route 122 map changed; review Mt. Pyre before applying relief')
    blocks = vf.blocks(entry)
    w, h = entry['width'], entry['height']
    allowed = {(x, y) for y in range(h) for x in range(w)
               if (blocks[y*w+x] & 0x3ff) in ROCK and (blocks[y*w+x] >> 10) & 3
               and not (21 <= x <= 23 and 28 <= y <= 29)}
    rock = {(20, 28)}
    if not rock <= allowed:
        raise ValueError('Mt. Pyre island seed is no longer blocked rock')
    queue = deque(rock)
    while queue:
        x, y = queue.popleft()
        for p in ((x+1, y), (x-1, y), (x, y+1), (x, y-1)):
            if p in allowed and p not in rock:
                rock.add(p)
                queue.append(p)
    if len(rock) != 495:
        raise ValueError('Mt. Pyre island footprint changed; review its rock')

    # Each lattice vertex touching non-rock is fixed at ground level. The
    # distance transform joins neighboring rock cells and avoids shore gaps.
    gw, gh = w*4+1, h*4+1
    distance = [[10_000] * gw for _ in range(gh)]
    queue = deque()
    for y in range(gh):
        for x in range(gw):
            around = {(cx, cy) for cx in ((x-1)//4, x//4) for cy in ((y-1)//4, y//4)
                      if 0 <= cx < w and 0 <= cy < h}
            if not around or not around.issubset(rock):
                distance[y][x] = 0
                queue.append((x, y))
    while queue:
        x, y = queue.popleft()
        d = distance[y][x] + 1
        if d > 24:
            continue
        for nx, ny in ((x+1, y), (x-1, y), (x, y+1), (x, y-1)):
            if 0 <= nx < gw and 0 <= ny < gh and d < distance[ny][nx]:
                distance[ny][nx] = d
                queue.append((nx, ny))

    lid = vf.layout_index(LAYOUT)
    layout = relief['layouts'].setdefault(lid, {'w': w, 'h': h, 'flags': 0, 'base': 0, 'cells': {}})
    for x, y in rock:
        if any(layout['cells'].get((x, y), [0] * 25)) or (lid, x, y) in relief.get('depths', {}):
            raise ValueError(f'Route 122 {x},{y}: existing relief needs review')
        grid = [min(2*distance[y*4+j][x*4+i], 48) for j in range(5) for i in range(5)]
        if any(grid):
            layout['cells'][(x, y)] = grid


def apply_relief_file(path, selected=None):
    if selected is not None and LAYOUT not in selected:
        return
    path = Path(path)
    relief = vf.parse(path.read_bytes())
    apply_relief(relief, selected)
    path.write_bytes(vf.pack(relief))
    print('Mt. Pyre: bounded Route 122 island relief')
