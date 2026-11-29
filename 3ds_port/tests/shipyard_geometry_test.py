"""Exercise the two Shipyard floors and the furniture they share with Aqua."""
import contextlib
import copy
import io
import json
import os
from pathlib import Path
import sys
import tempfile

root = Path(__file__).resolve().parents[2]
game = root if (root / 'data/layouts/layouts.json').exists() else root / 'build/production'
sys.path.insert(0, str(game / '3ds_port/scripts'))
import gen_voxel_buildings as gen
import voxel_building as vb
import voxel_building_specs as specs

rooms = ('LAYOUT_SLATEPORT_CITY_STERNS_SHIPYARD_1F',
         'LAYOUT_SLATEPORT_CITY_STERNS_SHIPYARD_2F',
         'LAYOUT_AQUA_HIDEOUT_B1F', 'LAYOUT_AQUA_HIDEOUT_B2F')
names = {'rustboro_city_devon_corp_2f', 'shipyard_1f', 'shipyard_2f',
         'aqua_hideout_b1f', 'aqua_hideout_b2f'}
specs.SPECS = [copy.deepcopy(s) for s in specs.SPECS if s.get('name') in names]
with tempfile.TemporaryDirectory(prefix='shipyard-geometry-') as out:
    with contextlib.redirect_stdout(io.StringIO()):
        models = gen.build_models()
        by_name = {m.name: m for m in models}
        layouts = json.loads((game / 'data/layouts/layouts.json').read_text())['layouts']
        desk = by_name['shipyard_1f_desk_n']
        placements = gen.find_placements(desk, layouts)
        assert not any(p[4] == rooms[0] for p in placements)
        for layout, x, y in ((rooms[1], 2, 5), (rooms[2], 6, 7), (rooms[3], 11, 6)):
            assert any(p[4] == layout and p[1:3] == (x, y) for p in placements)
        hook = by_name['shipyard_1f_crane_hook']
        placements = gen.find_placements(hook, layouts)
        assert {(p[4], p[1], p[2]) for p in placements} == {(rooms[0], 17, 0), (rooms[0], 20, 0)}
        assert hook.triangle_count() >= 12
        wrong, missing, extra = vb.ortho_check(hook, os.path.join(out, 'hook.png'),
                                               exact=hook.spec.get('exact'))
        assert (wrong, missing, extra) == (0, 0, 0), (wrong, missing, extra)
        for suffix in ('console', 'capsule', 'nose', 'girder_w', 'girder_e'):
            model = by_name['shipyard_2f_pit_' + suffix]
            assert model.triangle_count() > 0
            wrong, missing, extra = vb.ortho_check(model, os.path.join(out, suffix + '.png'),
                                                    exact=model.spec.get('exact'))
            assert (wrong, missing, extra) == (0, 0, 0), (suffix, wrong, missing, extra)
        for layout in rooms[:3]:
            assert gen.room_check(models, layout, out) == 0, layout
        assert gen.interior_lint(models, [rooms[0]], out, complete=False) == 0
print('PASS: Shipyard workshop and shared desk placements')
