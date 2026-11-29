"""Exercise packed actor heights through the same lookup the game uses."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[2]
game = root / 'build/production'
port = game / '3ds_port'
pack = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else port / 'romfs/voxel/buildings.bin'
layouts = json.loads((game / 'data/layouts/layouts.json').read_text())['layouts']
names = {'HALL_LAYOUT': 'LAYOUT_LILYCOVE_CITY_CONTEST_HALL',
         'STEVEN_LAYOUT': 'LAYOUT_MOSSDEEP_CITY_STEVENS_HOUSE'}
defines = [f'-D{k}={next(i + 1 for i, e in enumerate(layouts) if e["id"] == name)}'
           for k, name in names.items()]
with tempfile.TemporaryDirectory(prefix='environment-props-') as tmp:
    exe = Path(tmp) / 'deck-test'
    subprocess.run(['cc', '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror',
                    '-Iinclude', '-Isrc/voxel', '-iquote', '../include',
                    '-D_GNU_SOURCE', '-DPORT_LOG(...)=((void)0)', '-DVOXEL_HOST_FILES',
                    f'-DVOXEL_BUILDINGS_PATH="{pack}"', *defines,
                    str(Path(__file__).with_suffix('.c')), 'src/voxel/voxel_building.c',
                    'src/voxel/voxel_grade.c', 'src/3ds_video_decode.c', '-lm', '-o', str(exe)],
                   cwd=port, check=True)
    subprocess.run([str(exe)], cwd=port, check=True)

# The letter is changed by a map script. Both drawings must have a live
# placement conditioned on that actual cell, rather than baking the letter
# permanently into the new tabletop.
sys.path.insert(0, str(port / 'scripts'))
import voxel_engine_view as view  # noqa: E402

steven = next(i + 1 for i, e in enumerate(layouts)
              if e['id'] == names['STEVEN_LAYOUT'])
buildings = view.Buildings(pack)
states = set()
for index, condition in buildings.conditions.items():
    layout, _, x, y, *_ = buildings.placements[index]
    metatile, dx, dy = condition
    if layout == steven and (x + dx, y + dy) == (6, 4):
        states.add(metatile)
assert {0x2D1, 0x2F1} <= states, states
print("PASS: Steven's note and cleared table retain their two live states")
