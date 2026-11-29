"""Compile the actual B1F border profile and compare it with packed relief."""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[2]
port = root / 'build/production/3ds_port'
relief = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else port / 'romfs/voxel/relief.bin'
with tempfile.TemporaryDirectory() as temp:
    exe = Path(temp) / 'granite-b1-border-test'
    cmd = ['cc', '-std=c99', '-O2', '-ffunction-sections', '-fdata-sections',
           '-Wl,--gc-sections', '-Iinclude', '-Isrc/voxel', '-iquote', '../include',
           '-D_GNU_SOURCE', '-DPORT_LOG(...)=((void)0)', '-DVOXEL_HOST_FILES',
           f'-DVOXEL_RELIEF_PATH="{relief}"',
           str(Path(__file__).with_suffix('.c')), 'src/voxel/voxel_relief.c',
           '-lm', '-o', str(exe)]
    subprocess.run(cmd, cwd=port, check=True)
    subprocess.run([str(exe)], cwd=port, check=True)
