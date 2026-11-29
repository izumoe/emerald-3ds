"""Check every original muddy slide, its ramp and the surrounding joins.

Run after building the production tree; optionally pass a candidate relief.bin.
"""
import copy
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[2]
game = root / 'build/production'
port = game / '3ds_port'
sys.path.insert(0, str(port / 'scripts'))
import voxel_cells as vc  # noqa: E402
import voxel_relief_fixes as vf  # noqa: E402

entries = json.loads((game / 'data/layouts/layouts.json').read_text())['layouts']
by_name = {e['id']: (i + 1, e) for i, e in enumerate(entries)}
fixes = json.loads((root / '3ds_port/assets/voxel/relief_fixes.json').read_text())['layouts']
relief_path = Path(sys.argv[1]) if len(sys.argv) > 1 else port / 'romfs/voxel/relief.bin'
packed = vf.parse(relief_path.read_bytes())
expected = {
    'LAYOUT_ROUTE111': [(29, 6), (17, 36)],
    'LAYOUT_ROUTE111_NO_MIRAGE_TOWER': [(29, 6), (17, 36)],
    'LAYOUT_ROUTE115': [(28, 8)],
    'LAYOUT_ROUTE119': [(6, 54)],
    'LAYOUT_SAFARI_ZONE_SOUTHWEST': [(8, 2)],
    'LAYOUT_GRANITE_CAVE_B1F': [(9, 9)],
}
events = vc.MapEvents()
discovered = {}
for entry in entries:
    try:
        layout = vc.Layout(entry, events)
    except (FileNotFoundError, KeyError):
        continue
    cells = {(x, y) for y in range(layout.h) for x in range(layout.w)
             if layout.behaviour(x, y) == vc.MB['MB_MUDDY_SLOPE']}
    if cells:
        discovered[entry['id']] = cells
for name, slopes in expected.items():
    assert discovered[name] == {(x, y + dy) for x, y in slopes for dy in (0, 1)}, name
assert set(discovered) == set(expected), set(discovered) ^ set(expected)

outdoor = {name: points for name, points in expected.items()
           if name != 'LAYOUT_GRANITE_CAVE_B1F'}
for name, slopes in outdoor.items():
    source = 'LAYOUT_ROUTE111' if name == 'LAYOUT_ROUTE111_NO_MIRAGE_TOWER' else name
    assert fixes[source]['mud_slopes'] == [list(p) for p in slopes]
    lid, entry = by_name[name]
    cells, depths = packed['layouts'][lid]['cells'], packed['depths']
    for sx, sy in slopes:
        # Height falls two tiles while the lower end moves forward, giving the
        # slide a physical run without moving its upper edge.
        top, bottom = cells[sx, sy], cells[sx, sy + 1]
        dt, db = depths[lid, sx, sy], depths[lid, sx, sy + 1]
        assert top[2] - bottom[22] == 32 and top[22] == bottom[2]
        assert dt[2] == top[2] and db[22] - bottom[22] == 12
        assert dt[2] - db[22] == 20 and dt[22] == db[2]
        # The upper ledge stays where it was for the entire width. The lower
        # landing joins back to the original terrain at the window's edges.
        for y in range(sy, sy + 3):
            for x in range(sx - 2, sx + 3):
                grid = cells.get((x, y), [0] * 25)
                depth = depths.get((lid, x, y), grid)
                for j in range(5):
                    for i in range(5):
                        point = j * 5 + i
                        shift = depth[point] - grid[point]
                        assert 0 <= shift <= 12
                        if ((y == sy and j == 0) or (y == sy + 2 and j == 4)
                                or (x == sx - 2 and i == 0)
                                or (x == sx + 2 and i == 4)):
                            assert shift == 0, (name, x, y, i, j)
                    if x < sx + 2:
                        right = cells.get((x + 1, y), [0] * 25)
                        right_depth = depths.get((lid, x + 1, y), right)
                        assert depth[j * 5 + 4] - grid[j * 5 + 4] == right_depth[j * 5] - right[j * 5]
                if y < sy + 2:
                    below = cells.get((x, y + 1), [0] * 25)
                    below_depth = depths.get((lid, x, y + 1), below)
                    for i in range(5):
                        assert depth[20 + i] - grid[20 + i] == below_depth[i] - below[i]
                if depth != grid:
                    # Route 119's nearby pond, and any other water, must not be
                    # pulled out of shape by the landing transition.
                    assert vc.Layout(entry, events).behaviour(x, y) not in vc.WATER
        # The landing eases back more slowly than world space advances, so it
        # cannot fold over itself.
        landing = cells[sx, sy + 2]
        landing_depth = depths[lid, sx, sy + 2]
        offsets = [landing_depth[j * 5 + 2] - landing[j * 5 + 2] for j in range(5)]
        assert offsets[0] == 12 and offsets[-1] == 0
        assert all(0 <= a - b < 4 for a, b in zip(offsets, offsets[1:]))

# Applying the guarded correction twice must not move any terrain further.
fixture = copy.deepcopy(packed)
before = vf.pack(fixture)
vf.apply(fixture, {'layouts': {name: {'mud_slopes': fixes[name]['mud_slopes']}
                               for name in ('LAYOUT_ROUTE111', 'LAYOUT_ROUTE115',
                                            'LAYOUT_ROUTE119', 'LAYOUT_SAFARI_ZONE_SOUTHWEST')}})
assert vf.pack(fixture) == before
# A partial build that omitted an unrelated route has no generated grid for
# that route; applying the shared fixes must not try to invent its ramp.
partial = copy.deepcopy(packed)
missing_id = by_name['LAYOUT_ROUTE119'][0]
del partial['layouts'][missing_id]
vf.apply(partial, {'layouts': {'LAYOUT_ROUTE119': {'mud_slopes': [[6, 54]]}}})
assert partial['layouts'][missing_id]['cells'] == {}
# A later terrain edit with different slide heights requires a review.
lid, entry = by_name['LAYOUT_ROUTE119']
fixture['layouts'][lid]['cells'][6, 54][2] += 1
try:
    vf.open_muddy_slopes(fixture, lid, entry, [(6, 54)])
except ValueError as exc:
    assert 'slide heights need review' in str(exc)
else:
    raise AssertionError('changed slide heights were accepted')
print('PASS: all six unique muddy slides and the Route 111 alternate; ramps and connected edges checked')
