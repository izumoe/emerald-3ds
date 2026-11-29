#!/usr/bin/env python3
"""Inspect cave levels and create an isolated, *non-playable* relief preview.

The game's 1..14 values are labels, not world-space elevations. Values 0 and
15 are special: the former permits an elevation transition; the latter keeps
the actor's incoming elevation. In particular, a bridge cell marked 15 may
have both an upper deck and a lower route. Only heights supplied explicitly by
the artist's profile give those labels physical spacing or ordering.

    python3 3ds_port/scripts/voxel_cave_elevation.py plan LAYOUT_VICTORY_ROAD_1F --output /tmp/cave-plan.json
    python3 3ds_port/scripts/voxel_cave_elevation.py preview LAYOUT_VICTORY_ROAD_1F \
        --box 7,31,25,39 --output /tmp/cave-preview.bin
    cd build/production
    VOXEL_RELIEF=/tmp/cave-preview.bin python3 3ds_port/scripts/voxel_engine_view.py \
        view LAYOUT_VICTORY_ROAD_1F 13,36 /tmp/cave-preview.png --yaw 35 --dist 11

The preview only shows the selected window; it replaces the selected layout's
existing relief in a copy. Heightfields cannot encode which level an actor is
on under a bridge. This preview must not be used as game data: it lacks the
separate bridge model, actor deck table and fully authored cave walls.
"""
from __future__ import annotations

import argparse
from collections import Counter, deque
import importlib.util
import json
import os
from pathlib import Path
import re
import struct
import sys

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_GAME = ROOT if (ROOT / 'data/layouts/layouts.json').exists() else ROOT / 'build/production'
DEFAULT_PROFILE = ROOT / '3ds_port/assets/voxel/caves/victory_road.json'
NEIGHBOURS = ((-1, 0), (1, 0), (0, -1), (0, 1))


def ordered(points):
    return sorted(points, key=lambda p: (p[1], p[0]))


def connected(points):
    """Cardinal components; return stable lists for reproducible exports."""
    remaining = set(points)
    groups = []
    while remaining:
        first = min(remaining, key=lambda p: (p[1], p[0]))
        remaining.remove(first)
        q, component = deque([first]), []
        while q:
            x, y = q.popleft()
            component.append((x, y))
            for dx, dy in NEIGHBOURS:
                p = (x + dx, y + dy)
                if p in remaining:
                    remaining.remove(p)
                    q.append(p)
        groups.append(ordered(component))
    return groups


def number(value):
    return int(value, 0) if isinstance(value, str) else int(value)


def read_profile(path):
    p = json.loads(Path(path).read_text(encoding='utf-8'))
    for key in ('stairs', 'bridge', 'south_cliff', 'curved_rim'):
        p[key] = {number(n) for n in p.get(key, [])}
    p['ground'], p['wall'] = number(p['ground']), number(p['wall'])
    p['level_heights'] = {int(k): int(v) for k, v in p['level_heights'].items()}
    if any(label < 1 or label > 14 for label in p['level_heights']):
        raise ValueError('physical heights may only be assigned to level labels 1..14')
    return p


class Cave:
    def __init__(self, entry, blocks, profile):
        self.entry, self.profile = entry, profile
        self.width, self.height = entry['width'], entry['height']
        if len(blocks) != self.width * self.height:
            raise ValueError('invalid layout block count')
        if entry['secondary_tileset'] != profile['tileset'] or entry['id'] not in profile['layouts']:
            raise ValueError('profile does not cover this layout and tileset')
        self.blocks = blocks

    def contains(self, p):
        return 0 <= p[0] < self.width and 0 <= p[1] < self.height

    def raw(self, p):
        return self.blocks[p[1] * self.width + p[0]]

    def tile(self, p):
        return self.raw(p) & 0x3ff

    def level(self, p):
        return (self.raw(p) >> 12) & 15

    def walkable(self, p):
        return ((self.raw(p) >> 10) & 3) == 0

    def neighbors(self, p):
        for dx, dy in NEIGHBOURS:
            q = (p[0] + dx, p[1] + dy)
            if self.contains(q):
                yield q

    def points(self):
        return ((x, y) for y in range(self.height) for x in range(self.width))

    def boundary(self, component):
        cells = set(component)
        return {q for p in cells for q in self.neighbors(p) if q not in cells and self.walkable(q)}

    def concrete_levels(self, points):
        return {self.level(p) for p in points if self.walkable(p) and 1 <= self.level(p) <= 14}


