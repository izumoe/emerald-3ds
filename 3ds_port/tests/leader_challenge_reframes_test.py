"""Both directed challenge introductions preserve text and trainer outcomes."""
from pathlib import Path
import re,subprocess,tempfile
root=Path(__file__).resolve().parents[2]
paths=['data/maps/DewfordTown_Gym/scripts.inc','data/maps/EverGrandeCity_GlaciasRoom/scripts.inc']
def cpp(s,port):return subprocess.check_output(['cpp','-w','-P','-x','c']+(['-DPORT_BRIDGE'] if port else [])+['-'],input=s.encode()).decode()
def text(s,label):
 m=re.search(r'^'+re.escape(label)+r':\n((?:\s*\.string .*\n)+)',s,re.M);assert m,label
 return ''.join(re.findall(r'\.string "(.*)"',m.group(1)))
with tempfile.TemporaryDirectory() as tmp:
 t=Path(tmp)
 for rel in paths:
  p=t/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_text((root/'build/upstream'/rel).read_text())
 for patch in ['0115-camera-conversation-rhythm.patch','0120-story-camera-direction.patch']:
  f=root/'patches/pokeemerald'/patch;subprocess.run(['git','apply']+['--include='+p for p in paths]+[str(f)],cwd=t,check=True)
 before={p:(t/p).read_text() for p in paths};f=root/'patches/pokeemerald/0121-leader-challenge-reframes.patch'
 subprocess.run(['git','apply','--check',str(f)],cwd=t,check=True);subprocess.run(['git','apply',str(f)],cwd=t,check=True)
 for rel in paths:
  after=(t/rel).read_text();assert cpp(before[rel],False)==cpp(after,False),rel
  prefix='DewfordTown_Gym' if 'Dewford' in rel else 'EverGrandeCity_GlaciasRoom'
  orig=prefix+('_Text_BrawlyIntro' if 'Dewford' in rel else '_Text_IntroSpeech')
  assert text(after,prefix+'_Text_CameraIntroduction')[:-1]+r'\p'+text(after,prefix+'_Text_CameraChallenge')==text(before[rel],orig)
  assert after.count('camera_reveal ')==before[rel].count('camera_reveal ')
  for line in ('camera_return ','camera_end','trainerbattle_no_intro TRAINER_GLACIA'):
   assert after.count(line)==before[rel].count(line),(rel,line)
  if 'Dewford' in rel:
   assert after.index('goto_if_defeated TRAINER_BRAWLY_1') < after.index('msgbox DewfordTown_Gym_Text_CameraIntroduction') < after.index('DewfordTown_Gym_CameraOriginalBrawly:')
   assert 'trainerbattle_single TRAINER_BRAWLY_1, DewfordTown_Gym_Text_CameraChallenge, DewfordTown_Gym_Text_BrawlyDefeat, DewfordTown_Gym_EventScript_BrawlyDefeated, NO_MUSIC' in after
print('PASS leader introductions: original text, GBA path, rematch gate and battle handoffs')
