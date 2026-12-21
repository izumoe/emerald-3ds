#!/usr/bin/env python3
"""Reproduce the first-pass relief for selected story caves.

Run against a prepared game tree. The generated map-specific grids live in
assets/voxel/relief_fixes.json, so normal relief builds need no extra step.
The generated part selects only blocked rock metatiles; water, walkable
ground, stairs, doors and machinery are outside the profiles. It joins the
grid across touching rock cells and eases it to zero at every other cell.
A small group of floor cells the rock shuts in on every side is the artist's
break in the wall, not a place the player stands, so it is raised with the
rock instead of leaving a pit in its crest.
Map-specific hand corrections can then raise particular walkable areas after
their connections and interactions have been checked in game.

    python3 3ds_port/scripts/author_story_cave_relief.py --check
    python3 3ds_port/scripts/author_story_cave_relief.py --output /tmp/caves.json
"""

import argparse
from collections import deque
import hashlib
import json
from pathlib import Path
import struct

HERE = Path(__file__).resolve().parents[2]
GAME = HERE if (HERE / 'data/layouts/layouts.json').exists() else HERE / 'build/production'
FIXES = HERE / '3ds_port/assets/voxel/relief_fixes.json'
GRANITE_MANUAL = HERE / '3ds_port/assets/voxel/caves/granite_manual.json'
GRANITE_B1_TERRACES = HERE / '3ds_port/assets/voxel/caves/granite_b1_terraces.json'

CAVE = {0x209, 0x20d, 0x210, 0x211, 0x212, 0x218, 0x219, 0x21a, 0x21b, 0x21c,
        0x220, 0x223, 0x2e9, 0x2eb, 0x2ec, 0x2f0, 0x2f1, 0x2f2, 0x2f3, 0x2f4,
        0x2f8, 0x2f9, 0x2fa, 0x303, 0x314, 0x315}
WATER_CAVE = {0x278, 0x27a, 0x27e, 0x280, 0x281, 0x282, 0x286, 0x287, 0x28a,
              0x28d, 0x28e, 0x28f, 0x292}
MAGMA = {0x20d, 0x20f, 0x215, 0x21b, 0x21d, 0x268, 0x269, 0x26a, 0x270, 0x271,
         0x272, 0x274, 0x278, 0x27a, 0x27b, 0x27c, 0x27f, 0x289, 0x30c, 0x30e, 0x30f}
AQUA = {0x06c, 0x071, 0x073, 0x074, 0x075, 0x07b, 0x07c, 0x07d, 0x089, 0x0be,
        0x0bf, 0x26d, 0x26f, 0x2c8, 0x2ca}
METEOR = {0x201, 0x208, 0x20a, 0x212, 0x213, 0x214, 0x219, 0x21a, 0x228, 0x22a,
          0x230, 0x231, 0x232, 0x233, 0x234, 0x236, 0x23c, 0x23d, 0x23e, 0x23f,
          0x26b, 0x271, 0x27a, 0x27d, 0x27f, 0x285, 0x286, 0x287, 0x28d, 0x28e,
          0x295, 0x296, 0x29d, 0x29e}
PYRE_EXTERIOR = {0x06c, 0x070, 0x071, 0x072, 0x073, 0x074, 0x075, 0x078, 0x079,
                 0x07a, 0x07b, 0x07c, 0x07d, 0x089, 0x090, 0x091, 0x092, 0x0a1,
                 0x0a9, 0x0be, 0x0bf}
# Cave of Origin shares the Cave tileset with Victory Road but uses a
# different set of wall drawings. Keep this map-specific: including these in
# CAVE would silently change all of the other caves using that tileset. The
# crystal-bearing rock and the small boulders rise with their surrounding
# rock; their pixels are still part of the terrain, not separate models.
ORIGIN_WALL = {0x30f, 0x317, 0x318, 0x31a, 0x31c, 0x31d, 0x320, 0x322,
               0x328, 0x329, 0x32a, 0x31f, 0x326, 0x330, 0x348, 0x34d, 0x34e}
