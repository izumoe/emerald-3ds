"""Validate cave stair and Rusturf slope edits against the runtime data."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[2]
game = root / 'build/production'
port = game / '3ds_port'
relief = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else port / 'romfs/voxel/relief.bin'
entries = json.loads((game / 'data/layouts/layouts.json').read_text())['layouts']
ids = {entry['id']: i + 1 for i, entry in enumerate(entries)}
assert ids['LAYOUT_RUSTURF_TUNNEL'] == 129 and ids['LAYOUT_GRANITE_CAVE_B1F'] == 133
assert ids['LAYOUT_GRANITE_CAVE_B2F'] == 134
entry = next(e for e in entries if e['id'] == 'LAYOUT_RUSTURF_TUNNEL')
raw = (game / entry['blockdata_filepath']).read_bytes()
patch = json.loads((root / '3ds_port/assets/voxel/caves/rusturf_stairs.json').read_text())
assert hashlib.sha256(raw).hexdigest() == patch['blockdata_sha256']
blocks = struct.unpack(f"<{entry['width'] * entry['height']}H", raw)
spec = json.loads((root / '3ds_port/assets/voxel/relief_fixes.json').read_text())['layouts']['LAYOUT_RUSTURF_TUNNEL']
assert spec['depth_scale'] == .5
saved = spec['cells']
changes = {tuple(item['at']): item for item in patch['cells']}
stairs = {(8, 3), (4, 6), (29, 10)}
assert len(changes) == 18
for (x, y), item in changes.items():
    assert blocks[y * entry['width'] + x] == item['block']
    assert saved[f'{x},{y}'] == item['after']
    assert item['before'].get('grid') == item['after'].get('grid')
    assert item['before'].get('level') == item['after'].get('level')
    assert 'depth' not in item['before'] and 'depth' not in item['after']
    if (x, y) in stairs:
        assert (item['block'] & 0x3ff) == 0x21f
        assert (item['block'] >> 10) & 3 == 0
        assert item['after']['cut']['flags'] == 253
    else:
        assert item['before'].get('cut') == item['after'].get('cut')

# Every existing Rusturf height lattice has half-depth displacement, so adjacent
# faces with the same heights stay joined, including the three stair flights.
sys.path.insert(0, str(port / 'scripts'))
import voxel_relief_fixes as vf  # noqa: E402
packed = vf.parse(relief.read_bytes())
height_cells = packed['layouts'][ids['LAYOUT_RUSTURF_TUNNEL']]['cells']
assert len(height_cells) == 771
height_bytes = b''.join(struct.pack('<BB25h', x, y, *grid)
                        for (x, y), grid in sorted(height_cells.items()))
assert hashlib.sha256(height_bytes).hexdigest() == patch['height_sha256']
for (x, y), grid in height_cells.items():
    actual = packed['depths'].get((ids['LAYOUT_RUSTURF_TUNNEL'], x, y), grid)
    assert actual == [round(h / 2) for h in grid], (x, y)
for x, y in stairs:
    stair = height_cells[x, y]
    neighbour = height_cells[x + 1, y]
    assert stair == neighbour
    # Four quarter-tile samples descend one tile while advancing half a tile.
    assert [stair[i * 5] - stair[(i + 1) * 5] for i in range(4)] == [4] * 4

# B1F's raised shelves use the same slope in both the packed interior grids
# and the runtime border; no walkable tiles are added to the relief.
b1_id = ids['LAYOUT_GRANITE_CAVE_B1F']
b1_cells = packed['layouts'][b1_id]['cells']
assert len(b1_cells) == 656
assert max(max(grid) for grid in b1_cells.values()) == 48
for (x, y), grid in b1_cells.items():
    depth = packed['depths'].get((b1_id, x, y), grid)
    assert depth == [round(h / 2) for h in grid], (x, y)

# Authored per-cell depths take precedence over a layout rule; scaling must
# never rewrite a different map's depth records.
fixture = vf.parse(relief.read_bytes())
other_depths = {key: value[:] for key, value in fixture['depths'].items() if key[0] != 129}
override = [3] * 25
vf.apply(fixture, {'layouts': {'LAYOUT_RUSTURF_TUNNEL':
                              {'depth_scale': .5, 'cells': {'4,6': {'depth': override}}}}})
assert fixture['depths'][129, 4, 6] == override
assert fixture['depths'][129, 5, 6] == [round(h / 2) for h in height_cells[5, 6]]
assert {key: value for key, value in fixture['depths'].items() if key[0] != 129} == other_depths
try:
    vf.apply(fixture, {'layouts': {'LAYOUT_RUSTURF_TUNNEL': {'depth_scale': 1.1}}})
    raise AssertionError('out-of-range depth scale was accepted')
except ValueError:
    pass

map_data = json.loads((game / 'data/maps/RusturfTunnel/map.json').read_text())
for kind in ('object_events', 'warp_events', 'coord_events', 'bg_events'):
    assert all((event['x'], event['y']) not in changes for event in map_data.get(kind, [])), kind

with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / 'cave-stairs-test'
    cmd = ['cc', '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror', '-Iinclude',
           '-Isrc/voxel', '-iquote', '../include', '-D_GNU_SOURCE',
           '-DPORT_LOG(...)=((void)0)', '-DVOXEL_HOST_FILES',
           f'-DVOXEL_RELIEF_PATH="{relief}"', f'-DRUSTURF_LAYOUT={ids["LAYOUT_RUSTURF_TUNNEL"]}',
           f'-DGRANITE_B1_LAYOUT={ids["LAYOUT_GRANITE_CAVE_B1F"]}',
           f'-DGRANITE_LAYOUT={ids["LAYOUT_GRANITE_CAVE_B2F"]}',
           str(Path(__file__).with_name('cave_stairs_runtime_test.c')),
           'src/voxel/voxel_relief.c', '-lm', '-o', str(exe)]
    subprocess.run(cmd, cwd=port, check=True)
    subprocess.run([str(exe)], cwd=port, check=True)
print('PASS: Rusturf map guards, unchanged heights and map-wide half-depth slopes')
