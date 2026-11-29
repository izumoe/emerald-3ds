"""Prove the summit markers' artwork, placements and closed 3D shapes."""
from pathlib import Path
import sys
import tempfile

root = Path(__file__).resolve().parents[2]
game = root if (root / 'data/layouts/layouts.json').exists() else root / 'build/production'
sys.path.insert(0, str(game / '3ds_port/scripts'))
import gen_voxel_buildings as gen
import voxel_building_specs as specs
import voxel_pyre_altar as altar

marker_specs = altar.marker_specs()
assert [len(s['at']) for s in marker_specs] == [2, 14, 18]
layout = gen.vb.LayoutArt(altar.LAYOUT)
for spec, tile in zip(marker_specs, (0x32b, 0x324, 0x325)):
    assert spec['quads'] == {(0, 0): 15}
    for lid, x, y in spec['at']:
        assert lid == altar.LAYOUT and layout.metatile(x, y) == tile
        assert (layout.blocks[y * layout.w + x] >> 10) & 3

all_specs = specs.SPECS
try:
    specs.SPECS = marker_specs
    models = [m for m in gen.build_models('pyre_summit_marker_')
              if m.name.startswith('pyre_summit_marker_')]
finally:
    specs.SPECS = all_specs
assert len(models) == 3
for model in models:
    tags = {tag for _, _, tag in model.mesh.tris}
    assert any('~behind' in tag for tag in tags)
    points = [point for tri, _, _ in model.mesh.tris for point in tri]
    assert min(p[1] for p in points) == 0 and max(p[1] for p in points) == 8
    assert model.spec['owned'] == {(0, 0)}
with tempfile.TemporaryDirectory(prefix='pyre-markers-') as out:
    assert gen.verify(models, out, complete=False)
print('PASS summit markers: blocked placements, original art, closed backs and unchanged ground')
