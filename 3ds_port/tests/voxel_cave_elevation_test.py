"""Checks level interpretation and safe, isolated Victory Road previews."""
import importlib.util
import sys
import tempfile
from pathlib import Path
import unittest
import warnings

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / '3ds_port/scripts/voxel_cave_elevation.py'
spec = importlib.util.spec_from_file_location('voxel_cave_elevation', SCRIPT)
caves = importlib.util.module_from_spec(spec)
spec.loader.exec_module(caves)
PROFILE = caves.read_profile(caves.DEFAULT_PROFILE)


class LevelTests(unittest.TestCase):
    def setUp(self):
        self.profile = dict(PROFILE)
        self.profile['level_heights'] = {3: 16, 4: 0}  # labels need not sort by physical height
        entry = {'id': 'LAYOUT_VICTORY_ROAD_1F', 'width': 3, 'height': 4,
                 'secondary_tileset': 'gTileset_Cave'}
        blocks = [(1 << 10)] * 12  # blocked
        def put(x, y, metatile, level):
            blocks[y * 3 + x] = metatile | (level << 12)
        put(1, 0, 0x201, 3)
        put(1, 1, 0x204, 0)
        put(1, 2, 0x204, 0)
        put(1, 3, 0x201, 4)
        self.cave = caves.Cave(entry, blocks, self.profile)

    def test_labels_are_not_numeric_heights_and_stairs_join_landings(self):
        plan = caves.analyze(self.cave)
        flight, = plan['stairs']
        self.assertEqual(flight['boundary_levels'], [3, 4])
        self.assertEqual(flight['slope']['high_level'], 3)
        self.assertEqual(flight['slope']['high_side'], 'min')
        upper = caves.flight_grid(flight, (1, 1))
        lower = caves.flight_grid(flight, (1, 2))
        self.assertEqual(upper[:5], [16] * 5)
        self.assertEqual(upper[-5:], lower[:5])
        self.assertEqual(lower[-5:], [0] * 5)

    def test_missing_label_height_is_not_guessed(self):
        self.profile['level_heights'] = {3: 16}
        self.assertIsNone(caves.analyze(self.cave)['stairs'][0]['slope'])

    def test_rim_check_catches_open_edges_but_allows_a_bridge(self):
        cells = {(1, 1): [16] * 25, (2, 1): [0] * 25}
        kind = {(1, 1): 'rock_rim', (2, 1): 'bridge'}
        problems = caves.rim_mismatches(self.cave, cells, kind)
        self.assertTrue(problems)
        self.assertNotIn(((1, 1), (2, 1)), problems)

    def test_components_use_cardinal_neighbors(self):
        self.assertEqual(caves.connected({(0, 0), (1, 1), (2, 1)}),
                         [[(0, 0)], [(1, 1), (2, 1)]])


@unittest.skipUnless((caves.DEFAULT_GAME / 'data/layouts/layouts.json').exists(),
                     'full game layout data not present')
class VictoryRoadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cave = caves.layout_from_game(caves.DEFAULT_GAME, 'LAYOUT_VICTORY_ROAD_1F', PROFILE)
        cls.plan = caves.analyze(cls.cave)

    def test_bridge_has_distinct_underpass_and_gated_decks(self):
        bridge = next(b for b in self.plan['bridges'] if (14, 34) in b['cells'])
        self.assertEqual(bridge['deck_level'], 4)
        self.assertEqual(bridge['underpass_levels'], [3])
        self.assertEqual(len(bridge['shared_cells']), 6)
        special = next(d for d in bridge['proposed_deck_cells'] if d['cell'] == (14, 34))
        landing = next(d for d in bridge['proposed_deck_cells'] if d['cell'] == (12, 34))
        self.assertEqual((special['gate'], special['top_px']), (4, 16))
        self.assertEqual(landing['gate'], 0)

    def test_stairs_and_matching_cliff_follow_map_labels(self):
        stair = next(s for s in self.plan['stairs'] if (9, 36) in s['cells'])
        self.assertEqual(stair['slope']['high_level'], 4)
        cells, kind = caves.proposed_grids(self.cave, self.plan, (7, 31, 25, 39))
        self.assertEqual(kind[(9, 36)], 'stair')
        self.assertEqual(cells[(9, 36)][:5], [16] * 5)
        self.assertEqual(cells[(9, 36)][-5:], cells[(9, 37)][:5])
        self.assertEqual(cells[(9, 37)][-5:], [0] * 5)
        self.assertEqual(kind[(10, 36)], 'rock_rim')
        self.assertNotIn((14, 33), cells)  # level-3 floor under the bridge stays low

    def test_curved_rims_join_adjacent_landing_and_stairs(self):
        cells, kind = caves.proposed_grids(self.cave, self.plan, (7, 31, 25, 39))
        self.assertEqual(kind[(8, 33)], 'rock_rim')
        self.assertEqual(kind[(9, 33)], 'landing')
        self.assertEqual([cells[(8, 33)][i] for i in (4, 9, 14, 19, 24)],
                         [cells[(9, 33)][i] for i in (0, 5, 10, 15, 20)])
        self.assertEqual([cells[(8, 36)][i] for i in (4, 9, 14, 19, 24)],
                         [cells[(9, 36)][i] for i in (0, 5, 10, 15, 20)])
        # Every non-bridge edge of a raised rim matches its neighbor,
        # including an unraised tile. Bridge edges intentionally have a deck.
        directions = ((1, 0, (4, 9, 14, 19, 24), (0, 5, 10, 15, 20)),
                      (-1, 0, (0, 5, 10, 15, 20), (4, 9, 14, 19, 24)),
                      (0, 1, (20, 21, 22, 23, 24), (0, 1, 2, 3, 4)),
                      (0, -1, (0, 1, 2, 3, 4), (20, 21, 22, 23, 24)))
        for (x, y), grid in cells.items():
            if kind[(x, y)] != 'rock_rim':
                continue
            self.assertFalse(self.cave.walkable((x, y)))
            for dx, dy, edge, other in directions:
                neighbor = (x + dx, y + dy)
                if kind.get(neighbor) == 'bridge':
                    continue
                other_grid = cells.get(neighbor, [0] * 25)
                self.assertEqual([grid[i] for i in edge],
                                 [other_grid[i] for i in other], (x, y, neighbor))

    def test_preview_cannot_write_game_assets_or_cut_a_bridge(self):
        source = caves.DEFAULT_GAME / '3ds_port/romfs/voxel/relief.bin'
        if not source.exists():
            self.skipTest('built relief not present')
        with self.assertRaisesRegex(ValueError, 'outside the game'):
            caves.write_preview(self.cave, self.plan, (7, 31, 25, 39), caves.DEFAULT_GAME, source)
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / 'preview.bin'
            with self.assertRaisesRegex(ValueError, 'cuts through'):
                caves.write_preview(self.cave, self.plan, (14, 33, 17, 36), caves.DEFAULT_GAME, out)
            self.assertFalse(out.exists())

    def test_preview_preserves_other_layouts_and_runtime_asset(self):
        source = caves.DEFAULT_GAME / '3ds_port/romfs/voxel/relief.bin'
        if not source.exists():
            self.skipTest('built relief not present')
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / 'preview.bin'
            before_bytes = source.read_bytes()
            # Existing relief generator opens many source files without context
            # managers; avoid flooding the test output with its ResourceWarnings.
            with warnings.catch_warnings():
                warnings.simplefilter('ignore', ResourceWarning)
                counts = caves.write_preview(self.cave, self.plan, (7, 31, 25, 39), caves.DEFAULT_GAME, out)
            self.assertEqual(counts['bridge'], 16)
            self.assertEqual(before_bytes, source.read_bytes())
            sys.path.insert(0, str(caves.DEFAULT_GAME / '3ds_port/scripts'))
            import voxel_relief_fixes as fixes
            before, after = fixes.parse(before_bytes), fixes.parse(out.read_bytes())
            import re
            header = (caves.DEFAULT_GAME / 'include/constants/layouts.h').read_text()
            lid = int(re.search(r'^#define\s+LAYOUT_VICTORY_ROAD_1F\s+(\d+)', header, re.M).group(1))
            self.assertEqual({k: v for k, v in before['layouts'].items() if k != lid},
                             {k: v for k, v in after['layouts'].items() if k != lid})
            self.assertEqual({k: v for k, v in before['cuts'].items() if k[0] != lid},
                             {k: v for k, v in after['cuts'].items() if k[0] != lid})
            self.assertEqual(before['variants'], after['variants'])
            self.assertEqual(before['edges'], after['edges'])


if __name__ == '__main__':
    unittest.main()
