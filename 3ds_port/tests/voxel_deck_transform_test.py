"""Export both deck-record forms and exercise the real runtime lookup."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[2]
game = root / 'build/production'
port = game / '3ds_port'
sys.path.insert(0, str(port / 'scripts'))
import gen_voxel_buildings as gen

layout = 'LAYOUT_VICTORY_ROAD_B1F'
entries = json.loads((game / 'data/layouts/layouts.json').read_text())['layouts']
lid = next(i + 1 for i, entry in enumerate(entries) if entry['id'] == layout)
with tempfile.TemporaryDirectory() as temp:
    temp = Path(temp)
    pack, exe = temp / 'decks.bin', temp / 'deck-test'
    gen.voxel_bridge.deck_table = lambda: [(layout, 25, 8, 32, 32, 4, 1),
                                           (layout, 26, 8, 16, 32, 0)]
    gen.voxel_fortree.deck_table = lambda: []
    gen.specs.mossdeep_gym_decks = lambda: []
    gen.export([], str(pack))
    command = ['cc', '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror',
               '-Iinclude', '-Isrc/voxel', '-iquote', '../include', '-D_GNU_SOURCE',
               '-DPORT_LOG(...)=((void)0)', '-DVOXEL_HOST_FILES',
               f'-DVICTORY_LAYOUT={lid}', f'-DVOXEL_BUILDINGS_PATH="{pack}"',
               str(Path(__file__).with_suffix('.c').resolve()), 'src/voxel/voxel_building.c',
               'src/voxel/voxel_grade.c', 'src/3ds_video_decode.c', '-lm', '-o', str(exe)]
    subprocess.run(command, cwd=port, check=True)
    subprocess.run([str(exe)], cwd=port, check=True)