ORIGIN_LAYOUTS = {'LAYOUT_CAVE_OF_ORIGIN_ENTRANCE', 'LAYOUT_CAVE_OF_ORIGIN_1F',
                  'LAYOUT_CAVE_OF_ORIGIN_B1F'}
# The two inner floors use rock beyond the edges. One drawn course joins it
# to the raised wall and avoids isolated black streaks in the story camera.
# The entrance needs its original border: a drawn course opens corner gaps.
ORIGIN_DRAWN_BORDER = {'LAYOUT_CAVE_OF_ORIGIN_1F', 'LAYOUT_CAVE_OF_ORIGIN_B1F'}
# Granite Cave uses the same tile set but has additional curved wall and
# corner drawings. Keep the profile local to its three approach floors: the
# Steven room already has its own manually modelled shelves and doorway.
GRANITE_WALL = CAVE | {0x208, 0x20a, 0x21f, 0x221, 0x222, 0x224, 0x227}
GRANITE_LAYOUTS = {'LAYOUT_GRANITE_CAVE_1F', 'LAYOUT_GRANITE_CAVE_B1F',
                   'LAYOUT_GRANITE_CAVE_B2F'}

LAYOUTS = (
    ['LAYOUT_SEAFLOOR_CAVERN_ENTRANCE']
    + [f'LAYOUT_SEAFLOOR_CAVERN_ROOM{n}' for n in range(1, 10)]
    + ['LAYOUT_VICTORY_ROAD_1F', 'LAYOUT_VICTORY_ROAD_B1F', 'LAYOUT_VICTORY_ROAD_B2F']
    + ['LAYOUT_MAGMA_HIDEOUT_1F', 'LAYOUT_MAGMA_HIDEOUT_2F_1R',
       'LAYOUT_MAGMA_HIDEOUT_2F_2R', 'LAYOUT_MAGMA_HIDEOUT_3F_1R',
       'LAYOUT_MAGMA_HIDEOUT_3F_2R', 'LAYOUT_MAGMA_HIDEOUT_4F',
       'LAYOUT_MAGMA_HIDEOUT_3F_3R', 'LAYOUT_MAGMA_HIDEOUT_2F_3R']
    + ['LAYOUT_AQUA_HIDEOUT_1F', 'LAYOUT_METEOR_FALLS_1F_2R',
       'LAYOUT_METEOR_FALLS_B1F_1R', 'LAYOUT_METEOR_FALLS_B1F_2R',
       'LAYOUT_METEOR_FALLS_STEVENS_CAVE', 'LAYOUT_MT_PYRE_EXTERIOR']
    + sorted(ORIGIN_LAYOUTS)
    + sorted(GRANITE_LAYOUTS)
)
PROFILES = {'gTileset_Cave': CAVE, 'gTileset_Pacifidlog': WATER_CAVE,
            'gTileset_Lavaridge': MAGMA, 'gTileset_Facility': AQUA,
            'gTileset_MeteorFalls': METEOR}


def profile_for(entry):
    if entry['id'] in GRANITE_LAYOUTS:
        return GRANITE_WALL
    if entry['id'] in ORIGIN_LAYOUTS:
        return ORIGIN_WALL
    if entry['id'] == 'LAYOUT_MT_PYRE_EXTERIOR':
        return PYRE_EXTERIOR
    return PROFILES[entry['secondary_tileset']]


POCKET_CELLS = 4         # a floor the rock closes in on, this small, is
                        # the artist's own break in the rock, not a room


