"""Test the exported summit stair using the game's actual relief loader."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[2]
game = root if (root / 'data/layouts/layouts.json').exists() else root / 'build/production'
sys.path.insert(0, str(game / '3ds_port/scripts'))
import voxel_relief_fixes as vf

port = root / '3ds_port'
relief = os.environ.get('VOXEL_RELIEF', str(game / '3ds_port/romfs/voxel/relief.bin'))
with tempfile.TemporaryDirectory(prefix='sky-summit-') as directory:
    exe = Path(directory) / 'sky-height'
    subprocess.run(['cc', '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror',
                    '-I' + str(port / 'include'), '-I' + str(port / 'src/voxel'),
                    '-DVOXEL_HOST_FILES', '-DPORT_LOG(...)=((void)0)',
                    '-DVOXEL_RELIEF_PATH=getenv("SKY_TEST_FILE")',
                    str(Path(__file__).with_suffix('.c')),
                    str(port / 'src/voxel/voxel_relief.c'), '-lm', '-o', str(exe)], check=True)
    subprocess.run([str(exe), str(vf.layout_index('LAYOUT_SKY_PILLAR_TOP')),
                    str(vf.layout_index('LAYOUT_SKY_PILLAR_TOP_CLEAN'))],
                   env={**os.environ, 'SKY_TEST_FILE': relief}, check=True)
