"""Check authored outdoor shafts against the actual route block data.

Uses POKEEMERALD_ROOT, or the local build/production source tree when present.
The bounds and beam budget are also covered by voxel_shaft_profiles_test.c.
"""
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile

REPO = Path(__file__).resolve().parents[2]
SOURCE = Path(os.environ.get('POKEEMERALD_ROOT', REPO / 'build/production'))
layout_path = SOURCE / 'data/layouts/layouts.json'
if not layout_path.exists():
    print('SKIP shaft placement: set POKEEMERALD_ROOT to the game source tree')
    raise SystemExit(0)

probe = r'''
#include <stdio.h>
#include "voxel_shaft_profiles.h"
int main(void) {
    const int maps[] = {19, 34};
    for (unsigned m = 0; m < 2; ++m) {
        const VoxelShaftProfile *p = VoxelShaft_Profile(0, maps[m]);
        for (size_t i = 0; i < p->count; ++i)
            printf("%d %.3f %.3f\n", maps[m], p->shafts[i].x, p->shafts[i].z);
    }
    return 0;
}
'''
with tempfile.TemporaryDirectory() as temp:
    src, binary = Path(temp) / 'probe.c', Path(temp) / 'probe'
    src.write_text(probe)
    subprocess.run(['gcc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                    '-I', str(REPO / '3ds_port/src/voxel'), str(src), '-o', str(binary)], check=True)
    lines = subprocess.check_output([str(binary)], text=True).splitlines()

layouts = json.loads(layout_path.read_text())['layouts']
trees = {0x016, 0x017, 0x0c6, 0x0c7, 0x1f4, 0x1f5, 0x307, 0x253, 0x22a, *range(0x1d4, 0x1fe)}
for number, name in ((19, 'ROUTE104'), (34, 'ROUTE119')):
    layout = next(item for item in layouts if item['id'] == 'LAYOUT_' + name)
    raw = (SOURCE / layout['blockdata_filepath']).read_bytes()
    blocks = struct.unpack(f'<{len(raw)//2}H', raw)
    width, height = layout['width'], layout['height']
    points = [tuple(map(float, line.split()[1:])) for line in lines if int(line.split()[0]) == number]
    assert points
    for x, z in points:
        ix, iz = int(x), int(z)
        cell = blocks[iz * width + ix]
        assert not (cell >> 10 & 3), (name, x, z, 'blocked cell')
        assert (cell >> 12) == 3, (name, x, z, 'unexpected ground elevation')
        nearby_tree = any(
            abs(tx - x) + abs(tz - z) < 7.0 and (blocks[tz * width + tx] & 0x3ff) in trees
            for tz in range(max(0, iz - 7), min(height, iz + 8))
            for tx in range(max(0, ix - 7), min(width, ix + 8))
        )
        assert nearby_tree, (name, x, z, 'no nearby tree')
print('PASS shaft placements: walkable route cells and nearby tree cover')
