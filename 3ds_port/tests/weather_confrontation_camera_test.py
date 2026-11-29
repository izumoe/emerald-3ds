"""The confrontation camera must preserve both original story branches."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
rel = Path('data/maps/SootopolisCity/scripts.inc')
patch = root / 'patches/pokeemerald/0140-sootopolis-weather-confrontation.patch'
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
    for path in ('PokeCenter', 'Dive'):
        part = text.split('SootopolisCity_EventScript_LegendariesSceneFrom' + path + '::', 1)[1].split('\n\tend', 1)[0]
        assert part.index('special Script_DoRayquazaScene') < part.index('camera_scene')
        assert part.index('camera_scene') < part.index('camera_anchor 31, 44') < part.index('camera_return') < part.index('camera_end')
        assert part.index('camera_end') < part.index('setvar VAR_SOOTOPOLIS_CITY_STATE, 2') < part.index('releaseall')
print('PASS both confrontation branches retain original story and return the camera')
