"""Check Rusturf's static rock meshes against collision and event positions.

Run after building buildings.bin; a candidate packed file can be passed as
an argument when checking an isolated preview.
"""
import importlib.util
import json
from pathlib import Path
import struct
import sys

root = Path(__file__).resolve().parents[2]
game = root / 'build/production'

def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result

source_specs = root / '3ds_port/scripts/voxel_building_specs.py'
prepared_specs = game / '3ds_port/scripts/voxel_building_specs.py'
assert source_specs.read_bytes() == prepared_specs.read_bytes(), 'prepared specs are stale'
models = module('voxel_building_specs', prepared_specs)
inventory = module('voxel_mesh_inventory', root / '3ds_port/scripts/voxel_mesh_inventory.py')
entries = json.loads((game / 'data/layouts/layouts.json').read_text())['layouts']
index, entry = next((i + 1, e) for i, e in enumerate(entries)
                    if e['id'] == 'LAYOUT_RUSTURF_TUNNEL')
width, height = entry['width'], entry['height']
raw = (game / entry['blockdata_filepath']).read_bytes()
assert len(raw) == width * height * 2
blocks = struct.unpack(f'<{width * height}H', raw)
expected = set()
for kind, mapping in (('yellow', models._rusturf_yellow_rocks),
                      ('gray', models._rusturf_gray_rocks)):
    spec = next(s for s in models.SPECS if s['name'] == 'rusturf_rocks_' + kind)
    assert spec['interior']['layout'] == 'LAYOUT_RUSTURF_TUNNEL'
    for tile, placements in mapping.items():
        piece = next(p for p in spec['interior']['pieces'] if p['name'] == f'rock_{tile:03x}')
        x0, y0, _, _ = piece['shape'][0]
        assert [(x0 // 16, y0 // 16), *piece.get('at', ())] == placements
        assert piece['clip_projected_art']
        actual = {(i % width, i // width) for i, block in enumerate(blocks)
                  if block & 0x3ff == tile and (block >> 10) & 3 == 1}
        assert len(set(placements)) == len(placements)
        assert set(placements) == actual, (hex(tile), actual ^ set(placements))
        assert not expected.intersection(actual)
        expected.update(actual)
assert len(expected) == 39
assert {(3, 4), (3, 5)} <= expected  # the western stair approach
map_data = json.loads((game / 'data/maps/RusturfTunnel/map.json').read_text())
for kind in ('object_events', 'warp_events', 'coord_events', 'bg_events'):
    for event in map_data.get(kind, []):
        assert (event['x'], event['y']) not in expected, (kind, event)
rocks = {(e['x'], e['y']) for e in map_data['object_events']
         if e['graphics_id'] == 'OBJ_EVENT_GFX_BREAKABLE_ROCK'}
assert rocks == {(24, 4), (24, 5)} and not rocks & expected
packed_path = Path(sys.argv[1]) if len(sys.argv) > 1 else game / '3ds_port/romfs/voxel/buildings.bin'
coverage, _ = inventory.building_coverage(packed_path)
assert coverage[index]['cells'] == expected
assert coverage[index]['placements'] == 39
print('PASS: all 39 Rusturf rock placements match blocked tiles; warps and Rock Smash remain clear')
