"""Check first-visit guards and preserve scripts without the 3DS bridge."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
patch = root / 'patches/pokeemerald/0132-meteor-chimney-arrivals.patch'
names = ('MeteorFalls_1F_1R', 'MtChimney')
with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    for name in names:
        rel = Path('data/maps') / name / 'scripts.inc'
        target = folder / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((root / 'build/production' / rel).read_bytes())
    subprocess.run(['git', 'apply', '-R', str(patch)], cwd=folder, check=True)
    before = {n: (folder / 'data/maps' / n / 'scripts.inc').read_bytes() for n in names}
    subprocess.run(['git', 'apply', '--check', str(patch)], cwd=folder, check=True)
    subprocess.run(['git', 'apply', str(patch)], cwd=folder, check=True)
    def cpp(s):
        return subprocess.check_output(['cpp', '-w', '-P', '-x', 'c', '-'], input=s)
    for name, flag in zip(names, ('FLAG_UNUSED_0x020', 'FLAG_UNUSED_0x021')):
        after = (folder / 'data/maps' / name / 'scripts.inc').read_bytes()
        assert cpp(before[name]) == cpp(after), name
        s = after.decode()
        assert 'goto_if_set ' + flag in s
        arrival = s.split(name + '_CameraArrival::', 1)[1].split('#endif', 1)[0]
        assert arrival.index('setflag ' + flag) < arrival.index('camera_scene')
        assert arrival.index('lockall') < arrival.index('camera_scene') < arrival.index('camera_return') < arrival.index('camera_end') < arrival.index('releaseall')
    assert 'call_if_eq VAR_METEOR_FALLS_STATE, 0' in (folder / 'data/maps/MeteorFalls_1F_1R/scripts.inc').read_text()
    assert 'call_if_unset FLAG_DEFEATED_EVIL_TEAM_MT_CHIMNEY' in (folder / 'data/maps/MtChimney/scripts.inc').read_text()
print('PASS first-visit and story guards, original scripts and camera return ordering')
