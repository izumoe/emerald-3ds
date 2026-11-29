"""Verify first-League reveal guards and unchanged original scripts."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
rel = Path('data/maps/EverGrandeCity/scripts.inc')
patch = root / 'patches/pokeemerald/0134-ever-grande-league-arrival.patch'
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
    assert 'call_if_unset FLAG_SYS_GAME_CLEAR' in text
    assert 'goto_if_set FLAG_UNUSED_0x022' in text
    scene = text.split('EverGrandeCity_CameraArrival::', 1)[1].split('#endif', 1)[0]
    assert scene.index('setflag FLAG_UNUSED_0x022') < scene.index('camera_scene')
    assert scene.index('lockall') < scene.index('camera_scene') < scene.index('camera_return') < scene.index('camera_end') < scene.index('releaseall')
print('PASS League one-time and story guards, original scripts, and camera return ordering')
