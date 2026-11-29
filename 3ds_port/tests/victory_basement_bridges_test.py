"""Verify basement bridge geometry, water preservation, and actual lookups."""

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
import voxel_victory_basements as basements
import voxel_victory_bridge as north

models = [north.build_model()] + basements.build_models()
assert len(models) == 4 and all(not north.validate_model(m) for m in models)
entries = north.deck_table() + basements.deck_table()
assert len(entries) == 62 and sum(row[5] == 4 for row in entries) == 20

profile = ce.read_profile(ce.DEFAULT_PROFILE)
profile['level_heights'][4] = 16
caves = {layout: ce.layout_from_game(game, layout, profile) for layout in basements.FLOORS}
upper = []
for layout, seeds in ((list(basements.FLOORS)[0], ((31, 15), (41, 15))),
                      (list(basements.FLOORS)[1], ((7, 18), (19, 19), (39, 18)))):
    for area in ce.analyze(caves[layout])['areas']:
        if area['level'] == 4 and any(seed in area['cells'] for seed in seeds):
            upper += [(layout, x, y) for x, y in area['cells']]

with tempfile.TemporaryDirectory(prefix='victory-basements-') as directory:
    directory = Path(directory)
    pack, relief, exe = (directory / name for name in ('buildings.bin', 'relief.bin', 'walk-test'))
    gen.export(models, str(pack))
    data = vf.parse((port / 'romfs/voxel/relief.bin').read_bytes())
    for layout in basements.FLOORS:
        lid = vf.layout_index(layout)
        patch, _ = basements.reviewed_crossings(layout)
        cells, cuts, depths = data['layouts'][lid]['cells'], data['cuts'], data['depths']
        applied = all(cells.get(tuple(q['cell'])) == q['after']
                      and depths.get((lid, *q['cell'])) == q['after_depth'] for q in patch['cells']) \
            and all(cuts.get((lid, *q['cell'])) == q['after'] for q in patch['cuts'])
        if not applied:
            if layout.endswith('B2F'):
                water = {p for p in caves[layout].points()
                         if caves[layout].walkable(p) and caves[layout].level(p) == 1}
                assert not water.intersection(tuple(q['cell']) for q in patch['cells'])
                assert not water.intersection(tuple(q['cell']) for q in patch['cuts'])
            assert layout in basements.apply_relief(data, {layout})
    relief.write_bytes(vf.pack(data))
    b1, b2 = (vf.layout_index(layout) for layout in basements.FLOORS)
    lines = ['struct Deck { int layout, x, y, height, gate; };', 'static const struct Deck kDeck[] = {']
    lines += [f'{{{vf.layout_index(row[0])},{row[1]},{row[2]},{row[3]},{row[5]}}},' for row in entries]
    lines += ['};', 'struct Upper { int layout, x, y; };', 'static const struct Upper kUpper[] = {']
    lines += [f'{{{vf.layout_index(layout)},{x},{y}}},' for layout, x, y in upper]
    lines += ['};']
    (directory / 'victory_basement_fixtures.h').write_text('\n'.join(lines) + '\n')
    command = ['cc', '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror', '-Iinclude', '-Isrc/voxel',
               '-iquote', '../include', '-I' + str(directory), '-D_GNU_SOURCE', '-DPORT_LOG(...)=((void)0)',
               '-DVOXEL_HOST_FILES', f'-DB1F_LAYOUT={b1}', f'-DB2F_LAYOUT={b2}',
               f'-DVOXEL_BUILDINGS_PATH="{pack}"', f'-DVOXEL_RELIEF_PATH="{relief}"',
               str(Path(__file__).with_suffix('.c').resolve()), 'src/voxel/voxel_building.c',
               'src/voxel/voxel_relief.c', 'src/voxel/voxel_grade.c', 'src/3ds_video_decode.c',
               '-lm', '-o', str(exe)]
    subprocess.run(command, cwd=port, check=True)
    subprocess.run([str(exe)], cwd=port, check=True)
