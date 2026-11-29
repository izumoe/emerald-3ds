"""Verify port-only arrival guards and unmodified original scripts."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
patch = root / 'patches/pokeemerald/0136-fortree-lilycove-arrivals.patch'
names = ('FortreeCity', 'LilycoveCity')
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
    for name in names:
        after = (folder / 'data/maps' / name / 'scripts.inc').read_bytes()
        assert cpp(before[name]) == cpp(after), name
        text = after.decode()
        assert text.index('call_if_unset FLAG_VISITED_') < text.index('setflag FLAG_VISITED_')
        arrival = text.split(name + '_CameraArrival::', 1)[1].split('#endif', 1)[0]
        assert arrival.index('lockall') < arrival.index('camera_scene') < arrival.index('camera_return') < arrival.index('camera_end') < arrival.index('releaseall')
print('PASS first-visit guards, original scripts and camera return ordering')