def layout_from_game(game, name, profile):
    game = Path(game)
    entries = json.loads((game / 'data/layouts/layouts.json').read_text(encoding='utf-8'))['layouts']
    entry = next((e for e in entries if e['id'] == name), None)
    if entry is None:
        raise ValueError(f'unknown layout: {name}')
    raw = (game / entry['blockdata_filepath']).read_bytes()
    if len(raw) != 2 * entry['width'] * entry['height']:
        raise ValueError(f'{name}: invalid blockdata length')
    return Cave(entry, struct.unpack(f'<{len(raw) // 2}H', raw), profile)


def stair_slope(cave, cells, boundary):
    """Resolve only straight flights with a known label at both ends.

    Stairs are special-elevation cells, so treating their 0 as a geometric
    height would put the whole flight at ground level. A side contact or more
    than two labels is ambiguous and must be reviewed instead of guessed.
    """
    levels = cave.concrete_levels(boundary) | cave.concrete_levels(cells)
    heights = cave.profile['level_heights']
    if len(levels) != 2 or not levels <= heights.keys():
        return None
    pairs = sorted((heights[label], label) for label in levels)
    if pairs[0][0] == pairs[1][0]:
        return None
    low_h, low = pairs[0]
    high_h, high = pairs[1]
    lo_x = min(x for x, _ in cells); hi_x = max(x for x, _ in cells)
    lo_y = min(y for _, y in cells); hi_y = max(y for _, y in cells)
    high_at = [p for p in boundary if cave.level(p) == high]
    low_at = [p for p in boundary if cave.level(p) == low]
    if not high_at or not low_at:
        return None
    # Every relevant contact must lie at an end of the flight.
    for axis, lo, hi in ((0, lo_x, hi_x), (1, lo_y, hi_y)):
        if all(p[axis] < lo for p in high_at) and all(p[axis] > hi for p in low_at):
            return {'axis': 'x' if axis == 0 else 'y', 'high_side': 'min',
                    'high_level': high, 'low_level': low, 'high_px': high_h, 'low_px': low_h}
        if all(p[axis] > hi for p in high_at) and all(p[axis] < lo for p in low_at):
            return {'axis': 'x' if axis == 0 else 'y', 'high_side': 'max',
                    'high_level': high, 'low_level': low, 'high_px': high_h, 'low_px': low_h}
    return None


