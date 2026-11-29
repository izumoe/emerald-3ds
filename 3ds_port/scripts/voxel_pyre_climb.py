"""Physical levels for the walkable Mt. Pyre exterior climb.

The saved lattice assigns explicitly reviewed heights to the connected
walkable areas and interpolates the intervening blocked rock.  The existing
blocked-rock detail is added on top; no map collision or event is edited.
Independent zero depths keep actors, stairs and the original map cells
aligned in 3D instead of projecting the raised route southward.
"""

from copy import deepcopy
import hashlib
import json
from pathlib import Path

import voxel_landmark_stairs as stairs
import voxel_relief_fixes as vf

LAYOUT = 'LAYOUT_MT_PYRE_EXTERIOR'
DATA = Path(__file__).resolve().parents[1] / 'assets/voxel/pyre_exterior_levels.json'


def baseline_hash(relief, lid):
    cells = relief['layouts'][lid]['cells']
    canonical = {
        'cells': [[x, y, g] for (x, y), g in sorted(cells.items(), key=lambda a: (a[0][1], a[0][0]))],
        'cuts': [[x, y, g] for (i, x, y), g in sorted(relief['cuts'].items()) if i == lid],
    }
    return hashlib.sha256(json.dumps(canonical, separators=(',', ':')).encode()).hexdigest()


def apply_relief(relief, selected=None):
    if selected is not None and LAYOUT not in selected:
        return
    data = json.loads(DATA.read_text(encoding='utf-8'))
    entry = vf.layout_entry(LAYOUT)
    lid = vf.layout_index(LAYOUT)
    if data.get('version') != 1 or data.get('layout') != LAYOUT or lid not in relief['layouts']:
        raise ValueError('Mt. Pyre exterior height data or base terrain is missing')
    if hashlib.sha256((Path(vf.ROOT) / entry['blockdata_filepath']).read_bytes()).hexdigest() != data['map_sha256']:
        raise ValueError('Mt. Pyre exterior map changed; review the climb')
    if baseline_hash(relief, lid) != data['baseline_sha256']:
        raise ValueError('Mt. Pyre exterior base relief changed; review the climb')
    if any(i == lid for i, _, _ in relief['depths']):
        raise ValueError('Mt. Pyre exterior already has independent depths')

    w, h = entry['width'], entry['height']
    if (data['lattice_width'], data['lattice_height']) != (4*w + 1, 4*h + 1):
        raise ValueError('Mt. Pyre exterior lattice dimensions changed')
    grid = []
    for runs in data['rows']:
        row = [value for value, count in runs for _ in range(count)]
        if len(row) != 4*w + 1 or any(not 0 <= value <= 64 for value in row):
            raise ValueError('invalid Mt. Pyre exterior lattice row')
        grid.append(row)
    if len(grid) != 4*h + 1:
        raise ValueError('invalid Mt. Pyre exterior lattice height')

    before = deepcopy(relief)
    cells = relief['layouts'][lid]['cells']
    old = dict(cells)
    for y in range(h):
        for x in range(w):
            original = old.get((x, y), [0] * 25)
            cells[(x, y)] = [original[j*5+i] + grid[y*4+j][x*4+i]
                             for j in range(5) for i in range(5)]
            relief['depths'][(lid, x, y)] = [0] * 25

    # Only the walkable stair metatiles acquire treads. Their original
    # collision and movement behavior remain the game's.
    blocks = vf.blocks(entry)
    count = 0
    for y in range(h):
        for x in range(w):
            block = blocks[y*w+x]
            if (block & 0x3ff) in (0x0af, 0x0cf) and not ((block >> 10) & 3):
                if (lid, x, y) in relief['cuts']:
                    raise ValueError(f'{LAYOUT} {x},{y}: stair already has a cut')
                relief['cuts'][(lid, x, y)] = [vf.NO_VARIANT, 0, vf.NONE16,
                                                vf.NONE16, 0, stairs.STAIRS_FLAG]
                count += 1
    if count != 39:
        raise ValueError(f'{LAYOUT}: expected 39 stair cells, got {count}')
    stairs._validate_seams(before, relief, lid, LAYOUT)


def apply_relief_file(path, selected=None):
    if selected is not None and LAYOUT not in selected:
        return
    path = Path(path)
    relief = vf.parse(path.read_bytes())
    apply_relief(relief, selected)
    path.write_bytes(vf.pack(relief))
    print('Mt. Pyre exterior: continuous walkable levels and stair flights')
