"""Check the multi-map direction pass leaves story, GBA and battle cues intact."""
from pathlib import Path
import re, subprocess, tempfile
root=Path(__file__).resolve().parents[2];patch=root/'patches/pokeemerald/0120-story-camera-direction.patch'
paths=re.findall(r'^\+\+\+ b/(.+)$',patch.read_text(),re.M)
assert len(paths)==14 and len(set(paths))==14

def cpp(s,port):return subprocess.check_output(['cpp','-w','-P','-x','c']+(['-DPORT_BRIDGE'] if port else [])+['-'],input=s.encode()).decode()
def story(s):return [x.strip() for x in s.splitlines() if x.strip() and not x.strip().startswith(('camera_','waitcamera','@'))]
with tempfile.TemporaryDirectory() as tmp:
 t=Path(tmp)
 for rel in paths:
  p=t/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_text((root/'build/upstream'/rel).read_text())
 p115=root/'patches/pokeemerald/0115-camera-conversation-rhythm.patch'
 subprocess.run(['git','apply']+['--include='+rel for rel in paths]+[str(p115)],cwd=t,check=True)
 before={rel:(t/rel).read_text() for rel in paths}
 subprocess.run(['git','apply','--check',str(patch)],cwd=t,check=True)
 subprocess.run(['git','apply',str(patch)],cwd=t,check=True)
 for rel in paths:
  after=(t/rel).read_text();assert cpp(before[rel],False)==cpp(after,False),rel
  assert story(cpp(before[rel],True))==story(cpp(after,True)),rel
  for cue in ('camera_reveal ', 'camera_return ', 'camera_end'):
   assert [l.strip() for l in before[rel].splitlines() if l.strip().startswith(cue)]==[l.strip() for l in after.splitlines() if l.strip().startswith(cue)],(rel,cue)
 # Stateful scenes restore the scratch variables touched by camera macros.
 s=(t/'data/maps/SeafloorCavern_Room9/scripts.inc').read_text()
 start=s.index('camera_focus LOCALID_SEAFLOOR_CAVERN_ARCHIE');end=s.index('msgbox SeafloorCavern_Room9_Text_ArchieYouMustDisappear',start)
 for reg in range(0x8004,0x8008):assert f'setvar VAR_0x{reg:04X}' in s[start:end]
print('PASS story direction: 14 maps preserve vanilla, story actions, battle reveals and scratch restoration')
