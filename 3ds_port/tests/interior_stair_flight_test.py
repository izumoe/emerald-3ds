"""Check the packed flights through the same lookup the game calls."""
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
names = {'MUSEUM_1F': 'LAYOUT_SLATEPORT_CITY_OCEANIC_MUSEUM_1F',
         'MUSEUM_2F': 'LAYOUT_SLATEPORT_CITY_OCEANIC_MUSEUM_2F',
         'SPACE_1F': 'LAYOUT_MOSSDEEP_CITY_SPACE_CENTER_1F',
         'SPACE_2F': 'LAYOUT_MOSSDEEP_CITY_SPACE_CENTER_2F',
         'AQUA_B1F': 'LAYOUT_AQUA_HIDEOUT_B1F'}
defines = [f'-D{k}={next(i + 1 for i, e in enumerate(layouts) if e["id"] == name)}'
           for k, name in names.items()]
with tempfile.TemporaryDirectory(prefix='interior-flights-') as tmp:
    exe = Path(tmp) / 'flight-test'
    subprocess.run(shlex.split(os.environ.get('HOSTCC', 'cc')) +
                   ['-std=c99', '-O2', '-Wall', '-Wextra', '-Werror',
                    '-Iinclude', '-Isrc/voxel', '-iquote', '../include',
                    '-D_GNU_SOURCE', '-DPORT_LOG(...)=((void)0)', '-DVOXEL_HOST_FILES',
                    f'-DVOXEL_BUILDINGS_PATH="{pack}"', *defines,
                    str(Path(__file__).with_suffix('.c')), 'src/voxel/voxel_building.c',
                    'src/voxel/voxel_grade.c', 'src/3ds_video_decode.c', '-lm', '-o', str(exe)],
                   cwd=port, check=True)
    subprocess.run([str(exe)], cwd=port, check=True)

# Host previews must also leave the recessed cell open rather than trying to
# interpret its empty-ground marker as an image from the game's tileset.
sys.path.insert(0, str(port / 'scripts'))
import voxel_building as vb  # noqa: E402
from PIL import Image  # noqa: E402


class TwoCells:
    w, h = 2, 1

    def metatile(self, x, y):
        return 7

    def cell_image(self, metatile):
        assert metatile == 7
        return Image.new('RGBA', (16, 16), 'white')


tris, _ = vb.ground_tris(TwoCells(), 0, 0, 2, 1, {(0, 0): None}, None)
assert len(tris) == 2 and all(vertex[0] >= 1 for tri, _ in tris for vertex in tri)
print('PASS: host previews leave a recessed cell open')

# The steps fit just inside the frame. If their white ends occupy the same
# plane as the outside of a post, they show through it as bright slivers.
from voxel_engine_view import Buildings  # noqa: E402

buildings = Buildings(pack)
space_layout = next(i + 1 for i, e in enumerate(layouts) if e['id'] == names['SPACE_1F'])
placement = next(p for p in buildings.placements
                 if p[0] == space_layout and p[2:5] == (12, 1, 0xfffe))
_, triangles = buildings.model_tris(placement[1])
treads = [tri for tri in triangles
          if len({round(vertex[1] * 16, 3) for vertex in tri}) == 1
          and round(tri[0][1] * 16, 3) in (0, 2, 4, 6)]
assert len(treads) == 8, len(treads)
assert min(v[0] for tri in treads for v in tri) >= 0.19 / 16
assert max(v[0] for tri in treads for v in tri) <= (48 - 0.19) / 16
print('PASS: Space Center treads stay inside their frame')
