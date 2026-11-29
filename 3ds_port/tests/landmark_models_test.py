"""Check the authored entrances against map art, warps and safe terrain."""
from pathlib import Path
import json
import sys

root = Path(__file__).resolve().parents[2]
game = root / 'build/production'
sys.path.insert(0, str(game / '3ds_port/scripts'))
import gen_voxel_buildings as generator
import voxel_building as vb
import voxel_building_specs as specs
import voxel_cells as cells
import voxel_pyre_entrance as pyre
import voxel_relief_fixes as vf


def warp(map_name, dest, positions):
    data = json.loads((game / 'data/maps' / map_name / 'map.json').read_text())
    actual = {(w['x'], w['y']) for w in data['warp_events'] if w['dest_map'] == dest}
    assert set(positions) <= actual, (map_name, actual)


warp('SlateportCity', 'MAP_SLATEPORT_CITY_OCEANIC_MUSEUM_1F', [(30, 26), (31, 26)])
warp('LilycoveCity', 'MAP_LILYCOVE_CITY_LILYCOVE_MUSEUM_1F', [(11, 5), (12, 5)])
warp('MossdeepCity', 'MAP_MOSSDEEP_CITY_SPACE_CENTER_1F', [(64, 15)])
warp('Route122', 'MAP_MT_PYRE_1F', [(22, 29)])

layout = vb.LayoutArt('LAYOUT_SLATEPORT_CITY')
art = layout.building_art(28, 22, 6, 6, layout.ground_tiles([1]))
museum = vb.Model('contest_hall', art, specs.contest_hall(), (6, 6), 1)
assert vb.ortho_check(museum, exact=specs.CONTEST_EXACT) == (0, 0, 0)
assert not vb.density_check(museum)
for label in ('tread', 'riser'):
    assert len([1 for _, _, tag in museum.mesh.tris if tag == f'oceanic.steps.{label}~proj']) == 4
for tri, _, tag in museum.mesh.tris:
    if tag.startswith('oceanic.steps.'):
        for u, v in generator.sampled_texels([(p[3], p[4]) for p in tri], *art.size):
            assert art.getpixel((u, v))[3] >= 128, (tag, u, v)

layout = vb.LayoutArt(pyre.LAYOUT)
art = layout.building_art(*pyre.RECT, layout.ground_tiles([1]), cells=pyre.OWNED)
parts, texture = pyre.parts(art)
mountain = vb.Model('mt_pyre_route122_entrance', texture, parts, (3, 3), 1)
assert vb.ortho_check(mountain, exact=[(0, 0, 48, 32)]) == (0, 0, 0)
assert not vb.density_check(mountain)
tags = {tag for _, _, tag in mountain.mesh.tris}
assert 'mouth.reveal' in tags and 'pyre.mouth.backing~behind~clamp' in tags
assert all(y != 2 for _, y in pyre.OWNED), 'grass anchoring row must remain walkable'
front = [p[2] for tri, _, tag in mountain.mesh.tris if tag.startswith('mouth.front') for p in tri]
back = [p[2] for tri, _, tag in mountain.mesh.tris if tag.startswith('mouth.back~') for p in tri]
assert max(front) - min(back) >= 7.9, 'opening must have an actual recess'

relief_path = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else game / '3ds_port/romfs/voxel/relief.bin'
relief = vf.parse(relief_path.read_bytes())
lid = vf.layout_index(pyre.LAYOUT)
entry = next(e for e in json.loads((game / 'data/layouts/layouts.json').read_text())['layouts']
             if e['id'] == pyre.LAYOUT)
map_layout = cells.Layout(entry, cells.MapEvents())
rock = relief['layouts'][lid]['cells']
assert len(rock) == 495
assert all(map_layout.blocked(x, y) for x, y in rock)
assert all((x, y) not in rock for x, y in ((22, 29), (21, 30), (22, 30), (23, 30)))
for (x, y), grid in rock.items():
    for dx, dy, aa, bb in ((1, 0, (4, 9, 14, 19, 24), (0, 5, 10, 15, 20)),
                           (0, 1, (20, 21, 22, 23, 24), (0, 1, 2, 3, 4))):
        other = rock.get((x+dx, y+dy), [0]*25)
        assert [grid[i] for i in aa] == [other[i] for i in bb], (x, y, dx, dy)
print('PASS: source artwork, physical museum treads, Mt. Pyre recess, shore and all four warps')
