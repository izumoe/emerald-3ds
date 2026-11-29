"""Check arrival triggers and vanilla behavior without requiring the SDK."""
from pathlib import Path
import subprocess,tempfile
root=Path(__file__).resolve().parents[2];patch=root/'patches/pokeemerald/0128-mauville-arrival.patch'
paths=['data/maps/MauvilleCity/scripts.inc']
def cpp(s):return subprocess.check_output(['cpp','-w','-P','-x','c','-'],input=s.encode()).decode()
with tempfile.TemporaryDirectory() as tmp:
 t=Path(tmp)
 for rel in paths:
  p=t/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_text((root/'build/production'/rel).read_text())
 subprocess.run(['git','apply','-R',str(patch)],cwd=t,check=True);before={r:(t/r).read_text() for r in paths}
 subprocess.run(['git','apply','--check',str(patch)],cwd=t,check=True);subprocess.run(['git','apply',str(patch)],cwd=t,check=True)
 for rel in paths:
  after=(t/rel).read_text();assert cpp(before[rel])==cpp(after)
  name=Path(rel).parent.name;flag='FLAG_VISITED_'+('MAUVILLE_CITY' if name=='MauvilleCity' else 'FORTREE_CITY')
  assert after.index('call_if_unset '+flag)<after.index('setflag '+flag)
  block=after.split(name+'_CameraArrival::',1)[1].split('#endif',1)[0]
  assert block.index('lockall')<block.index('camera_scene')<block.index('camera_return')<block.index('camera_end')<block.index('releaseall')
  assert 'setvar VAR_TEMP_7, 0' in block and 'waitcamera' in block
print('PASS first-arrival guards, original GBA scripts, camera return and control release')
