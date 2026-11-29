"""Route 128 camera cues must preserve the original crisis event."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
rel = Path('data/maps/Route128/scripts.inc')
patch = root / 'patches/pokeemerald/0142-route128-crisis-camera.patch'
with tempfile.TemporaryDirectory() as tmp:
    target = Path(tmp) / rel
    target.parent.mkdir(parents=True)
    target.write_bytes((root / 'build/production' / rel).read_bytes())
    subprocess.run(['git', 'apply', '-R', str(patch)], cwd=tmp, check=True)
    before = target.read_bytes()
    subprocess.run(['git', 'apply', '--check', str(patch)], cwd=tmp, check=True)
    subprocess.run(['git', 'apply', str(patch)], cwd=tmp, check=True)
    after = target.read_bytes()
    cpp = lambda data: subprocess.check_output(['cpp', '-w', '-P', '-x', 'c', '-'], input=data)
    assert cpp(before) == cpp(after), 'base game event changed'
    scene = after.decode().split('Route128_EventScript_KyogreAwakenedScene::', 1)[1].split('\n\tend', 1)[0]
    assert scene.index('lockall') < scene.index('camera_pair')
    assert scene.index('camera_return') < scene.index('camera_end') < scene.index('setvar VAR_ROUTE128_STATE, 2') < scene.index('releaseall')
    assert scene.index('removeobject LOCALID_ROUTE128_STEVEN') < scene.index('camera_return')
print('PASS original crisis event preserved and camera returns before release')
