"""Verify every dialogue split, original story command and branch scratch value."""
from pathlib import Path
import json,re,subprocess,tempfile
root=Path(__file__).resolve().parents[2]; manifest=json.loads((root/'3ds_port/tests/story_dialogue_beats_manifest.json').read_text());assert len(manifest)==27
patches=['0122-story-dialogue-beats.patch','0123-gym-dialogue-beats.patch','0124-major-dialogue-beats.patch','0125-early-dialogue-beats.patch','0126-choice-dialogue-beats.patch','0127-wattson-wall-framing.patch']
def cpp(s,port):return subprocess.check_output(['cpp','-w','-P','-x','c']+(['-DPORT_BRIDGE'] if port else [])+['-'],input=s.encode()).decode()
def text(s,label):
 m=re.search(r'^'+re.escape(label)+r':\n((?:\s*\.string .*\n)+)',s,re.M);assert m,label
 return ''.join(re.findall(r'\.string "(.*)"',m.group(1)))
def actions(s):return [l.strip() for l in s.splitlines() if l.strip() and not l.strip().startswith(('camera_','waitcamera','@'))]
with tempfile.TemporaryDirectory() as tmp:
 t=Path(tmp)
 for c in manifest:
  rel='data/maps/'+c['map']+'/scripts.inc';p=t/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_text((root/'build/production'/rel).read_text())
 for patch in reversed(patches):subprocess.run(['git','apply','-R',str(root/'patches/pokeemerald'/patch)],cwd=t,check=True)
 before={c['map']:(t/'data/maps'/c['map']/'scripts.inc').read_text() for c in manifest}
 for patch in patches:
  f=root/'patches/pokeemerald'/patch;subprocess.run(['git','apply','--check',str(f)],cwd=t,check=True);subprocess.run(['git','apply',str(f)],cwd=t,check=True)
 for name in dict.fromkeys(c['map'] for c in manifest):
  cases=[c for c in manifest if c['map']==name];b=before[name];after=(t/'data/maps'/name/'scripts.inc').read_text()
  assert cpp(b,False)==cpp(after,False),name
  normalized=after
  for c in cases:
   label=c['label'];assert text(after,label+'_CameraSetup')[:-1]+r'\p'+text(after,label+'_CameraTurn')==text(b,label),(name,label)
   normalized=re.sub(r'\n#ifdef PORT_BRIDGE\n'+re.escape(label)+r'_CameraSetup:\n.*?\n#endif\n','\n',normalized,flags=re.S)
  rows=actions(cpp(normalized,True));target=actions(cpp(b,True))
  for c in cases:
   label=c['label'];first='msgbox '+label+'_CameraSetup, MSGBOX_DEFAULT';i=rows.index(first)
   if 'trainer' not in c:
    second='msgbox '+label+'_CameraTurn, '+c.get('message_type','MSGBOX_DEFAULT');j=rows.index(second,i);middle=rows[i+1:j]
    allowed=['copyvar VAR_0x8008, VAR_TEMP_6','setvar VAR_0x8004, LOCALID_SEAFLOOR_CAVERN_ARCHIE','setvar VAR_0x8005, LOCALID_SEAFLOOR_CAVERN_MAXIE','setvar VAR_0x8006, LOCALID_SEAFLOOR_CAVERN_GRUNT_1','setvar VAR_0x8007, LOCALID_SEAFLOOR_CAVERN_GRUNT_2']
    assert all(x in allowed for x in middle),(name,middle)
    if name=='VictoryRoad_1F':assert middle==allowed[:1]
    if name=='SeafloorCavern_Room9':assert middle==allowed[1:]
    rows[i:j+1]=['msgbox '+label+', '+c.get('message_type','MSGBOX_DEFAULT')]
   else:
    del rows[i];rows=[x.replace(label+'_CameraTurn',label) for x in rows]
    assert after.index('goto_if_defeated '+c['trainer']) < after.index(first) < after.index(c['gate']+':'),name
  assert rows==target,name
print('PASS 27 story beats: exact dialogue, original game actions, GBA paths, trainer gates and scratch restoration')
