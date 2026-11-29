"""Check the real model and relief lookup at Lilycove's exit."""
from pathlib import Path
import json
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
game = root / 'build/production'
port = game / '3ds_port'
layouts = json.loads((game / 'data/layouts/layouts.json').read_text())['layouts']
lid = next(i+1 for i, e in enumerate(layouts) if e['id'] == 'LAYOUT_LILYCOVE_CITY')
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / 'door-depth-test'
    cmd = ['cc', '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror', '-Iinclude',
           '-Isrc/voxel', '-iquote', '../include', '-D_GNU_SOURCE',
           '-DPORT_LOG(...)=((void)0)', '-DVOXEL_HOST_FILES', f'-DLILY_LAYOUT={lid}',
           '-DVOXEL_BUILDINGS_PATH="romfs/voxel/buildings.bin"',
           '-DVOXEL_RELIEF_PATH="romfs/voxel/relief.bin"',
           str(Path(__file__).with_suffix('.c')), 'src/voxel/voxel_building.c',
           'src/voxel/voxel_relief.c', 'src/voxel/voxel_grade.c',
           'src/voxel/voxel_sprite_slots.c', 'src/3ds_video_decode.c', '-lm', '-o', str(exe)]
    subprocess.run(cmd, cwd=port, check=True)
    subprocess.run([str(exe)], cwd=port, check=True)
