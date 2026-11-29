"""Wallace's camera cues preserve every original story command and choice."""
from pathlib import Path
import re, subprocess, tempfile
root=Path(__file__).resolve().parents[2]
rel='data/maps/CaveOfOrigin_B1F/scripts.inc'
def cpp(s,port):
 return subprocess.check_output(['cpp','-P','-x','c']+(['-DPORT_BRIDGE'] if port else [])+['-'],input=s.encode()).decode()
def story(s):
 return [x.strip() for x in s.splitlines() if x.strip() and not x.strip().startswith(('camera_','waitcamera','@'))]
with tempfile.TemporaryDirectory() as tmp:
 p=Path(tmp)/rel;p.parent.mkdir(parents=True);p.write_text((root/'build/upstream'/rel).read_text())
 subprocess.run(['git','apply','--include='+rel,str(root/'patches/pokeemerald/0115-camera-conversation-rhythm.patch')],cwd=tmp,check=True)
 before=p.read_text();patch=root/'patches/pokeemerald/0117-wallace-lens-scene.patch'
 subprocess.run(['git','apply','--check',str(patch)],cwd=tmp,check=True)
 subprocess.run(['git','apply',str(patch)],cwd=tmp,check=True)
 after=p.read_text()
 assert cpp(before,False)==cpp(after,False)
 assert story(cpp(before,True))==story(cpp(after,True))
 assert after.index('camera_dolly_zoom TRUE')<after.index('CaveOfOrigin_B1F_Text_WallaceStory')
 assert after.index('camera_focus LOCALID_PLAYER, 120')<after.index('message CaveOfOrigin_B1F_Text_WhereIsRayquaza')
 assert after.count('camera_focus LOCALID_CAVE_OF_ORIGIN_WALLACE, 60')==4
 assert after.index('camera_return 60')<after.index('setflag FLAG_WALLACE_GOES_TO_SKY_PILLAR')
print('PASS Wallace lens scene: vanilla and story flow unchanged; all choice branches and camera return intact')
