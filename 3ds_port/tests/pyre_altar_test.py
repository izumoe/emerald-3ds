"""Check the summit altar's placement, silhouette, and closed stone backs."""

from pathlib import Path
import sys
import tempfile

root = Path(__file__).resolve().parents[2]
game = root if (root / 'data/layouts/layouts.json').exists() else root / 'build/production'
sys.path.insert(0, str(game / '3ds_port/scripts'))
import gen_voxel_buildings as gen
import voxel_building_specs as specs
import voxel_pyre_altar as altar

layout = gen.vb.LayoutArt(altar.LAYOUT)
assert tuple(layout.metatile(x, y) for y in range(2, 5) for x in range(22, 25)) == altar.TILES
all_specs = specs.SPECS
try:
    specs.SPECS = [s for s in all_specs if s.get('name') == 'mt_pyre_summit_altar']
    models = gen.build_models('mt_pyre_summit_altar')
finally:
    specs.SPECS = all_specs
assert len(models) == 1
model = models[0]
assert model.spec['placed'] == [(altar.LAYOUT, 22, 2, 1)]
assert model.owned == {(x, y) for y in range(3) for x in range(3)}
tags = {tag for _, _, tag in model.mesh.tris}
for stone in ('back', 'left', 'right'):
    assert any(tag.startswith('stone_' + stone + '.back') for tag in tags)
    points = [p for tri, _, tag in model.mesh.tris if tag.startswith('stone_' + stone)
              for p in tri]
    assert min(p[1] for p in points) == 0 and max(p[1] for p in points) >= 8
altar_points = [p for tri, _, tag in model.mesh.tris if tag.startswith('altar') for p in tri]
assert altar_points and max(p[1] for p in altar_points) == 8
with tempfile.TemporaryDirectory(prefix='pyre-altar-') as out:
    assert gen.verify(models, out, complete=False)
print('PASS: summit altar has closed stones and preserves its original drawing')
