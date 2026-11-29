"""Build the reviewed crossing and exercise real terrain/deck lookups."""
from pathlib import Path
import importlib.util
import json
import subprocess
import tempfile

root=Path(__file__).resolve().parents[2]
game=root/'build/production'
port=game/'3ds_port'
path=root/'3ds_port/experiments/victory_road_manual_pass/build_physical.py'
spec=importlib.util.spec_from_file_location('victory_physical',path)
module=importlib.util.module_from_spec(spec)
import sys
sys.path.insert(0,str(path.parent))
spec.loader.exec_module(module)
entries=json.loads((game/'data/layouts/layouts.json').read_text())['layouts']
lid=next(i+1 for i,e in enumerate(entries) if e['id']==module.LAYOUT)
with tempfile.TemporaryDirectory() as tmp:
    tmp=Path(tmp); pack=tmp/'study.bin';relief=tmp/'relief.bin';exe=tmp/'test'
    module.build(pack,relief)
    cmd=['cc','-std=c99','-O2','-Wall','-Wextra','-Werror','-Iinclude','-Isrc/voxel',
         '-iquote','../include','-D_GNU_SOURCE','-DPORT_LOG(...)=((void)0)',
         '-DVOXEL_HOST_FILES',f'-DVICTORY_LAYOUT={lid}',f'-DVOXEL_BUILDINGS_PATH="{pack}"',
         f'-DVOXEL_RELIEF_PATH="{relief}"',str(Path(__file__).with_suffix('.c').resolve()),
         'src/voxel/voxel_building.c','src/voxel/voxel_relief.c','src/voxel/voxel_grade.c',
         'src/3ds_video_decode.c','-lm','-o',str(exe)]
    subprocess.run(cmd,cwd=port,check=True)
    subprocess.run([str(exe)],cwd=port,check=True)
