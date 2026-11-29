"""Revised shots preserve vanilla scripts, story commands and Wallace's text."""
from pathlib import Path
import re,subprocess,tempfile
root=Path(__file__).resolve().parents[2]
paths=['data/maps/CaveOfOrigin_B1F/scripts.inc','data/maps/GraniteCave_StevensRoom/scripts.inc','data/maps/RustboroCity_Gym/scripts.inc','data/maps/Route120/scripts.inc']
def cpp(s,port):return subprocess.check_output(['cpp','-P','-x','c']+(['-DPORT_BRIDGE'] if port else [])+['-'],input=s.encode()).decode()
def story(s):return [x.strip() for x in s.splitlines() if x.strip() and not x.strip().startswith(('camera_','waitcamera','@'))]
def text(s,label):
 m=re.search(r'^'+re.escape(label)+r':\n((?:\s*\.string .*\n)+)',s,re.M);assert m,label
 return ''.join(re.findall(r'\.string "(.*)"',m.group(1)))
with tempfile.TemporaryDirectory() as tmp:
 t=Path(tmp)
 for rel in paths:
  p=t/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_text((root/'build/upstream'/rel).read_text())
 for patch in ['0115-camera-conversation-rhythm.patch','0117-wallace-lens-scene.patch']:
  args=['git','apply']+['--include='+p for p in paths]+[str(root/'patches/pokeemerald'/patch)]
  subprocess.run(args,cwd=t,check=True)
 before={p:(t/p).read_text() for p in paths}
 for patch in ['0118-wallace-midpoint.patch','0119-conversation-focus-pass.patch']:
  f=str(root/'patches/pokeemerald'/patch);subprocess.run(['git','apply','--check',f],cwd=t,check=True);subprocess.run(['git','apply',f],cwd=t,check=True)
 for p in paths:
  after=(t/p).read_text();assert cpp(before[p],False)==cpp(after,False),p
  if p==paths[0]:
   assert text(after,'CaveOfOrigin_B1F_Text_CameraIntroduction')[:-1]+r'\p'+text(after,'CaveOfOrigin_B1F_Text_CameraLegend') == text(before[p],'CaveOfOrigin_B1F_Text_WallaceStory')
   # The original text remains for GBA; only the 3DS path uses two text labels.
   before_story=story(cpp(before[p],True));after_story=story(cpp(after,True))
   a=after_story.index('msgbox CaveOfOrigin_B1F_Text_CameraIntroduction, MSGBOX_DEFAULT');b=after_story.index('msgbox CaveOfOrigin_B1F_Text_CameraLegend, MSGBOX_DEFAULT');assert b==a+1
   after_story[a:b+1]=['msgbox CaveOfOrigin_B1F_Text_WallaceStory, MSGBOX_DEFAULT']
   a=after_story.index('CaveOfOrigin_B1F_Text_CameraIntroduction:');b=after_story.index('CaveOfOrigin_B1F_Text_WhereIsRayquaza:');del after_story[a:b]
   assert before_story==after_story
  else:assert story(cpp(before[p],True))==story(cpp(after,True)),p
print('PASS revised dialogue: exact Wallace text, original flow, all choices, and unchanged vanilla scripts')
