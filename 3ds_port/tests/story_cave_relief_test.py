"""Check story-cave relief against map collision, events and shared edges."""

import importlib.util
import json
from pathlib import Path
import struct

root = Path(__file__).resolve().parents[2]
path = root / '3ds_port/scripts/author_story_cave_relief.py'
spec = importlib.util.spec_from_file_location('author_story_cave_relief', path)
author = importlib.util.module_from_spec(spec)
spec.loader.exec_module(author)
saved = json.loads((root / '3ds_port/assets/voxel/relief_fixes.json').read_text())['layouts']
entries = {e['id']: e for e in json.loads(
    (author.GAME / 'data/layouts/layouts.json').read_text())['layouts']}
indices = {e['id']: i for i, e in enumerate(entries.values(), 1)}
inventory_spec = importlib.util.spec_from_file_location(
    'voxel_mesh_inventory', root / '3ds_port/scripts/voxel_mesh_inventory.py')
inventory = importlib.util.module_from_spec(inventory_spec)
inventory_spec.loader.exec_module(inventory)
coverage, _ = inventory.building_coverage(author.GAME / '3ds_port/romfs/voxel/buildings.bin')
manual = json.loads(author.GRANITE_MANUAL.read_text())['layouts']
manual_cells = {lid: {tuple(edit['at']) for edit in patch['cells']}
                for lid, patch in manual.items()}
landing_walkable = {(13, 11), (14, 11), (16, 11), (17, 11),
                    (13, 12), (14, 12), (15, 12), (16, 12), (17, 12), (15, 13)}
assert len(author.LAYOUTS) == 33
assert author.GRANITE_LAYOUTS == {'LAYOUT_GRANITE_CAVE_1F', 'LAYOUT_GRANITE_CAVE_B1F',
                                  'LAYOUT_GRANITE_CAVE_B2F'}
assert 'LAYOUT_GRANITE_CAVE_STEVENS_ROOM' not in author.LAYOUTS
assert {lid for lid in author.GRANITE_LAYOUTS if saved[lid].get('belt') == 16} == {
    'LAYOUT_GRANITE_CAVE_1F', 'LAYOUT_GRANITE_CAVE_B1F'}
assert {lid for lid in author.ORIGIN_LAYOUTS if saved[lid].get('belt') == 16} == {
    'LAYOUT_CAVE_OF_ORIGIN_1F', 'LAYOUT_CAVE_OF_ORIGIN_B1F'}
for lid in author.LAYOUTS:
    entry = entries[lid]
    actual = saved[lid]
    assert actual == author.make_layout(entry)
    width, height = entry['width'], entry['height']
    if lid in author.GRANITE_LAYOUTS and lid != 'LAYOUT_GRANITE_CAVE_B1F':
        assert (actual.get('belt') == 16) == author.joins_belt(actual['cells'], width, height)
    blocks = struct.unpack(f'<{width * height}H',
                           (author.GAME / entry['blockdata_filepath']).read_bytes())
    cells = {tuple(map(int, xy.split(','))): data
             for xy, data in actual['cells'].items()}
    if lid == 'LAYOUT_GRANITE_CAVE_B2F':
        assert landing_walkable <= set(cells)
    tiles = author.profile_for(entry)
    # A floor tile the rock shuts in on every side is drawn into the rock's
    # own top: it carries relief although it is drawn with the floor's tiles.
    pockets = {cell for group in author.enclosed_pockets(
        {(x, y) for y in range(height) for x in range(width)
         if (blocks[y * width + x] & 0x3ff) in tiles
         and ((blocks[y * width + x] >> 10) & 3) == 1},
        width, height, blocks, tiles) for cell in group}
    # Existing boulders on raised floors follow their supporting terrain.
    allowed_models = ({(8, 14)} if lid == 'LAYOUT_GRANITE_CAVE_1F' else
                      {(21, 4), (30, 6)} if lid == 'LAYOUT_GRANITE_CAVE_B1F' else set())
    allowed_models |= pockets & coverage[indices[lid]]['cells']
    assert (set(cells) & coverage[indices[lid]]['cells']) == allowed_models, (lid, 'model footprint')
    for (x, y), cell in cells.items():
        grid = cell['grid']
        manual_b2 = lid == 'LAYOUT_GRANITE_CAVE_B2F' and (x, y) in manual_cells[lid]
        max_height = 32 if manual_b2 else (48 if lid == 'LAYOUT_GRANITE_CAVE_B1F' else 16)
        assert len(grid) == 25 and all(0 <= value <= max_height for value in grid)
        walkable = ((lid == 'LAYOUT_GRANITE_CAVE_B2F' and (x, y) in landing_walkable)
                    or (lid == 'LAYOUT_GRANITE_CAVE_B1F' and y <= 10
                        and ((blocks[y * width + x] >> 10) & 3) == 0))
        if (x, y) not in pockets:
            assert ((blocks[y * width + x] >> 10) & 3) == (0 if walkable else 1), (lid, x, y)
        b1_support = (lid == 'LAYOUT_GRANITE_CAVE_B1F' and (x, y) in {
            (21, 4), (30, 6), (8, 9), (10, 9), (8, 10), (10, 10)})
        if not (walkable or manual_b2 or b1_support or (x, y) in pockets
                or (lid == 'LAYOUT_GRANITE_CAVE_1F' and (x, y) == (8, 14))):
            assert (blocks[y * width + x] & 0x3ff) in tiles
        for dx, dy, edge, other in ((1, 0, [4, 9, 14, 19, 24], [0, 5, 10, 15, 20]),
                                    (-1, 0, [0, 5, 10, 15, 20], [4, 9, 14, 19, 24]),
                                    (0, 1, [20, 21, 22, 23, 24], [0, 1, 2, 3, 4]),
                                    (0, -1, [0, 1, 2, 3, 4], [20, 21, 22, 23, 24])):
            if not (0 <= x + dx < width and 0 <= y + dy < height):
                continue
            neighbour = cells.get((x + dx, y + dy), {'grid': [0] * 25})
            for kind in ('grid', 'depth'):
                here = cell.get(kind, grid)
                there = neighbour.get(kind, neighbour['grid'])
                assert len(here) == 25
                assert [here[i] for i in edge] == [there[i] for i in other], (lid, x, y, kind)