def analyze(cave):
    points = list(cave.points())
    walkable = {p for p in points if cave.walkable(p)}
    p = cave.profile
    stairs = {q for q in walkable if cave.tile(q) in p['stairs']}
    bridge = {q for q in walkable if cave.tile(q) in p['bridge']}
    fixed = {q for q in walkable - stairs - bridge if 1 <= cave.level(q) <= 14}
    special = {q for q in walkable if cave.level(q) in (0, 15)}
    areas = []
    # Do not merge labels through 0/15; both can carry different incoming
    # states and 15 must not silently join an upper floor to the underpass.
    for label in sorted({cave.level(q) for q in fixed}):
        for component in connected(q for q in fixed if cave.level(q) == label):
            areas.append({'level': label, 'cells': component})
    flights = []
    for cells in connected(stairs):
        boundary = cave.boundary(cells)
        flights.append({'cells': cells, 'boundary_levels': sorted(cave.concrete_levels(boundary)),
                        'slope': stair_slope(cave, cells, boundary)})
    bridges = []
    for cells in connected(bridge):
        own = cave.concrete_levels(cells)
        deck = next(iter(own)) if len(own) == 1 else None
        shared = [q for q in cells if cave.level(q) == 15]
        neighbours = {q for s in shared for q in cave.neighbors(s) if q not in cells and cave.walkable(q)}
        under = cave.concrete_levels(neighbours)
        if deck is not None:
            under.discard(deck)
        # This is a proposal for the existing elevation-gated actor-deck
        # table, not an installed mesh or proof that the whole route works.
        height = p['level_heights'].get(deck)
        deck_cells = ([{'cell': q, 'top_px': height, 'bottom_px': height,
                        'gate': deck if cave.level(q) == 15 else 0} for q in cells]
                      if height is not None else [])
        bridges.append({'cells': cells, 'deck_level': deck, 'shared_cells': shared,
                        'underpass_levels': sorted(under), 'proposed_deck_cells': deck_cells,
                        'neighbor_levels': sorted(cave.concrete_levels(cave.boundary(cells)))})
    return {'layout': cave.entry['id'], 'size': [cave.width, cave.height],
            'physical_heights_px': p['level_heights'],
            'walkable_level_counts': dict(sorted(Counter(cave.level(q) for q in walkable).items())),
            'areas': areas, 'stairs': flights, 'bridges': bridges,
            'special_cells': [{'cell': q, 'kind': 'transition' if cave.level(q) == 0 else 'keep_incoming'}
                              for q in ordered(special)]}


def inside(p, box):
    return box[0] <= p[0] < box[2] and box[1] <= p[1] < box[3]


def parse_box(value):
    try:
        box = tuple(int(i) for i in value.split(','))
    except ValueError as exc:
        raise argparse.ArgumentTypeError('box must be x0,y0,x1,y1') from exc
    if len(box) != 4 or box[0] < 0 or box[1] < 0 or box[0] >= box[2] or box[1] >= box[3]:
        raise argparse.ArgumentTypeError('box must be x0,y0,x1,y1 with increasing coordinates')
    return box


def flight_grid(stair, point):
    """Interpolate a straight staircase continuously across all its cells."""
    slope = stair['slope']
    axis = 0 if slope['axis'] == 'x' else 1
    start = min(p[axis] for p in stair['cells'])
    end = max(p[axis] for p in stair['cells']) + 1
    result = []
    for j in range(5):
        for i in range(5):
            position = point[axis] + (i if axis == 0 else j) / 4
            t = max(0, min(1, (position - start) / (end - start)))
            if slope['high_side'] == 'max':
                t = 1 - t
            result.append(round(slope['high_px'] * (1 - t) + slope['low_px'] * t))
    return result


def proposed_grids(cave, plan, box):
    """Visual trial of tops and known stairs; never infer an unknown height."""
    heights = cave.profile['level_heights']
    deck_of = {tuple(cell): bridge['deck_level'] for bridge in plan['bridges']
               if bridge['deck_level'] in heights for cell in bridge['cells']}
    cells, kind = {}, {}
    for pos in cave.points():
        if not inside(pos, box) or not cave.walkable(pos):
            continue
        label = deck_of.get(pos, cave.level(pos))
        if label in heights and heights[label] != 0 and cave.tile(pos) not in cave.profile['stairs']:
            cells[pos] = [heights[label]] * 25
            kind[pos] = 'bridge' if pos in deck_of else 'landing'
    for stair in plan['stairs']:
        if not stair['slope']:
            continue
        # Every resolved straight flight gets its slope. Only a vertical,
        # one-cell-wide flight can also author the horizontal south-face
        # bands named in this tileset profile.
        coords = [tuple(q) for q in stair['cells']]
        face_band = stair['slope']['axis'] == 'y' and len({x for x, _ in coords}) == 1
        for pos in coords:
            if not inside(pos, box):
                continue
            cells[pos], kind[pos] = flight_grid(stair, pos), 'stair'
            if not face_band:
                continue
            for dx in (-1, 1):
                x = pos[0] + dx
                while cave.contains((x, pos[1])) and inside((x, pos[1]), box):
                    q = (x, pos[1])
                    if cave.walkable(q) or cave.tile(q) not in cave.profile['south_cliff']:
                        break
                    cells[q], kind[q] = flight_grid(stair, q), 'cliff'
                    x += dx
    apply_rock_rims(cave, plan, box, cells, kind)
    return cells, kind


