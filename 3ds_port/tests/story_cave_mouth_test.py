"""Exercise story-controlled cave mouths in both live tile states."""
from collections import Counter
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
GAME = ROOT / 'build/production'
if not (GAME / 'data/layouts/layouts.json').exists():
    raise SystemExit('a prepared build/production game tree is required')
sys.path.insert(0, str(GAME / '3ds_port/scripts'))
sys.path.insert(0, str(ROOT / '3ds_port/experiments/story_cave_mouths'))

import state_preview
import voxel_building as vb
import voxel_cave_mouth as base_cave
import voxel_engine_view as ev
import voxel_relief_fixes as vrf
import voxel_story_cave_mouth as cave

CASES = {
    ('LAYOUT_ROUTE105', 9, 19): ('Route105', 'MAP_ISLAND_CAVE', 0),
    ('LAYOUT_ROUTE111', 29, 86): ('Route111', 'MAP_DESERT_RUINS', 0),
    ('LAYOUT_ROUTE111_NO_MIRAGE_TOWER', 29, 86): ('Route111', 'MAP_DESERT_RUINS', 0),
    ('LAYOUT_ROUTE120', 7, 54): ('Route120', 'MAP_ANCIENT_TOMB', 160),
    ('LAYOUT_JAGGED_PASS', 16, 17): ('JaggedPass', 'MAP_MAGMA_HIDEOUT_1F', 32),
    ('LAYOUT_SKY_PILLAR_OUTSIDE', 17, 12): ('SkyPillar_Outside', 'MAP_SKY_PILLAR_ENTRANCE', 0),
    ('LAYOUT_BATTLE_FRONTIER_OUTSIDE_WEST', 39, 54): ('BattleFrontier_OutsideWest', 'MAP_ARTISAN_CAVE_B1F', -48),
}


class StoryCaveMouthTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.pack = Path(cls.tmp.name) / 'mouths.bin'
        cls.relief = Path(cls.tmp.name) / 'relief.bin'
        subprocess.run([sys.executable, str(ROOT / '3ds_port/experiments/story_cave_mouths/build_prototype.py'),
                        '--pack', str(cls.pack), '--relief', str(cls.relief)],
                       cwd=ROOT, check=True, stdout=subprocess.DEVNULL)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_warps_and_live_conditions(self):
        expected = Counter()
        for name, config in cave.STYLES.items():
            ref_lid = config.get('reference', config['placed'][0])[0]
            ref = vb.LayoutArt(ref_lid)
            tiles = base_cave.STYLES[config['base']]['tiles']
            reference_art = tuple(ref.cell_image(tile).tobytes() for tile in tiles)
            for lid, x, y, ground in config['placed']:
                self.assertIn((lid, x, y), CASES)
                map_name, destination, _ = CASES[(lid, x, y)]
                data = json.loads((GAME / 'data/maps' / map_name / 'map.json').read_text())
                self.assertTrue(any(w['x'] == x and w['y'] == y + 1 and w['dest_map'] == destination
                                    for w in data['warp_events']), (lid, x, y))
                layout = vb.LayoutArt(lid)
                self.assertEqual(tuple(layout.cell_image(layout.metatile(x, y + i)).tobytes()
                                       for i in (0, 1)), reference_art, (name, lid, x, y))
                when = config.get('when')
                condition = (when[2], when[0], when[1]) if when else None
                expected[(vrf.layout_index(lid), x, y, ground, condition)] += 1
        packed = ev.Buildings(str(self.pack))
        actual = Counter((p[0], p[2], p[3], p[4], packed.conditions.get(i))
                         for i, p in enumerate(packed.placements))
        self.assertEqual(actual, expected)
        self.assertEqual(sum(actual.values()), 12)

    def test_original_art_and_texture_density(self):
        for name, config in cave.STYLES.items():
            lid, x, y, ground = config.get('reference', config['placed'][0])
            layout = vb.LayoutArt(lid)
            source = layout.building_art(x, y, 1, 2, layout.ground_tiles([ground]))
            parts, art = cave.parts_art(source, name)
            model = vb.Model('test_' + name, art, parts, (1, 2), ground)
            self.assertEqual(vb.ortho_check(model, str(Path(self.tmp.name) / (name + '.png')),
                                            exact=[(0, 0, 16, 32)]), (0, 0, 0))
            self.assertEqual(vb.density_check(model), [])
            self.assertEqual(len(model.mesh.tris), 2 if 'closed_tiles' in config else 120)

    def test_game_scripts_still_use_the_expected_closed_tiles(self):
        for name, x, y in (('Route105', 9, 19), ('Route111', 29, 86), ('Route120', 7, 54)):
            script = (GAME / 'data/maps' / name / 'scripts.inc').read_text()
            self.assertIn('call_if_unset FLAG_REGI_DOORS_OPENED', script)
            self.assertIn(f'setmetatile {x}, {y}, METATILE_General_RockWall_RockBase', script)
            self.assertIn(f'setmetatile {x}, {y + 1}, METATILE_General_RockWall_SandBase', script)
        route111 = (GAME / 'data/maps/Route111/scripts.inc').read_text()
        self.assertIn('setmaplayoutindex LAYOUT_ROUTE111_NO_MIRAGE_TOWER', route111)
        jagged = (GAME / 'data/maps/JaggedPass/scripts.inc').read_text()
        self.assertIn('setmetatile 16, 17, METATILE_Lavaridge_RockWall', jagged)
        self.assertIn('setmetatile 16, 18, METATILE_Lavaridge_RockWall', jagged)
        self.assertIn('setmetatile 16, 17, METATILE_Lavaridge_CaveEntrance_Top', jagged)
        self.assertIn('setmetatile 16, 18, METATILE_Lavaridge_CaveEntrance_Bottom', jagged)
        labels = (GAME / 'include/constants/metatile_labels.h').read_text()
        for symbol, expected in (('METATILE_General_RockWall_RockBase', 0x07c),
                                 ('METATILE_General_RockWall_SandBase', 0x091),
                                 ('METATILE_Lavaridge_RockWall', 0x274),
                                 ('METATILE_Lavaridge_CaveEntrance_Top', 0x256),
                                 ('METATILE_Lavaridge_CaveEntrance_Bottom', 0x25e)):
            match = re.search(r'^#define\s+' + symbol + r'\s+(0x[0-9a-fA-F]+)', labels, re.M)
            self.assertIsNotNone(match, symbol)
            self.assertEqual(int(match.group(1), 16), expected, symbol)

    def test_relief_foundations_are_limited_to_the_doorways(self):
        source = GAME / '3ds_port/romfs/voxel/relief.bin'
        before = vrf.parse(source.read_bytes())
        after = vrf.parse(self.relief.read_bytes())
        self.assertEqual(before['variants'], after['variants'])
        self.assertEqual(before['edges'], after['edges'])
        selected = {(vrf.layout_index(lid), x, y + dy)
                    for lid, x, y in CASES for dy in (0, 1)}
        jagged = vrf.layout_index('LAYOUT_JAGGED_PASS')
        corners = {(jagged, 15, 16), (jagged, 17, 16)}
        for lid, x, y in CASES:
            _, _, floor = CASES[(lid, x, y)]
            index = vrf.layout_index(lid)
            path = before['layouts'][index]['cells'].get((x, y + 2))
            self.assertEqual(path[-1] if path else 0, floor, (lid, x, y))
            for yy in (y, y + 1):
                self.assertEqual(after['layouts'][index]['cells'][(x, yy)], [floor] * 25)
                self.assertNotIn((index, x, yy), after['cuts'])
        for index, table in before['layouts'].items():
            self.assertEqual({p: v for p, v in table['cells'].items() if (index, *p) not in selected},
                             {p: v for p, v in after['layouts'][index]['cells'].items()
                              if (index, *p) not in selected})
        self.assertEqual({k: v for k, v in before['cuts'].items() if k not in selected | corners},
                         {k: v for k, v in after['cuts'].items() if k not in selected | corners})
        for key in corners:
            self.assertEqual(after['cuts'][key][0], vrf.NO_VARIANT)
            self.assertEqual(after['cuts'][key][3:5], [0x274, 255])

    def test_host_renderer_switches_open_and_closed_models(self):
        old_pack, old_relief = os.environ.get('VOXEL_BUILDINGS'), os.environ.get('VOXEL_RELIEF')
        os.environ['VOXEL_BUILDINGS'], os.environ['VOXEL_RELIEF'] = str(self.pack), str(self.relief)
        try:
            for lid in state_preview.closed_tiles():
                _, pages, _, _ = ev.scene(lid)
                self.assertEqual(sum(map(len, pages.values())), 120, lid)
                with state_preview.painted_closed(lid):
                    _, pages, _, _ = ev.scene(lid)
                self.assertEqual(sum(map(len, pages.values())), 2, lid)
        finally:
            for key, old in (('VOXEL_BUILDINGS', old_pack), ('VOXEL_RELIEF', old_relief)):
                if old is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = old


if __name__ == '__main__':
    unittest.main()
