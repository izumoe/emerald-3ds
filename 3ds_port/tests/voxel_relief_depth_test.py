"""Round-trip depth lattices and load them with the runtime C reader."""
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[2]
game = root / 'build/production'
sys.path.insert(0, str(game / '3ds_port/scripts'))
import voxel_relief_fixes as vf

layout = {'w': 4, 'h': 4, 'flags': 0, 'base': 0, 'belt': 0,
          'level': False, 'cells': {(1, 1): [32] * 25, (2, 1): [16] * 25}}
relief = {'layouts': {1: layout}, 'variants': [], 'cuts': {}, 'edges': [],
          'depths': {(1, 1, 1): [0] * 25}}
with tempfile.TemporaryDirectory() as temp:
    temp = Path(temp)
    blob = vf.pack(relief)
    assert vf.parse(blob)['depths'] == relief['depths']
    good = temp / 'physical.bin'
    good.write_bytes(blob)
    legacy = temp / 'legacy.bin'
    legacy.write_bytes(vf.pack({**relief, 'depths': {}}))
    bad = temp / 'bad.bin'
    broken = bytearray(blob)
    start = broken.rfind(b'DPTS')
    assert start >= 0
    # A record must refer to a real height cell.
    broken[start + 8 + 2] = 3
    bad.write_bytes(broken)
    truncated = temp / 'truncated.bin'
    broken = bytearray(blob)
    struct.pack_into('<H', broken, start + 4, 2)
    truncated.write_bytes(broken)
    exe = temp / 'relief-depth'
    cmd = ['cc', '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror',
           '-I' + str(root / '3ds_port/include'), '-I' + str(root / '3ds_port/src/voxel'),
           '-DVOXEL_HOST_FILES', '-DPORT_LOG(...)=((void)0)',
           '-DVOXEL_RELIEF_PATH=getenv("DEPTH_TEST_FILE")',
           str(Path(__file__).with_suffix('.c')), str(root / '3ds_port/src/voxel/voxel_relief.c'),
           '-lm', '-o', str(exe)]
    subprocess.run(cmd, check=True)
    for file, mode in ((good, 'physical'), (legacy, 'legacy'),
                       (bad, 'invalid'), (truncated, 'invalid')):
        subprocess.run([str(exe), mode], env={**os.environ, 'DEPTH_TEST_FILE': str(file)}, check=True)