def enclosed_pockets(rock, width, height, blocks, tiles):
    """Groups of floor cells the rock shuts in on every side, drawn with the
    floor's own tiles. The player can stand on none of them; left as floor
    they drop a pit in the middle of the rock's crest."""
    seen = set()
    found = []
    for y in range(height):
        for x in range(width):
            if (x, y) in rock or (x, y) in seen:
                continue
            group = [(x, y)]
            seen.add((x, y))
            edge = False
            head = 0
            while head < len(group):
                gx, gy = group[head]
                head += 1
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    qx, qy = gx + dx, gy + dy
                    if not (0 <= qx < width and 0 <= qy < height):
                        edge = True
                    elif (qx, qy) in rock:
                        continue
                    elif (qx, qy) not in seen:
                        seen.add((qx, qy))
                        group.append((qx, qy))
            if edge or len(group) > POCKET_CELLS:
                continue
            if any((blocks[gy * width + gx] & 0x3ff) in tiles for gx, gy in group):
                continue
            inside = set(group)
            ring = {(gx + dx, gy + dy) for gx, gy in group
                    for dx in (-1, 0, 1) for dy in (-1, 0, 1)} - inside
            if ring <= rock:
                found.append(group)
    return found


def joins_belt(cells, width, height, level=16):
    """A raised border is safe only when every outer lattice edge meets it."""
    for y in range(height):
        for x in range(width):
            indices = (([0, 5, 10, 15, 20] if x == 0 else [])
                       + ([4, 9, 14, 19, 24] if x == width - 1 else [])
                       + ([0, 1, 2, 3, 4] if y == 0 else [])
                       + ([20, 21, 22, 23, 24] if y == height - 1 else []))
            if not indices:
                continue
            grid = cells.get(f'{x},{y}', {}).get('grid', [0] * 25)
            if any(grid[i] != level for i in indices):
                return False
    return True


def apply_granite_manual(entry, raw, blocks, cells):
    """Apply reviewed, map-specific edits only to the map and base they fit."""
    if entry['id'] not in {'LAYOUT_GRANITE_CAVE_1F', 'LAYOUT_GRANITE_CAVE_B2F'}:
        return cells
    patch = json.loads(GRANITE_MANUAL.read_text(encoding='utf-8'))
    if patch['version'] != 1:
        raise ValueError('unsupported Granite Cave manual patch version')
    spec = patch['layouts'][entry['id']]
    if hashlib.sha256(raw).hexdigest() != spec['blockdata_sha256']:
        raise ValueError(f"{entry['id']}: map changed; review the hand-authored terrain")
    result = dict(cells)
    for edit in spec['cells']:
        x, y = edit['at']
        key = f'{x},{y}'
        if not (0 <= x < entry['width'] and 0 <= y < entry['height']):
            raise ValueError(f"{entry['id']} {key}: outside map")
        if blocks[y * entry['width'] + x] != edit['block'] or result.get(key) != edit['before']:
            raise ValueError(f"{entry['id']} {key}: base changed; review the hand-authored terrain")
        result[key] = edit['after']
    return dict(sorted(result.items(), key=lambda item: tuple(map(int, item[0].split(',')))[::-1]))


