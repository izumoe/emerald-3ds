"""The crisis and aftermath dialogues preserve both leader orders."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
rel = Path('data/maps/SootopolisCity/scripts.inc')
patch = root / 'patches/pokeemerald/0141-sootopolis-leader-aftermath.patch'
with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    target = folder / rel
    target.parent.mkdir(parents=True)
    target.write_bytes((root / 'build/production' / rel).read_bytes())
    subprocess.run(['git', 'apply', '-R', str(patch)], cwd=folder, check=True)
    before = target.read_bytes()
    subprocess.run(['git', 'apply', '--check', str(patch)], cwd=folder, check=True)
    subprocess.run(['git', 'apply', str(patch)], cwd=folder, check=True)
    after = target.read_bytes()
    def cpp(data):
        return subprocess.check_output(['cpp', '-w', '-P', '-x', 'c', '-'], input=data)
    assert cpp(before) == cpp(after), 'base game event changed'
    text = after.decode()
    for name, other in [('Maxie', 'ARCHIE'), ('Archie', 'MAXIE')]:
        start = text.split(f'SootopolisCity_EventScript_{name}::', 1)[1].split('\n\tend', 1)[0]
        assert start.index('lockall') < start.index('camera_pair') < start.index('goto_if_eq')
        assert start.index('camera_return') < start.index('camera_end') < start.index('releaseall')
        after_scene = text.split(f'SootopolisCity_EventScript_{name}Rayquaza::', 1)[1].split('\n\tend', 1)[0]
        assert f'goto_if_set FLAG_MET_{other}_SOOTOPOLIS, SootopolisCity_EventScript_MaxieArchieLeave' in after_scene
        assert after_scene.index('camera_return') < after_scene.index('camera_end') < after_scene.index('releaseall')
    leave = text.split('SootopolisCity_EventScript_MaxieArchieLeave::', 1)[1].split('\n\tend', 1)[0]
    assert leave.index('camera_return') < leave.index('camera_end') < leave.index('warpsilent') < leave.index('releaseall')
print('PASS original dialogue, both leader orders and departure camera cleanup')
