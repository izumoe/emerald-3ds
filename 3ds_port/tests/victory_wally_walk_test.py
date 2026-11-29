"""Build Wally's real deck and exercise both actor elevations in C."""

from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[2]
game = root if (root / 'data/layouts/layouts.json').exists() else root / 'build/production'
port = game / '3ds_port'
sys.path.insert(0, str(port / 'scripts'))
import gen_voxel_buildings as gen
import voxel_relief_fixes as vf
import voxel_victory_bridge as bridge
import voxel_victory_1f as crossings

with tempfile.TemporaryDirectory(prefix='victory-wally-') as directory:
    directory = Path(directory)
    pack, relief, exe = (directory / name for name in ('buildings.bin', 'relief.bin', 'walk-test'))
    models = crossings.build_models()
    assert all(not bridge.validate_model(model) for model in models)
    gen.export(models, str(pack))
    data = vf.parse((port / 'romfs/voxel/relief.bin').read_bytes())
    lid = vf.layout_index(crossings.LAYOUT)
    patch, _ = crossings.reviewed_crossings()
    cells, cuts, depths = data['layouts'][lid]['cells'], data['cuts'], data['depths']
    applied = all(cells.get(tuple(q['cell'])) == q['after']
                  and depths.get((lid, *q['cell'])) == q['after_depth'] for q in patch['cells']) \
        and all(cuts.get((lid, *q['cell'])) == q['after'] for q in patch['cuts'])
    if not applied:
        assert crossings.apply_relief(data)
    relief.write_bytes(vf.pack(data))
    cmd = ['cc', '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror', '-Iinclude', '-Isrc/voxel',
           '-iquote', '../include', '-D_GNU_SOURCE', '-DPORT_LOG(...)=((void)0)',
           '-DVOXEL_HOST_FILES', f'-DVICTORY_LAYOUT={lid}', f'-DVOXEL_BUILDINGS_PATH="{pack}"',
           f'-DVOXEL_RELIEF_PATH="{relief}"', str(Path(__file__).with_suffix('.c').resolve()),
           'src/voxel/voxel_building.c', 'src/voxel/voxel_relief.c', 'src/voxel/voxel_grade.c',
           'src/3ds_video_decode.c', '-lm', '-o', str(exe)]
    subprocess.run(cmd, cwd=port, check=True)
    subprocess.run([str(exe)], cwd=port, check=True)