def apply_rock_rims(cave, plan, box, cells, kind):
    """Join blocked curved rims to nearby raised landings on one lattice.

    The contour tiles are still textured with their original drawings. Unlike
    a per-tile mound, the shape is sampled at shared lattice coordinates so
    neighbouring contour tiles agree at their edges. Only the profiled rock
    vocabulary is eligible; floors, stairs and bridges are never changed.
    The fall towards the south uses the nearby flight's length. Unknown or
    unsupported arrangements remain untouched for manual review.
    """
    eligible = cave.profile.get('curved_rim', set()) | cave.profile['south_cliff']
    flights = []
    for stair in plan['stairs']:
        slope = stair['slope']
        if not slope or slope['axis'] != 'y' or slope['high_side'] != 'min' or slope['low_px'] != 0:
            continue
        positions = [tuple(pos) for pos in stair['cells']]
        if len({x for x, _ in positions}) != 1:
            continue
        flights.append((positions, slope, max(y for _, y in positions) - min(y for _, y in positions) + 1))
    seeds = []
    for pos, role in kind.items():
        if role != 'landing':
            continue
        height = cave.profile['level_heights'].get(cave.level(pos))
        candidates = [(min(abs(pos[0] - x) + abs(pos[1] - y) for x, y in positions), run)
                      for positions, slope, run in flights if slope['high_level'] == cave.level(pos)]
        if height and candidates:
            distance, run = min(candidates)
            # A distant staircase is not evidence for how this ledge falls.
            if distance <= 8:
                seeds.append((pos[0], pos[1], height, run))
    if not seeds:
        return

    def sample(x, y, local):
        values = []
        for sx, sy, height, run in local:
            dx = max(sx - x, 0.0, x - (sx + 1))
            dy = max(sy - y, 0.0, y - (sy + 1))
            fall = dy / run if y > sy + 1 else dy
            values.append(height * max(0.0, 1.0 - max(dx, fall)))
        return round(max(values, default=0.0))

    for pos in cave.points():
        if not inside(pos, box) or cave.walkable(pos) or cave.tile(pos) not in eligible:
            continue
        x, y = pos
        local = [seed for seed in seeds if abs(seed[0] - x) <= 2 and abs(seed[1] - y) <= seed[3] + 1]
        if not local:
            continue
        grid = [sample(x + i / 4, y + j / 4, local) for j in range(5) for i in range(5)]
        if max(grid):
            cells[pos], kind[pos] = grid, 'rock_rim'
        elif kind.get(pos) == 'cliff':
            cells.pop(pos, None)
            kind.pop(pos, None)


def rim_mismatches(cave, cells, kind):
    """Non-bridge shared edges that would crack in this relief preview."""
    directions = ((1, 0, (4, 9, 14, 19, 24), (0, 5, 10, 15, 20)),
                  (-1, 0, (0, 5, 10, 15, 20), (4, 9, 14, 19, 24)),
                  (0, 1, (20, 21, 22, 23, 24), (0, 1, 2, 3, 4)),
                  (0, -1, (0, 1, 2, 3, 4), (20, 21, 22, 23, 24)))
    problems = []
    for pos in ordered(cells):
        if kind[pos] != 'rock_rim':
            continue
        for dx, dy, edge, other in directions:
            q = (pos[0] + dx, pos[1] + dy)
            # A bridge is a separate surface, with intentionally different
            # edges; its eventual mesh and underpass need their own checks.
            if not cave.contains(q) or kind.get(q) == 'bridge':
                continue
            neighbor = cells.get(q, [0] * 25)
            if [cells[pos][i] for i in edge] != [neighbor[i] for i in other]:
                problems.append((pos, q))
    return problems


