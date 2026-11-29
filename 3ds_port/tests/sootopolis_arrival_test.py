"""Check the optional port reveal cannot replace the crisis event."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
rel = Path('data/maps/SootopolisCity/scripts.inc')
patch = root / 'patches/pokeemerald/0133-sootopolis-arrival.patch'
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
    assert text.index('call_if_unset FLAG_VISITED_SOOTOPOLIS_CITY') < text.index('setflag FLAG_VISITED_SOOTOPOLIS_CITY')
    arm = text.split('SootopolisCity_CameraArm:', 1)[1].split('SootopolisCity_CameraArmDone:', 1)[0]
    for guard in ('VAR_SOOTOPOLIS_CITY_STATE, 0', 'VAR_SKY_PILLAR_STATE, 0', 'FLAG_KYOGRE_ESCAPED_SEAFLOOR_CAVERN'):
        assert guard in arm
    scene = text.split('SootopolisCity_CameraArrival::', 1)[1].split('#endif', 1)[0]
    assert scene.index('lockall') < scene.index('camera_scene') < scene.index('camera_return') < scene.index('camera_end') < scene.index('releaseall')
print('PASS Sootopolis first-visit and crisis guards, original scripts and camera return ordering')
