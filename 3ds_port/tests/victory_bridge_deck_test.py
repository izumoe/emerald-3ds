"""Build the isolated Victory Road span and check its actual runtime deck table."""
import json
import os
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[2]
game = root / 'build/production'
port = game / '3ds_port'
if not (game / 'data/layouts/layouts.json').exists():
    raise SystemExit('a prepared build/production game tree is required')
layout = next(i + 1 for i, e in enumerate(json.loads(
    (game / 'data/layouts/layouts.json').read_text())['layouts'])
              if e['id'] == 'LAYOUT_VICTORY_ROAD_1F')
prototype = root / '3ds_port/experiments/victory_road_levels/build_bridge_prototype.py'
test_source = Path(__file__).with_suffix('.c').resolve()
with tempfile.TemporaryDirectory() as d:
    pack, relief, exe = (Path(d) / n for n in ('bridge.bin', 'relief.bin', 'test'))
    subprocess.run([sys.executable, str(prototype), '--pack', str(pack), '--relief', str(relief)],
                   cwd=root, check=True, stdout=subprocess.DEVNULL)
    sys.path.insert(0, str(port / 'scripts'))
    import voxel_relief_fixes as fixes
    import voxel_building as vb
    import voxel_engine_view as view
    expected = view.Buildings(str(pack))
    previous = os.environ.get('VOXEL_BUILDINGS')
    try:
        os.environ['VOXEL_BUILDINGS'] = str(pack)
        assert view.Buildings().placements == expected.placements
    finally:
        if previous is None:
            os.environ.pop('VOXEL_BUILDINGS', None)
        else:
            os.environ['VOXEL_BUILDINGS'] = previous
    spec = importlib.util.spec_from_file_location('bridge_prototype', prototype)
    bridge_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bridge_module)
    mesh = vb.Mesh()
    bridge_module.PlankDeck().emit(mesh)
    tags = [tag for _, _, tag in mesh.tris]
    assert len(mesh.tris) == 42 and tags.count('deck.top') == 32 and tags.count('deck.underside') == 2
    assert all(tags.count('deck.' + face) == 2 for face in ('north', 'south', 'west', 'east'))
    top = {(p[0], p[2] - p[1]) for tri, _, tag in mesh.tris if tag == 'deck.top' for p in tri}
    bottom = {(p[0], p[2] - p[1]) for tri, _, tag in mesh.tris if tag == 'deck.underside' for p in tri}
    assert bottom <= top, 'underface must not change the 45-degree silhouette'
    old = fixes.parse((port / 'romfs/voxel/relief.bin').read_bytes())
    trial = fixes.parse(relief.read_bytes())
    for y in range(34, 36):
        for x in range(12, 20):
            assert (x, y) not in trial['layouts'][layout]['cells'], (x, y, 'double lift')
            assert (layout, x, y) not in trial['cuts'], (x, y, 'terrain cut')
    assert {k: v for k, v in old['layouts'].items() if k != layout} == \
           {k: v for k, v in trial['layouts'].items() if k != layout}
    assert {k: v for k, v in old['cuts'].items() if k[0] != layout} == \
           {k: v for k, v in trial['cuts'].items() if k[0] != layout}
    assert old['variants'] == trial['variants'] and old['edges'] == trial['edges']
    cmd = ['cc', '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror',
           '-Iinclude', '-Isrc/voxel', '-iquote', '../include', '-D_GNU_SOURCE',
           '-DPORT_LOG(...)=((void)0)', '-DVOXEL_HOST_FILES', f'-DVICTORY_LAYOUT={layout}',
           f'-DVOXEL_BUILDINGS_PATH="{pack}"', str(test_source),
           'src/voxel/voxel_building.c', 'src/voxel/voxel_grade.c',
           'src/3ds_video_decode.c', '-lm', '-o', str(exe)]
    subprocess.run(cmd, cwd=port, check=True)
    subprocess.run([str(exe)], cwd=port, check=True)
    print('PASS prototype mesh, relief and host override: closed faces, matching projection, no double lift; other layouts unchanged')
