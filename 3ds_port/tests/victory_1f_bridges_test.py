"""Check all Victory Road 1F crossings against map events and game lookups."""

from copy import deepcopy
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[2]
game = root if (root / 'data/layouts/layouts.json').exists() else root / 'build/production'
port = game / '3ds_port'
sys.path.insert(0, str(port / 'scripts'))
import gen_voxel_buildings as gen
import voxel_cave_elevation as ce
import voxel_relief_fixes as vf
import voxel_victory_1f as crossings
import voxel_victory_bridge as bridge

models = crossings.build_models()
assert len(models) == 5 and all(not bridge.validate_model(model) for model in models)
patch, spans = crossings.reviewed_crossings()
deck = {tuple(cell) for span in spans for cell in span['cells']}
assert len(deck) == 80

# There must be only one physical backing triangle at any world-space point.
backings = set()
for model in models:
    x, y, _, _ = model.spec['rect']
    for triangle, _, tag in model.mesh.tris:
        if tag != 'floor.backing':
            continue
        key = tuple(sorted((round(px + x * 16, 4), round(py, 4), round(pz + y * 16, 4))
                           for px, py, pz, _, _ in triangle))
        assert key not in backings
        backings.add(key)

profile = ce.read_profile(ce.DEFAULT_PROFILE)
profile['level_heights'][4] = crossings.HEIGHT
cave = ce.layout_from_game(game, crossings.LAYOUT, profile)
plan = ce.analyze(cave)
assert all(stair['slope'] for stair in plan['stairs'])
entries = crossings.deck_table()
assert len(entries) == 80 and sum(row[5] == 4 for row in entries) == 30

with tempfile.TemporaryDirectory(prefix='victory-1f-') as directory:
    directory = Path(directory)
    pack, relief, exe = (directory / name for name in ('buildings.bin', 'relief.bin', 'walk-test'))
    gen.export(models, str(pack))
    data = vf.parse((port / 'romfs/voxel/relief.bin').read_bytes())
    lid = vf.layout_index(crossings.LAYOUT)
    cells, cuts, depths = data['layouts'][lid]['cells'], data['cuts'], data['depths']
    applied = all(cells.get(tuple(q['cell'])) == q['after']
                  and depths.get((lid, *q['cell'])) == q['after_depth'] for q in patch['cells']) \
        and all(cuts.get((lid, *q['cell'])) == q['after'] for q in patch['cuts'])
    if not applied:
        before = deepcopy(data)
        assert crossings.apply_relief(data)
        # A formerly joined height/depth edge remains joined unless the
        # separate deck deliberately occupies one of its cells.
        oldcells = before['layouts'][lid]['cells']
        directions = ((1, 0, (4, 9, 14, 19, 24), (0, 5, 10, 15, 20)),
                      (0, 1, (20, 21, 22, 23, 24), (0, 1, 2, 3, 4)))
        for x, y in data['layouts'][lid]['cells']:
            if (x, y) in deck:
                continue
            for dx, dy, aa, bb in directions:
                q = (x + dx, y + dy)
                if q in deck:
                    continue
                for depth in (False, True):
                    def grid(pack, table, point):
                        height = table.get(point, [0] * 25)
                        return pack['depths'].get((lid, *point), height) if depth else height
                    a, b = grid(before, oldcells, (x, y)), grid(before, oldcells, q)
                    c, d = grid(data, cells, (x, y)), grid(data, cells, q)
                    if [a[i] for i in aa] == [b[i] for i in bb]:
                        assert [c[i] for i in aa] == [d[i] for i in bb], ((x, y), q, depth)
    relief.write_bytes(vf.pack(data))
    lines = ['struct Deck { int x, y, gate; };', 'static const struct Deck kDeck[] = {']
    lines += [f'{{{row[1]},{row[2]},{row[5]}}},' for row in entries]
    lines += ['};', 'struct Upper { int x, y; };', 'static const struct Upper kUpper[] = {']
    lines += [f'{{{x},{y}}},' for area in plan['areas'] if area['level'] == 4
              for x, y in area['cells']]
    lines += ['};', 'struct Stair { int x, y, height[4]; };', 'static const struct Stair kStairs[] = {']
    for stair in plan['stairs']:
        for x, y in stair['cells']:
            values = ce.flight_grid(stair, (x, y))
            lines.append(f'{{{x},{y},{{{",".join(str(values[5*j]) for j in range(4))}}}}},')
    lines += ['};']
    (directory / 'victory_1f_fixtures.h').write_text('\n'.join(lines) + '\n')
    command = ['cc', '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror', '-Iinclude', '-Isrc/voxel',
               '-iquote', '../include', '-I' + str(directory), '-D_GNU_SOURCE', '-DPORT_LOG(...)=((void)0)',
               '-DVOXEL_HOST_FILES', f'-DVICTORY_LAYOUT={lid}', f'-DVOXEL_BUILDINGS_PATH="{pack}"',
               f'-DVOXEL_RELIEF_PATH="{relief}"', str(Path(__file__).with_suffix('.c').resolve()),
               'src/voxel/voxel_building.c', 'src/voxel/voxel_relief.c', 'src/voxel/voxel_grade.c',
               'src/3ds_video_decode.c', '-lm', '-o', str(exe)]
    subprocess.run(command, cwd=port, check=True)
    subprocess.run([str(exe)], cwd=port, check=True)