everstone_seen = False
for path in (author.GAME / 'data/maps').glob('*/map.json'):
    data = json.loads(path.read_text())
    lid = data.get('layout')
    if lid not in author.LAYOUTS:
        continue
    cells = saved[lid]['cells']
    for kind in ('object_events', 'warp_events', 'coord_events', 'bg_events'):
        for event in data.get(kind, []):
            if f"{event['x']},{event['y']}" in cells:
                if (lid, kind, event['x'], event['y']) in {
                        ('LAYOUT_GRANITE_CAVE_B1F', 'warp_events', 8, 5),
                        ('LAYOUT_GRANITE_CAVE_B1F', 'warp_events', 12, 3),
                        ('LAYOUT_GRANITE_CAVE_B1F', 'warp_events', 29, 2)}:
                    assert cells[f"{event['x']},{event['y']}"]['grid'] == [32] * 25
                else:
                    assert (lid, kind, event.get('type'), event.get('item'), event.get('flag'),
                            event['x'], event['y']) == (
                        'LAYOUT_GRANITE_CAVE_B2F', 'bg_events', 'hidden_item', 'ITEM_EVERSTONE',
                        'FLAG_HIDDEN_ITEM_GRANITE_CAVE_B2F_EVERSTONE_2', 15, 11), (lid, kind, event)
                    everstone_seen = True
assert everstone_seen

# The single reachable platform and its approach have a continuous one-tile
# rise. The game's original Everstone event remains immediately to the north.
landing = saved['LAYOUT_GRANITE_CAVE_B2F']['cells']
assert landing['15,12']['grid'] == [16] * 25 and landing['15,12']['depth'] == [0] * 25
assert landing['15,13']['grid'] == [v for v in (16, 12, 8, 4, 0) for _ in range(5)]
assert landing['15,13']['depth'] == [0] * 25
assert landing['15,13']['cut']['flags'] == 253
assert manual_cells['LAYOUT_GRANITE_CAVE_1F'] == {(x, y) for y in (13, 14) for x in (7, 8, 9)}
assert len(manual_cells['LAYOUT_GRANITE_CAVE_B2F']) == 35

b1 = saved['LAYOUT_GRANITE_CAVE_B1F']
assert b1['depth_scale'] == .5 and b1['belt'] == 16
assert len(b1['cells']) == 657 and max(max(cell['grid']) for cell in b1['cells'].values()) == 48
assert b1['cells']['9,9']['grid'] == [v for v in (32, 28, 24, 20, 16) for _ in range(5)]
assert b1['cells']['9,10']['grid'] == [v for v in (16, 12, 8, 4, 0) for _ in range(5)]
assert b1['cells']['9,8']['grid'] == [32] * 25
assert '9,11' not in b1['cells']
# The filled visual pocket is an isolated, unreachable floor tile; its four
# neighbors are blocked and it has no event or changed collision.
e = entries['LAYOUT_GRANITE_CAVE_B1F']
raw = (author.GAME / e['blockdata_filepath']).read_bytes()
blocks = struct.unpack(f"<{e['width'] * e['height']}H", raw)
assert ((blocks[9 * e['width'] + 13] >> 10) & 3) == 0
assert all((blocks[y * e['width'] + x] >> 10) & 3
           for x, y in ((12, 9), (14, 9), (13, 8), (13, 10)))
# The map's outer edge and the runtime's varying border agree everywhere.
w, h = e['width'], e['height']
for y in range(h):
    for x in range(w):
        grid = b1['cells'].get(f'{x},{y}', {}).get('grid', [0] * 25)
        for j in range(5):
            for i in range(5):
                if (x == 0 and i == 0) or (x == w - 1 and i == 4) or (y == 0 and j == 0) or (y == h - 1 and j == 4):
                    expected = 16 + max(0, min(32, (44 - (4 * y + j)) * 4))
                    assert grid[j * 5 + i] == expected, (x, y, i, j)

# Do not silently apply the manual edit to a different map revision.
entry = entries['LAYOUT_GRANITE_CAVE_B2F']
raw = (author.GAME / entry['blockdata_filepath']).read_bytes()
blocks = struct.unpack(f"<{entry['width'] * entry['height']}H", raw)
try:
    author.apply_granite_manual(entry, raw[:-1] + bytes([raw[-1] ^ 1]), blocks, {})
except ValueError as exc:
    assert 'map changed' in str(exc)
else:
    raise AssertionError('modified map must require manual review')

victory = saved['LAYOUT_VICTORY_ROAD_1F']['cells']
assert '2,24' not in victory and '3,24' not in victory  # Wally's script positions
print('PASS: 33 layouts preserve reviewed walkability, event positions and shared height/depth edges')
