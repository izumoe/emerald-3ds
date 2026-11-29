"""Check cave-mouth variants, permanent warps, and their terrace foundations."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
GAME = ROOT / 'build/production'
if not (GAME / 'data/layouts/layouts.json').exists():
    raise SystemExit('a prepared build/production game tree is required')
sys.path.insert(0, str(GAME / '3ds_port/scripts'))

from PIL import Image
import voxel_building as vb
import voxel_cave_mouth as mouths
import voxel_engine_view as ev
import voxel_relief_fixes as vrf

NEW = {
    ('LAYOUT_EVER_GRANDE_CITY', 18, 40): ('EverGrandeCity', 'MAP_VICTORY_ROAD_1F', -16),
    ('LAYOUT_EVER_GRANDE_CITY', 18, 26): ('EverGrandeCity', 'MAP_VICTORY_ROAD_1F', -16),
    ('LAYOUT_ROUTE106', 48, 15): ('Route106', 'MAP_GRANITE_CAVE_1F', 0),
    ('LAYOUT_ROUTE112', 11, 35): ('Route112', 'MAP_FIERY_PATH', 48),
    ('LAYOUT_ROUTE112', 22, 9): ('Route112', 'MAP_FIERY_PATH', 0),
    ('LAYOUT_ROUTE114', 8, 62): ('Route114', 'MAP_METEOR_FALLS_1F_1R', 64),
    ('LAYOUT_ROUTE115', 27, 36): ('Route115', 'MAP_METEOR_FALLS_1F_1R', 32),
}


class CaveMouthBatchTest(unittest.TestCase):
    def test_permanent_placements_match_original_tiles_and_warps(self):
        actual = set()
        for name, config in mouths.STYLES.items():
            for lid, x, y, _ in config['placed']:
                key = (lid, x, y)
                if key not in NEW:
                    continue
                actual.add(key)
                layout = vb.LayoutArt(lid)
                self.assertEqual((layout.metatile(x, y), layout.metatile(x, y + 1)), config['tiles'])
                map_name, destination, _ = NEW[key]
                data = json.loads((GAME / 'data/maps' / map_name / 'map.json').read_text())
                self.assertTrue(any(w['x'] == x and w['y'] == y + 1 and w['dest_map'] == destination
                                    for w in data['warp_events']), key)
        self.assertEqual(actual, set(NEW))
        # Route 105 closes Island Cave by changing tiles until its puzzle is
        # solved. It must not be replaced by an always-visible static model.
        self.assertFalse(any(lid == 'LAYOUT_ROUTE105' for config in mouths.STYLES.values()
                             for lid, _, _, _ in config['placed']))

    def test_each_palette_preserves_projection_and_texel_density(self):
        interiors = {}
        with tempfile.TemporaryDirectory() as directory:
            for style, config in mouths.STYLES.items():
                lid, _, _, ground = config['placed'][0]
                layout = vb.LayoutArt(lid)
                art = Image.new('RGBA', (16, 32))
                for j, tile in enumerate(config['tiles']):
                    art.paste(layout.cell_image(tile), (0, j * 16))
                parts, texture = mouths.style_parts_art(art, style)
                model = vb.Model('test_' + style, texture, parts, (1, 2), ground)
                self.assertEqual(vb.ortho_check(model, str(Path(directory) / (style + '.png')),
                                                exact=[(0, 0, 16, 32)]), (0, 0, 0))
                self.assertEqual(vb.density_check(model), [])
                self.assertEqual(len(model.mesh.tris), 120)
                interiors[style] = art.convert('RGB').getpixel((8, 20))
        self.assertNotEqual(interiors['meteor'], interiors['standard'])

    def test_foundations_match_paths_and_only_change_target_cells(self):
        source = GAME / '3ds_port/romfs/voxel/relief.bin'
        if not source.exists():
            self.skipTest('packed relief not present')
        before_bytes = source.read_bytes()
        before = vrf.parse(before_bytes)
        fixes = json.loads((ROOT / '3ds_port/assets/voxel/relief_fixes.json').read_text())
        with tempfile.TemporaryDirectory() as directory:
            pack = Path(directory) / 'prototype.bin'
            relief = Path(directory) / 'relief.bin'
            subprocess.run([sys.executable, str(ROOT / '3ds_port/experiments/cave_mouths/build_prototype.py'),
                            '--pack', str(pack), '--relief', str(relief)],
                           cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
            self.assertEqual(source.read_bytes(), before_bytes)
            after = vrf.parse(relief.read_bytes())
            ids = {key[0]: vrf.layout_index(key[0]) for key in NEW}
            expected = {(ids[lid], x, y) for lid, x, y in NEW}
            self.assertEqual({(p[0], p[2], p[3]) for p in ev.Buildings(str(pack)).placements}, expected)
            selected = {(ids[lid], x, y + dy) for lid, x, y in NEW for dy in (0, 1)}
            for lid, x, y in NEW:
                _, _, floor = NEW[(lid, x, y)]
                table = after['layouts'][ids[lid]]
                for yy in (y, y + 1):
                    self.assertEqual(table['cells'][(x, yy)], [floor] * 25)
                    self.assertNotIn((ids[lid], x, yy), after['cuts'])
                    fix = fixes['layouts'][lid]['cells'][f'{x},{yy}']
                    self.assertEqual(fix['grid'], [floor] * 25)
                    self.assertTrue(fix['cut']['delete'])
                path = before['layouts'][ids[lid]]['cells'].get((x, y + 2))
                self.assertEqual(path[-1] if path else 0, floor, (lid, x, y))
            for index, table in before['layouts'].items():
                self.assertEqual({p: v for p, v in table['cells'].items() if (index, *p) not in selected},
                                 {p: v for p, v in after['layouts'][index]['cells'].items()
                                  if (index, *p) not in selected})
            self.assertEqual({k: v for k, v in before['cuts'].items() if k not in selected},
                             {k: v for k, v in after['cuts'].items() if k not in selected})


if __name__ == '__main__':
    unittest.main()
