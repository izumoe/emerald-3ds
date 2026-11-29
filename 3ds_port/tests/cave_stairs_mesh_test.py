"""Check actual emitted cave stair treads and their atlas samples."""
from pathlib import Path
import os
import sys

root = Path(__file__).resolve().parents[2]
port = root / 'build/production/3ds_port'
if len(sys.argv) > 1:
    os.environ['VOXEL_RELIEF'] = str(Path(sys.argv[1]).resolve())
sys.path.insert(0, str(port / 'scripts'))
import voxel_engine_view as view  # noqa: E402
import voxel_relief_lines as lines  # noqa: E402

for layout, tile, positions in (
    ('LAYOUT_RUSTURF_TUNNEL', 0x21f, ((8, 3), (4, 6), (29, 10))),
    ('LAYOUT_GRANITE_CAVE_B2F', 0x204, ((15, 13),)),
):
    groups, _, _, chunks = view.scene(layout)
    assert not any(chunk['dropped'] for chunk in chunks)
    for x, y in positions:
        found = {'tread': [], 'riser': []}
        for tri in groups['atlas']:
            if lines.atlas_id(tri) != tile:
                continue
            if not all(x - 1e-5 <= p[0] <= x + 1 + 1e-5 and
                       y - 1e-5 <= p[2] <= y + 2.51 for p in tri):
                continue
            dx = max(p[0] for p in tri) - min(p[0] for p in tri)
            dy = max(p[1] for p in tri) - min(p[1] for p in tri)
            dz = max(p[2] for p in tri) - min(p[2] for p in tri)
            if dx < .99 or (dy >= 1e-5 and dz >= 1e-5):
                continue
            kind = 'tread' if dy < 1e-5 else 'riser'
            rows = tuple(sorted({round((p[4] * lines.GRID - tile // lines.GRID) * 16, 3)
                                 for p in tri}))
            found[kind].append(rows)
        # Two triangles per step. The final riser closes the bottom edge.
        assert len(found['tread']) == 8 and len(found['riser']) == 10, (layout, x, y, found)
        for k in range(4):
            assert found['tread'].count((4*k + .5, 4*k + 1.5)) == 2
            assert found['riser'].count((4*k + 2.5, 4*k + 3.5)) == (4 if k == 3 else 2)
print('PASS: cave stairs emit four treads and sample highlights and risers separately')
