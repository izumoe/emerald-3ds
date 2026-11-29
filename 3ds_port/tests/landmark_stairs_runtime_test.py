"""Run the renderer's real relief lookups against a candidate or built pack."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[2]
game = root / 'build/production'
port = game / '3ds_port'
relief = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else port / 'romfs/voxel/relief.bin'
layouts = json.loads((game / 'data/layouts/layouts.json').read_text())['layouts']
names = {'LILY_LAYOUT': 'LAYOUT_LILYCOVE_CITY', 'MOSS_LAYOUT': 'LAYOUT_MOSSDEEP_CITY',
         'SLATE_LAYOUT': 'LAYOUT_SLATEPORT_CITY'}
defines = [f'-D{k}={next(i+1 for i, e in enumerate(layouts) if e["id"] == name)}'
           for k, name in names.items()]
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / 'stairs-test'
    cmd = ['cc', '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror', '-Iinclude',
           '-Isrc/voxel', '-iquote', '../include', '-D_GNU_SOURCE',
           '-DPORT_LOG(...)=((void)0)', '-DVOXEL_HOST_FILES',
           f'-DVOXEL_RELIEF_PATH="{relief}"', *defines,
           str(Path(__file__).with_suffix('.c')), 'src/voxel/voxel_relief.c', '-lm', '-o', str(exe)]
    subprocess.run(cmd, cwd=port, check=True)
    subprocess.run([str(exe)], cwd=port, check=True)
