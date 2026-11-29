"""Check Granite's ladder meshes against the real warp tiles and scene output."""
import json
from pathlib import Path
import struct
import sys

root = Path(__file__).resolve().parents[2]
game = root / 'build/production'
port = game / '3ds_port'
sys.path.insert(0, str(port / 'scripts'))
import voxel_engine_view as view  # noqa: E402
import voxel_relief_lines as lines  # noqa: E402

layouts = json.loads((game / 'data/layouts/layouts.json').read_text())['layouts']
entries = {e['id']: e for e in layouts}
ids = {e['id']: i + 1 for i, e in enumerate(layouts)}
for floor, expected, layout_id in (('1F', 2, 132), ('B1F', 7, 133), ('B2F', 5, 134)):
    name = 'LAYOUT_GRANITE_CAVE_' + floor
    assert ids[name] == layout_id
    entry = entries[name]
    data = (game / entry['blockdata_filepath']).read_bytes()
    blocks = struct.unpack('<%dH' % (len(data) // 2), data)
    found = {(i % entry['width'], i // entry['width']): block & 0x3ff
             for i, block in enumerate(blocks) if block & 0x3ff in (0x23d, 0x23e, 0x23f)}
    warps = {(w['x'], w['y']) for w in json.loads(
        (game / ('data/maps/GraniteCave_' + floor) / 'map.json').read_text())['warp_events']}
    assert len(found) == expected and set(found) <= warps, (floor, found, warps)
    groups, _, _, chunks = view.scene(name)
    assert not any(chunk['dropped'] for chunk in chunks), floor
    for (x, y), tile in found.items():
        raised = floor == 'B1F' and (x, y) in {(8, 5), (12, 3), (29, 2)}
        support = 2.0 if raised else 0.0
        shift = 1.0 if raised else 0.0
        triangles = [tri for tri in groups['atlas']
                     if lines.atlas_id(tri) == tile and
                     all(x - .0001 <= p[0] <= x + 1.0001 and
                         y + shift - .0001 <= p[2] <= y + shift + 1.0001 for p in tri)]
        vertices = [p for tri in triangles for p in tri]
        assert len(vertices) >= 100, (floor, x, y, len(vertices))
        heights = [p[1] for p in vertices]
        if tile == 0x23f:
            assert min(heights) < support - .64 and support + .075 < max(heights) < support + .085, (floor, x, y)
            # The rungs sample one bright pixel from the original art. They
            # must descend along the north wall, not lie across the opening.
            u = ((tile % lines.GRID) + 5.5 / 16) / lines.GRID
            v = ((tile // lines.GRID) + 4.5 / 16) / lines.GRID
            rungs = [p for tri in triangles for p in tri
                     if abs(p[3] - u) < 1e-6 and abs(p[4] - v) < 1e-6]
            assert len(rungs) >= 90, (floor, x, y, len(rungs))
            assert min(p[1] for p in rungs) < support - .47 and max(p[1] for p in rungs) < support
            assert all(y + shift + .12 <= p[2] <= y + shift + .30 for p in rungs), (floor, x, y)
            # Both rails extend over the far edge, visibly supporting them.
            tops = [p for p in vertices if p[1] > support + .035 and p[2] < y + shift + .13]
            assert any(p[0] < x + .32 for p in tops)
            assert any(p[0] > x + .68 for p in tops)
        else:
            assert min(heights) < support + .001 and max(heights) > support + .87, (floor, x, y)
            assert len({round(h, 3) for h in heights}) >= 9, (floor, x, y)
    print('%s: %d ladder warps have their expected 3D meshes' % (floor, len(found)))