def make_layout(entry, game=GAME):
    """Return generated grids with any reviewed map-specific corrections."""
    width, height = entry['width'], entry['height']
    raw = (game / entry['blockdata_filepath']).read_bytes()
    if len(raw) != width * height * 2:
        raise ValueError(f"{entry['id']}: invalid blockdata length")
    blocks = struct.unpack(f'<{width * height}H', raw)
    tiles = profile_for(entry)
    rock = {(x, y) for y in range(height) for x in range(width)
            if (blocks[y * width + x] & 0x3ff) in tiles
            and ((blocks[y * width + x] >> 10) & 3) == 1}
    tall_b1 = entry['id'] == 'LAYOUT_GRANITE_CAVE_B1F'
    if tall_b1:
        terrace = json.loads(GRANITE_B1_TERRACES.read_text(encoding='utf-8'))
        if (terrace['version'] != 1 or terrace['layout'] != entry['id']
                or hashlib.sha256(raw).hexdigest() != terrace['blockdata_sha256']):
            raise ValueError(f"{entry['id']}: map changed; review the B1F terraces")
        slide = terrace['slide']
        for sy in range(slide['y'], slide['y'] + slide['length']):
            if blocks[sy * width + slide['x']] != slide['block']:
                raise ValueError(f"{entry['id']}: muddy slide changed")
        for fill in terrace['rock_fill']:
            x, y = fill['at']
            if blocks[y * width + x] != fill['block']:
                raise ValueError(f"{entry['id']}: rock fill changed")
            # A single inaccessible floor tile in the cliff was interpreted
            # as a pit, pinching its neighboring rock into a distorted bowl.
            rock.add((x, y))
    for pocket in enclosed_pockets(rock, width, height, blocks, tiles):
        # A floor tile drawn inside the rock is the rock's own top: the
        # artist's break in the wall, never a place the player stands.
        rock.update(pocket)
    gw, gh = width * 4 + 1, height * 4 + 1
    distances = [[10_000] * gw for _ in range(gh)]
    queue = deque()
    for y in range(gh):
        for x in range(gw):
            neighbours = {(cx, cy) for cx in ((x - 1) // 4, x // 4)
                          for cy in ((y - 1) // 4, y // 4)
                          if 0 <= cx < width and 0 <= cy < height}
            if not neighbours or not neighbours.issubset(rock):
                distances[y][x] = 0
                queue.append((x, y))
    # B1F has broad rock shelves; its reviewed two-level slide is added below.
    max_distance = 6 if tall_b1 else 4
    while queue:
        x, y = queue.popleft()
        d = distances[y][x] + 1
        if d > max_distance:
            continue
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if 0 <= nx < gw and 0 <= ny < gh and d < distances[ny][nx]:
                distances[ny][nx] = d
                queue.append((nx, ny))
    cells = {}
    points = ((x, y) for y in range(height) for x in range(width)) if tall_b1 else sorted(
        rock, key=lambda p: (p[1], p[0]))
    for x, y in points:
        grid = []
        for j in range(5):
            for i in range(5):
                gx, gy = x * 4 + i, y * 4 + j
                height_limit = (min(24, 16 + 4 * min(gx, gy, gw - 1 - gx, gh - 1 - gy))
                                if tall_b1 else 16)
                value = min(4 * distances[gy][gx], height_limit) if (x, y) in rock else 0
                if tall_b1:
                    # The original two-tile muddy slide joins the whole
                    # northern floor to the lower cave. Raise that floor and
                    # all of its supported objects, with a third rock level.
                    end = (slide['y'] + slide['length']) * 4
                    base = max(0, min(terrace['upper_height'], (end - gy) * 4))
                    cap = terrace['rock_height'] + max(0, min(8, gy - slide['y'] * 4))
                    value = base + min(value, cap)
                grid.append(value)
        if max(grid):
            cells[f'{x},{y}'] = {'grid': grid}
    cells = apply_granite_manual(entry, raw, blocks, cells)
    result = {'drawn': True, 'cells': cells}
    if tall_b1:
        # Follow the same half-depth rock slope used at Rusturf's stairs.
        result['depth_scale'] = 0.5
    if (tall_b1 or entry['id'] in ORIGIN_DRAWN_BORDER
            or (entry['id'] in GRANITE_LAYOUTS and joins_belt(cells, width, height))):
        result['belt'] = 16
    return result


def make_all(game=GAME):
    entries = {e['id']: e for e in json.loads(
        (game / 'data/layouts/layouts.json').read_text(encoding='utf-8'))['layouts']}
    return {name: make_layout(entries[name], game) for name in LAYOUTS}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check', action='store_true', help='compare with the saved hand-fix data')
    ap.add_argument('--output', type=Path, help='write a JSON patch for review')
    args = ap.parse_args()
    if not args.check and not args.output:
        ap.error('use --check or --output')
    layouts = make_all()
    if args.check:
        saved = json.loads(FIXES.read_text(encoding='utf-8'))['layouts']
        for name, spec in layouts.items():
            if saved.get(name) != spec:
                raise SystemExit(f'{name}: saved relief differs from the authoring pass')
        print(f'PASS: {len(layouts)} layouts match the saved cave relief')
    if args.output:
        args.output.write_text(json.dumps({'version': 1, 'pieces': {}, 'layouts': layouts,
                                           'furniture': {}}, indent=1) + '\n', encoding='utf-8')
        print(f'wrote {args.output}')


if __name__ == '__main__':
    main()
