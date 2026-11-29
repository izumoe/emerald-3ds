"""Verify the engine emits level treads and risers for both big flights."""
from pathlib import Path
import os
import sys

root = Path(__file__).resolve().parents[2]
game = root / 'build/production'
sys.path.insert(0, str(game / '3ds_port/scripts'))
import voxel_engine_view as view

if len(sys.argv) > 1:
    os.environ['VOXEL_RELIEF'] = str(Path(sys.argv[1]).resolve())
os.chdir(game)
for name, bounds, minimum, unique in (
    ('LAYOUT_LILYCOVE_CITY', (11, 13, 16.5, 18.5, 9, 10), 30, 8),
    ('LAYOUT_MOSSDEEP_CITY', (63, 66, 24, 29, 4, 8), 90, 16),
):
    groups, _, _, chunks = view.scene(name)
    assert not any(c['dropped'] for c in chunks), name
    x0, x1, z0, z1, h0, h1 = bounds
    treads, risers = [], []
    for tri in groups['atlas']:
        if not all(x0-.001 <= p[0] <= x1+.001 and z0-.001 <= p[2] <= z1+.001
                   and h0-.001 <= p[1] <= h1+.001 for p in tri):
            continue
        ys, zs = [p[1] for p in tri], [p[2] for p in tri]
        if max(ys) - min(ys) < .0001 and max(zs) - min(zs) > .01:
            treads.append(tri)
        if max(zs) - min(zs) < .0001 and max(ys) - min(ys) > .01:
            risers.append(tri)
    assert len(treads) >= minimum and len(risers) >= minimum, (name, len(treads), len(risers))
    assert len({round(t[0][1] * 16, 1) for t in treads}) >= unique, name
    print(f'{name}: {len(treads)} horizontal tread triangles, {len(risers)} riser triangles')
print('PASS: engine geometry has actual treads and risers within chunk budgets')
