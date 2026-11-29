"""A reordered cut table must not masquerade as a terrain regression."""
import importlib.util
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / '3ds_port/scripts'))
spec = importlib.util.spec_from_file_location('voxel_relief_diff', root / '3ds_port/scripts/voxel_relief_diff.py')
diff = importlib.util.module_from_spec(spec)
spec.loader.exec_module(diff)

entries = [{'id': 'LAYOUT_A', 'primary_tileset': 'primary_a', 'secondary_tileset': 'tiles_a'},
           {'id': 'LAYOUT_B', 'primary_tileset': 'primary_b', 'secondary_tileset': 'tiles_b'}]
layout = {'w': 2, 'h': 2, 'flags': 0, 'base': 0, 'belt': 0,
          'ease': 0, 'level': False, 'cells': {(0, 0): [16] * 25}}
mask = [0x1234] * 16
base = {'layouts': {1: layout}, 'variants': [(1, 513, mask), (2, 514, mask)],
        'cuts': {(1, 0, 0): [0, 8, 1, 2, 255, 0]}, 'depths': {}, 'edges': []}
reordered = {**base, 'variants': list(reversed(base['variants'])),
             'cuts': {(1, 0, 0): [1, 8, 1, 2, 255, 0]}}
rows = diff.compare(base, reordered, entries)
assert len(rows) == 1 and rows[0]['raw_cut_changes'] == 1
assert rows[0]['semantic_cut_changes'] == 0 and rows[0]['height_changed_cells'] == 0
# A different height, a changed foot and an explicit zero cell all matter.
changed_layout = {**layout, 'cells': {(0, 0): [24] * 25, (1, 1): [0] * 25}}
changed = {**reordered, 'layouts': {1: changed_layout},
           'cuts': {(1, 0, 0): [1, 10, 1, 2, 255, 0]}}
row = diff.compare(base, changed, entries)[0]
assert row['height_changed_cells'] == 1 and row['height_changed_bounds'] == [0, 0, 0, 0]
assert row['zero_cell_presence_changes'] == 1 and row['semantic_cut_changes'] == 1
# Equal ids from different secondary tilesets are different drawings.
altered_tileset = {**reordered, 'variants': [(1, 514, mask), (2, 513, mask)]}
assert diff.compare(base, altered_tileset, entries)[0]['semantic_cut_changes'] == 1
# Primary-tileset variants also need the correct source tileset.
primary_a = {**base, 'variants': [(1, 42, mask)]}
primary_b = {**base, 'variants': [(2, 42, mask)]}
assert diff.compare(primary_a, primary_b, entries)[0]['semantic_cut_changes'] == 1
# Edges or depths can also exist on a layout with no height table.
with_edges = {**base, 'edges': [(2, 1, 2, 3)]}
assert diff.compare(base, with_edges, entries)[0]['edge_records_changed']
with_depth = {**base, 'depths': {(2, 0, 0): 16}}
assert diff.compare(base, with_depth, entries)[0]['explicit_depth_changes'] == 1
print('PASS: reordered cut masks, real terrain changes, tileset scope, edges and depth')
