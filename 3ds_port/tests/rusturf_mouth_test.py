"""Validate the recessed Rusturf entrances against map art and warp data."""
import json
from pathlib import Path
import sys
import subprocess
import tempfile
import unittest

root = Path(__file__).resolve().parents[2]
game = root / 'build/production'
if not (game / 'data/layouts/layouts.json').exists():
    raise SystemExit('a prepared build/production game tree is required')
sys.path.insert(0, str(game / '3ds_port/scripts'))
import voxel_building as vb
import voxel_cave_mouth as mouth
from PIL import Image


class RusturfMouthTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = vb.LayoutArt('LAYOUT_ROUTE116')
        cls.art = Image.new('RGBA', (16, 32))
        cls.art.paste(cls.layout.cell_image(0x09f), (0, 0))
        cls.art.paste(cls.layout.cell_image(0x0a7), (0, 16))
        cls.mask = mouth.opening_mask(cls.art)
        if cls.art.getpixel((8, 20))[:3] != mouth.DARK:
            raise AssertionError('the backstop sample is no longer the cave-dark color')

    def test_all_placements_retain_matching_tiles_and_warps(self):
        for map_name, lid, x, y in (('Route116','LAYOUT_ROUTE116',47,7),
                                     ('Route116','LAYOUT_ROUTE116',65,9),
                                     ('VerdanturfTown','LAYOUT_VERDANTURF_TOWN',8,0)):
            a = vb.LayoutArt(lid)
            self.assertEqual((a.metatile(x, y), a.metatile(x, y + 1)), (0x09f, 0x0a7))
            data = json.loads((game / 'data/maps' / map_name / 'map.json').read_text())
            self.assertTrue(any(w['x'] == x and w['y'] == y + 1 and
                                w['dest_map'] == 'MAP_RUSTURF_TUNNEL'
                                for w in data['warp_events']), (lid, x, y))

    def test_merged_contours_cover_exact_opening_boundary(self):
        expected = set()
        for x, y in self.mask:
            for dx, dy in ((-1,0),(1,0),(0,-1),(0,1)):
                if (x+dx, y+dy) not in self.mask:
                    fixed = x if dx < 0 else x+1 if dx > 0 else y if dy < 0 else y+1
                    along = y if dx else x
                    expected.add((dx,dy,fixed,along))
        actual = []
        for (dx,dy), a, b in mouth.boundary_runs(self.mask):
            if dx:
                actual.extend((dx,dy,a[0],v) for v in range(min(a[1],b[1]),max(a[1],b[1])))
            else:
                actual.extend((dx,dy,a[1],u) for u in range(min(a[0],b[0]),max(a[0],b[0])))
        self.assertEqual(len(actual), len(set(actual)))
        self.assertEqual(set(actual), expected)

    def test_isolated_pack_has_only_intended_placements_and_relief_changes(self):
        import voxel_engine_view as ev
        import voxel_relief_fixes as fixes
        source = game / '3ds_port/romfs/voxel/relief.bin'
        if not source.exists():
            self.skipTest('packed relief not present')
        original = source.read_bytes()
        builder = root / '3ds_port/experiments/rusturf_entrances/build_mouth_prototype.py'
        with tempfile.TemporaryDirectory() as d:
            pack, relief = Path(d) / 'mouth.bin', Path(d) / 'relief.bin'
            subprocess.run([sys.executable, str(builder), '--pack', str(pack), '--relief', str(relief)],
                           cwd=root, check=True, stdout=subprocess.DEVNULL)
            self.assertEqual(original, source.read_bytes())
            entries = json.loads((game / 'data/layouts/layouts.json').read_text())['layouts']
            ids = {e['id']: i+1 for i, e in enumerate(entries)}
            expected = {(ids['LAYOUT_ROUTE116'], 47, 7), (ids['LAYOUT_ROUTE116'], 65, 9),
                        (ids['LAYOUT_VERDANTURF_TOWN'], 8, 0)}
            built = ev.Buildings(str(pack))
            self.assertEqual({(p[0], p[2], p[3]) for p in built.placements}, expected)
            before, after = fixes.parse(original), fixes.parse(relief.read_bytes())
            self.assertEqual(before['variants'], after['variants'])
            self.assertEqual(before['edges'], after['edges'])
            selected = {(lid,x,y+dy) for lid,x,y in expected for dy in (0,1)}
            for lid in before['layouts']:
                old, new = before['layouts'][lid], after['layouts'][lid]
                self.assertEqual({k:v for k,v in old.items() if k != 'cells'},
                                 {k:v for k,v in new.items() if k != 'cells'})
                self.assertEqual({k:v for k,v in old['cells'].items() if (lid,*k) not in selected},
                                 {k:v for k,v in new['cells'].items() if (lid,*k) not in selected})
            self.assertEqual({k:v for k,v in before['cuts'].items() if k not in selected},
                             {k:v for k,v in after['cuts'].items() if k not in selected})
            for lid,x,y in selected:
                self.assertNotIn((x,y), after['layouts'][lid]['cells'])
                self.assertNotIn((lid,x,y), after['cuts'])

    def test_model_projection_and_texture_density(self):
        parts, art = mouth.parts_art(self.art)
        model = vb.Model('test_mouth', art, parts, (1,2), 1)
        self.assertEqual(vb.density_check(model), [])
        self.assertEqual(len(model.mesh.tris), 120)
        self.assertTrue(any(tag == 'mouth.backstop~clamp' for _, _, tag in model.mesh.tris))
        for tri, _, tag in model.mesh.tris:
            for x, y, z, u, v in tri:
                self.assertGreaterEqual(y, 0)
                if tag.endswith('~proj'):
                    self.assertAlmostEqual(x, u)
                    self.assertAlmostEqual(z-y, v)
            if tag == 'mouth.reveal':
                # A reveal is edge-on in the original projection.
                points = [(p[0], p[2]-p[1]) for p in tri]
                area = ((points[1][0]-points[0][0])*(points[2][1]-points[0][1]) -
                        (points[1][1]-points[0][1])*(points[2][0]-points[0][0]))
                self.assertAlmostEqual(area, 0)


if __name__ == '__main__':
    unittest.main()