def write_preview(cave, plan, box, game, output):
    game, output = Path(game).resolve(), Path(output).resolve()
    heights = cave.profile['level_heights']
    if not heights or min(heights.values()) != 0 or max(heights.values()) > 126:
        raise ValueError('preview heights must be nonnegative, have a zero baseline, and fit the relief format')
    for structure in plan['stairs'] + plan['bridges']:
        selected = [inside(tuple(q), box) for q in structure['cells']]
        if any(selected) and not all(selected):
            raise ValueError('preview box cuts through a staircase or bridge; expand it to include the entire structure')
    source = game / '3ds_port/romfs/voxel/relief.bin'
    if (output == source or source.parent in output.parents
            or (output.exists() and os.path.samefile(output, source))):
        raise ValueError('preview output must be outside the game voxel assets directory')
    path = game / '3ds_port/scripts/voxel_relief_fixes.py'
    # Its packer imports the full game's generator and tileset metadata.
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location('voxel_relief_fixes', path)
    fixes = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixes)
    text = (game / 'include/constants/layouts.h').read_text(encoding='utf-8')
    match = re.search(r'^#define\s+' + re.escape(cave.entry['id']) + r'\s+(\d+)\s*$', text, re.M)
    if not match:
        raise ValueError('layout id not found in game headers')
    layout_id = int(match.group(1))
    relief = fixes.parse(source.read_bytes())
    if layout_id not in relief['layouts']:
        raise ValueError('layout missing from the current relief')
    layout = relief['layouts'][layout_id]
    if not layout['flags'] & fixes.DRAWN:
        raise ValueError('preview requires a drawn layout')
    layout['cells'].clear()
    relief['cuts'] = {k: v for k, v in relief['cuts'].items() if k[0] != layout_id}
    cells, kind = proposed_grids(cave, plan, box)
    problems = rim_mismatches(cave, cells, kind)
    if problems:
        first, neighbor = problems[0]
        raise ValueError(f'{len(problems)} rock-rim edges do not meet; first {first} -> {neighbor}. '
                         'This area needs manual shaping before a preview can be exported')
    for pos, grid in cells.items():
        layout['cells'][pos] = grid
        # No cut variant. Ground and wall close the preview faces; a thin
        # bridge edge exposes the lower floor but is not an actor-aware deck.
        flags = 8 if kind[pos] == 'bridge' else 0
        relief['cuts'][(layout_id, *pos)] = [fixes.NO_VARIANT, 0, cave.profile['ground'],
                                              cave.profile['wall'], 255, flags]
    output.write_bytes(fixes.pack(relief))
    return Counter(kind.values())


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('mode', choices=('plan', 'preview'))
    ap.add_argument('layout')
    ap.add_argument('--game-root', type=Path, default=DEFAULT_GAME)
    ap.add_argument('--profile', type=Path, default=DEFAULT_PROFILE)
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--box', type=parse_box, help='preview rectangle x0,y0,x1,y1 (exclusive end)')
    args = ap.parse_args()
    cave = layout_from_game(args.game_root, args.layout, read_profile(args.profile))
    plan = analyze(cave)
    if args.mode == 'plan':
        args.output.write_text(json.dumps(plan, indent=2) + '\n', encoding='utf-8')
        print(f"{args.layout}: {len(plan['areas'])} level areas, {len(plan['stairs'])} stair flights, "
              f"{len(plan['bridges'])} bridges; wrote {args.output}")
    else:
        if args.box is None or args.box[2] > cave.width or args.box[3] > cave.height:
            ap.error('preview requires --box inside the layout')
        counts = write_preview(cave, plan, args.box, args.game_root, args.output)
        print(f'EXPERIMENTAL, NOT PLAYABLE: wrote {args.output}; {dict(counts)}')
        print('Bridge cells need a separate deck and actor elevation handling before use in game.')


if __name__ == '__main__':
    main()
