"""Check first-arrival guards and unchanged original map scripts."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
patch = root / 'patches/pokeemerald/0138-woods-pyre-arrivals.patch'
names = ('PetalburgWoods', 'MtPyre_Exterior')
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
    for name, flag, story in zip(names, ('FLAG_UNUSED_0x025', 'FLAG_UNUSED_0x026'), ('FLAG_RECOVERED_DEVON_GOODS', 'FLAG_RECEIVED_RED_OR_BLUE_ORB')):
        after = (folder / 'data/maps' / name / 'scripts.inc').read_bytes()
        assert cpp(before[name]) == cpp(after), name
        s = after.decode()
        assert 'call_if_unset ' + story in s and 'goto_if_set ' + flag in s
        scene = s.split(name + '_CameraArrival::', 1)[1].split('#endif', 1)[0]
        assert scene.index('setflag ' + flag) < scene.index('camera_scene')
        assert scene.index('lockall') < scene.index('camera_scene') < scene.index('camera_return') < scene.index('camera_end') < scene.index('releaseall')
print('PASS woods and Pyre one-time and story guards, original scripts and camera return ordering')
