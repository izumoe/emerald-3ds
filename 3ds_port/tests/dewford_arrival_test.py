"""Check the first-letter-journey reveal preserves Briney's original scripts."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
rel = Path('data/maps/Route104/scripts.inc')
patch = root / 'patches/pokeemerald/0135-dewford-arrival.patch'
with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    source = folder / rel
    source.parent.mkdir(parents=True)
    source.write_bytes((root / 'build/production' / rel).read_bytes())
    subprocess.run(['git', 'apply', '-R', str(patch)], cwd=folder, check=True)
    before = source.read_bytes()
    subprocess.run(['git', 'apply', '--check', str(patch)], cwd=folder, check=True)
    subprocess.run(['git', 'apply', str(patch)], cwd=folder, check=True)
    after = source.read_bytes()
    def cpp(s):
        return subprocess.check_output(['cpp', '-w', '-P', '-x', 'c', '-'], input=s)
    assert cpp(before) == cpp(after)
    text = after.decode()
    first = text.split('Route104_EventScript_DeliverLetterReminder::', 1)[1].split('Route104_EventScript_LandedInDewford::', 1)[0]
    later = text.split('Route104_EventScript_LandedInDewford::', 1)[1].split('Route104_Movement_', 1)[0]
    assert 'call_if_unset FLAG_UNUSED_0x023, Route104_CameraDewfordReveal' in first
    assert 'Route104_CameraDewfordReveal' not in later
    reveal = text.split('Route104_CameraDewfordReveal::', 1)[1].split('#endif', 1)[0]
    assert reveal.index('setflag FLAG_UNUSED_0x023') < reveal.index('camera_view') < reveal.index('return')
    assert 'camera_scene' not in reveal.split('@ The original landing scene owns camera_scene and its skip state.\n', 1)[1]
print('PASS Dewford first-letter branch, original scripts and shared skip state')
