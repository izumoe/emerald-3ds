"""Guard the institute's geometry, artwork and walkable approach."""
from pathlib import Path
import json
import sys

root = Path(__file__).resolve().parents[2]
game = root / 'build/production'
sys.path.insert(0, str(game / '3ds_port/scripts'))

import gen_voxel_buildings as generator
import voxel_building as vb
import voxel_cells as cells
import voxel_relief_fixes as relief
import voxel_weather_institute as weather

layout = vb.LayoutArt(weather.LAYOUT)
art = layout.building_art(*weather.RECT, layout.ground_tiles([1]),
                          cells=weather.OWNED, ground_px=layout.ground_pixels([1]))
parts, texture = weather.parts(art)
model = vb.Model('weather_institute_exterior', texture, parts, (11, 8), 1)
model.spec = {'rect': weather.RECT}

# A known map or palette change invalidates the handcrafted mask.
damaged = art.copy()
r, g, b, a = damaged.getpixel((64, 64))
damaged.putpixel((64, 64), (r ^ 8, g, b, a))
try:
    weather.parts(damaged)
    raise AssertionError('changed artwork was accepted')
except ValueError as exc:
    assert 'artwork changed' in str(exc)

assert weather.BARE_CLIFF <= weather.OWNED
pack = relief.parse((game / '3ds_port/romfs/voxel/relief.bin').read_bytes())
entry = pack['layouts'][layout.layout_index]
for i, j in weather.BARE_CLIFF:
    heights = entry['cells'][(weather.RECT[0] + i, weather.RECT[1] + j)]
    assert max(heights) - min(heights) == 16, (i, j)

# The only walkable tile with geometry is the doorway: three shallow treads
# stop at the player's southern anchor. The approach remains at ground level.
entries = json.loads((game / 'data/layouts/layouts.json').read_text())['layouts']
map_layout = cells.Layout(next(e for e in entries if e['id'] == weather.LAYOUT), cells.MapEvents())
heights = generator.cell_heights(model)
for j in range(8):
    for i in range(11):
        if not map_layout.blocked(i + 1, j + 26):
            expected = 6 if (i + 1, j + 26) == (6, 32) else 0
            assert heights[j * 11 + i] == expected, (i + 1, j + 26)
route = json.loads((game / 'data/maps/Route119/map.json').read_text())
assert any((w['x'], w['y'], w['dest_map']) ==
           (6, 32, 'MAP_ROUTE119_WEATHER_INSTITUTE_1F') for w in route['warp_events'])

treads = [tri for tri, _, tag in model.mesh.tris if tag == 'weather.steps.tread~proj']
assert len(treads) == 6
assert {p[1] for tri in treads for p in tri} == {2, 4, 6}
assert min(p[2] for tri in treads for p in tri) == 96
assert max(p[2] for tri in treads for p in tri) == 108
risers = [tri for tri, _, tag in model.mesh.tris if tag == 'weather.steps.riser~proj']
assert len(risers) == 6
for tri, _, tag in model.mesh.tris:
    if tag.startswith('weather.steps.'):
        for u, v in generator.sampled_texels([(p[3], p[4]) for p in tri], *texture.size):
            assert texture.getpixel((u, v))[3] >= 128, (tag, u, v)
# The character's anchor is 0.75 tile down the warp tile (z=108 here).
# Approaching from the south and reaching that anchor stays on the floor;
# entering the warp happens before any step surface lies under the sprite.
assert 6 * 16 + 0.75 * 16 == 108

# Back faces of the domes must never sample transparent texels. The visible
# fronts retain their original silhouettes; the back has its own grown art.
backs = 0
for tri, _, tag in model.mesh.tris:
    if tag.startswith(('weather.dome.back', 'weather.instrument.back')):
        backs += 1
        uv = [(p[3], p[4]) for p in tri]
        for u, v in generator.sampled_texels(uv, texture.width, texture.height):
            assert texture.getpixel((u, v))[3] >= 128, (tag, u, v)
assert backs > 0
assert not vb.density_check(model)
assert vb.ortho_check(model, exact=[(48, 32, 128, 96)],
                      reference=weather.shifted_reference(model)) == (0, 0, 0)
print('PASS: original art, three steps, warp approach, cliff cells and opaque dome backs')
