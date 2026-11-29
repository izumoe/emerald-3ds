"""Check the two isolated studies; does not claim gameplay validation."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[2]
game = root / 'build/production'
port = game / '3ds_port'
here = root / '3ds_port/experiments/victory_road_manual_pass'
sys.path[:0] = [str(port / 'scripts'), str(root / '3ds_port/scripts')]
import voxel_cave_elevation as ce
import voxel_engine_view as ev
import voxel_relief_fixes as vf

entries = json.loads((game / 'data/layouts/layouts.json').read_text())['layouts']
before = vf.parse((port / 'romfs/voxel/relief.bin').read_bytes())
directions = ((1, 0, (4, 9, 14, 19, 24), (0, 5, 10, 15, 20)),
              (-1, 0, (0, 5, 10, 15, 20), (4, 9, 14, 19, 24)),
              (0, 1, (20, 21, 22, 23, 24), (0, 1, 2, 3, 4)),
              (0, -1, (0, 1, 2, 3, 4), (20, 21, 22, 23, 24)))

spec = importlib.util.spec_from_file_location('manual_build', here / 'build_preview.py')
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)
try:
    builder.check_outputs(port / 'romfs/voxel/buildings.bin', Path('/tmp/study-relief.bin'))
except ValueError:
    pass
else:
    raise AssertionError('study builder must refuse to replace the game pack')

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    for case, shared in (('entrance', (14, 16)), ('basement', (25, 26)),
                         ('basement-one-tile', (25, 26))):
        patch = json.loads((here / (case + '.json')).read_text())
        layout = patch['layout']
        lid = next(i + 1 for i, entry in enumerate(entries) if entry['id'] == layout)
        cave = ce.layout_from_game(game, layout, ce.read_profile(ce.DEFAULT_PROFILE))
        pack, relief, exe = (tmp / (case + suffix) for suffix in ('.pack', '.relief', '.test'))
        subprocess.run([sys.executable, str(here / 'build_preview.py'), case,
                        '--pack', str(pack), '--relief', str(relief)],
                       cwd=root, check=True, stdout=subprocess.DEVNULL)
        trial = vf.parse(relief.read_bytes())
        assert {i: v for i, v in before['layouts'].items() if i != lid} == \
               {i: v for i, v in trial['layouts'].items() if i != lid}
        assert {k: v for k, v in before['cuts'].items() if k[0] != lid} == \
               {k: v for k, v in trial['cuts'].items() if k[0] != lid}
        assert before['variants'] == trial['variants'] and before['edges'] == trial['edges']
        cells = trial['layouts'][lid]['cells']
        changed = {tuple(map(int, key.split(','))) for key in patch['cells']}
        old = before['layouts'][lid]['cells']
        assert {p for p in set(old) | set(cells) if old.get(p) != cells.get(p)} <= changed
        for p in changed:
            for dx, dy, edge, other in directions:
                q = p[0] + dx, p[1] + dy
                if (not cave.contains(q) or cave.tile(p) in cave.profile['bridge']
                        or cave.tile(q) in cave.profile['bridge']):
                    continue
                a, b = cells.get(p, [0] * 25), cells.get(q, [0] * 25)
                assert [a[i] for i in edge] == [b[i] for i in other], (case, p, q)
        x, y, width, height = patch['model_rect']
        for cy in range(y, y + height):
            for cx in range(x, x + width):
                assert (cx, cy) not in cells and (lid, cx, cy) not in trial['cuts']
        # The exported mesh and runtime deck table must agree on its height.
        buildings = ev.Buildings(str(pack))
        _, triangles = buildings.model_tris(buildings.placements[0][1])
        heights = {round(v[1], 4) for tri in triangles for v in tri}
        assert patch['physical_height_px'] / 16 in heights, (case, heights)
        assert (patch['physical_height_px'] - 2) / 16 in heights, (case, heights)
        if case == 'basement':
            assert patch['physical_height_px'] == 32
            assert -0.25 in heights, 'ground backing must sit below the main floor'
            for cx in range(19, 23):
                for cy in range(8, 10):
                    assert cells[(cx, cy)] == [32] * 25, (cx, cy)
            for cx in (21, 32):
                assert cells[(cx, 10)][:5] == [32] * 5
                assert cells[(cx, 10)][20:] == [16] * 5
                assert cells[(cx, 11)][:5] == [16] * 5
                assert cells[(cx, 11)][20:] == [0] * 5
        command = ['cc', '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror',
                   '-Iinclude', '-Isrc/voxel', '-iquote', '../include', '-D_GNU_SOURCE',
                   '-DPORT_LOG(...)=((void)0)', '-DVOXEL_HOST_FILES',
                   f'-DVICTORY_LAYOUT={lid}', f'-DSPAN_X={x}', f'-DSPAN_Y={y}',
                   f'-DSPAN_W={width}', f'-DVICTORY_DECK_PX={patch["physical_height_px"]}',
                   f'-DSHARED_MIN={shared[0]}',
                   f'-DSHARED_MAX={shared[1]}', f'-DVOXEL_BUILDINGS_PATH="{pack}"',
                   str(Path(__file__).with_name('victory_manual_deck_test.c').resolve()),
                   'src/voxel/voxel_building.c', 'src/voxel/voxel_grade.c',
                   'src/3ds_video_decode.c', '-lm', '-o', str(exe)]
        subprocess.run(command, cwd=port, check=True)
        subprocess.run([str(exe)], cwd=port, check=True)
        print(f'PASS {case}: isolated pack, terrain joins and unchanged surroundings')
