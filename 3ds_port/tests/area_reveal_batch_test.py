"""Check area-reveal guards and preserve original scripts outside the 3DS port."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
patch = root / 'patches/pokeemerald/0129-area-reveal-batch.patch'
names = ('PetalburgCity', 'SlateportCity')

def cpp(text):
    return subprocess.check_output(['cpp', '-w', '-P', '-x', 'c', '-'], input=text.encode())

with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    for name in names:
        rel = Path('data/maps') / name / 'scripts.inc'
        target = folder / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text((root / 'build/production' / rel).read_text())
    subprocess.run(['git', 'apply', '-R', str(patch)], cwd=folder, check=True)
    before = {n: (folder / 'data/maps' / n / 'scripts.inc').read_text() for n in names}
    subprocess.run(['git', 'apply', '--check', str(patch)], cwd=folder, check=True)
    subprocess.run(['git', 'apply', str(patch)], cwd=folder, check=True)
    for name in names:
        after = (folder / 'data/maps' / name / 'scripts.inc').read_text()
        assert cpp(before[name]) == cpp(after), name
        arrival = after.split(name + '_CameraArrival::', 1)[1].split('#endif', 1)[0]
        for a, b in zip(('lockall', 'camera_scene', 'camera_return', 'camera_end'),
                        ('camera_scene', 'camera_return', 'camera_end', 'releaseall')):
            assert arrival.index(a) < arrival.index(b), name
        assert 'setvar VAR_TEMP_7, 0' in arrival
        assert 'call_if_unset FLAG_VISITED_' in after
print('PASS 3DS reveal guards, original GBA scripts, and camera return ordering')
