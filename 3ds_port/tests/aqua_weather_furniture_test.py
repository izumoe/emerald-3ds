"""Check the packed Institute chairs and Aqua B2F pool without a console."""
import json
import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[2]
game = root / 'build/production' if (root / 'build/production/data/layouts/layouts.json').is_file() else root
port = game / '3ds_port'
pack = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else port / 'romfs/voxel/buildings.bin'
layouts = json.loads((game / 'data/layouts/layouts.json').read_text())['layouts']
names = {'AQUA_B2F': 'LAYOUT_AQUA_HIDEOUT_B2F',
         'WEATHER_1F': 'LAYOUT_ROUTE119_WEATHER_INSTITUTE_1F',
         'WEATHER_2F': 'LAYOUT_ROUTE119_WEATHER_INSTITUTE_2F'}
ids = {k: next(i + 1 for i, e in enumerate(layouts) if e['id'] == name) for k, name in names.items()}
with tempfile.TemporaryDirectory(prefix='aqua-weather-') as tmp:
    exe = Path(tmp) / 'test'
    subprocess.run(shlex.split(os.environ.get('HOSTCC', 'cc')) +
                   ['-std=c99', '-O2', '-Wall', '-Wextra', '-Werror',
                    '-Iinclude', '-Isrc/voxel', '-iquote', '../include',
                    '-D_GNU_SOURCE', '-DPORT_LOG(...)=((void)0)', '-DVOXEL_HOST_FILES',
                    f'-DVOXEL_BUILDINGS_PATH="{pack}"',
                    *[f'-D{k}={v}' for k, v in ids.items()],
                    str(Path(__file__).with_suffix('.c')), 'src/voxel/voxel_building.c',
                    'src/voxel/voxel_grade.c', 'src/3ds_video_decode.c', '-lm', '-o', str(exe)],
                   cwd=port, check=True)
    subprocess.run([str(exe)], cwd=port, check=True)

sys.path.insert(0, str(port / 'scripts'))
from voxel_building import LayoutArt  # noqa: E402
from voxel_engine_view import Buildings  # noqa: E402

chairs = {'WEATHER_1F': [(10,5),(15,5),(13,5),(18,5)],
          'WEATHER_2F': [(7,4),(0,4),(12,4),(7,8),(12,8),(0,9),(10,4),(15,4),(15,8)]}
bank = ([(x,16) for x in range(1,14)] + [(x,17) for x in range(14,23)] +
        [(1,y) for y in range(17,23)] + [(22,y) for y in range(18,23)])
buildings = Buildings(pack)

def placements(which, x, y):
    return [p for p in buildings.placements if p[0] == ids[which] and p[2:4] == (x, y)]

for which, cells in chairs.items():
    art = LayoutArt(names[which])
    for x, y in cells:
        block = art.blocks[y * art.w + x]
        assert block & 0x3ff in (0x25e, 0x256, 0x257), (which, x, y, hex(block))
        assert (block >> 10) & 3 == 0, (which, x, y, 'chair must remain walkable')
        assert len(placements(which, x, y)) == 1, (which, x, y, 'duplicate chair placement')
        found = [p for p in placements(which, x, y) if p[4] == 0x252 and p[5] == 6]
        assert len(found) == 1, (which, x, y, found)
        _, triangles = buildings.model_tris(found[0][1])
        heights = {round(v[1] * 16, 2) for tri in triangles for v in tri}
        assert {0, 2, 4, 6, 10} <= heights, (which, x, y, heights)

art = LayoutArt(names['AQUA_B2F'])
for x, y in bank:
    assert art.metatile(x, y) in (0x180, 0x181, 0x189, 0x190, 0x192), (x, y, art.metatile(x, y))
    found = [p for p in placements('AQUA_B2F', x, y) if p[4] == 0xffff and p[5] == 0]
    assert len(found) == 1, (x, y, found)
for x, y, length in [(2,6,3),(3,6,3),(4,7,2),(21,14,2),(23,12,4),(31,18,2),(32,18,2)]:
    for yy in range(y, y + length):
        assert (art.blocks[yy * art.w + x] >> 10) & 3, (x, yy, 'cargo must remain blocked')
    found = [p for p in placements('AQUA_B2F', x, y) if p[4] == 0x228 and p[5] == 6 * length]
    assert len(found) == 1, (x, y, found)
for x in (20, 27):
    assert (art.blocks[8 * art.w + x] >> 10) & 3, (x, 'console top must remain blocked')
    assert (art.blocks[9 * art.w + x] >> 10) & 3 == 0, (x, 'console approach must remain walkable')
    found = [p for p in placements('AQUA_B2F', x, 8) if p[4] == 0x228 and p[5] == 12]
    assert len(found) == 1, (x, found)
    _, triangles = buildings.model_tris(found[0][1])
    # The model reaches only the back half of the lower, walkable tile.
    assert max(v[2] for tri in triangles for v in tri) <= 1.5, x
print('PASS: chair placement, original collision, pool metatiles and prop footprints')
