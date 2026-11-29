"""Check first-arrival guards and unchanged original map scripts."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
patch = root / 'patches/pokeemerald/0139-seafloor-victory-arrivals.patch'
names = ('SeafloorCavern_Entrance', 'VictoryRoad_1F')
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
    for name, flag in zip(names, ('FLAG_UNUSED_0x027', 'FLAG_UNUSED_0x028')):
        after = (folder / 'data/maps' / name / 'scripts.inc').read_bytes()
        assert cpp(before[name]) == cpp(after), name
        s = after.decode()
        assert 'goto_if_set ' + flag in s
        scene = s.split(name + '_CameraArrival::', 1)[1].split('#endif', 1)[0]
        assert scene.index('setflag ' + flag) < scene.index('camera_scene')
        assert scene.index('lockall') < scene.index('camera_scene') < scene.index('camera_return') < scene.index('camera_end') < scene.index('releaseall')
    assert 'call_if_unset FLAG_KYOGRE_ESCAPED_SEAFLOOR_CAVERN' in (folder / 'data/maps/SeafloorCavern_Entrance/scripts.inc').read_text()
    assert 'call_if_eq VAR_VICTORY_ROAD_1F_STATE, 0' in (folder / 'data/maps/VictoryRoad_1F/scripts.inc').read_text()
print('PASS cave one-time and story guards, original scripts and camera return ordering')
