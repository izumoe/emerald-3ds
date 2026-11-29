"""Both Sootopolis resolution entrances retain the original animation."""
from pathlib import Path
import subprocess, tempfile
root = Path(__file__).resolve().parents[2]
rel = Path('data/maps/SootopolisCity/scripts.inc')
patch = root / 'patches/pokeemerald/0146-sootopolis-resolution-camera.patch'
with tempfile.TemporaryDirectory() as tmp:
    target = Path(tmp) / rel; target.parent.mkdir(parents=True)
    target.write_bytes((root / 'build/production' / rel).read_bytes())
    subprocess.run(['git', 'apply', '-R', str(patch)], cwd=tmp, check=True)
    before = target.read_bytes()
    subprocess.run(['git', 'apply', '--check', str(patch)], cwd=tmp, check=True)
    subprocess.run(['git', 'apply', str(patch)], cwd=tmp, check=True)
    after = target.read_bytes()
    def cpp(data): return subprocess.check_output(['cpp', '-w', '-P', '-x', 'c', '-'], input=data)
    assert cpp(before) == cpp(after)
    text = after.decode()
    for path in ('PokeCenter', 'Dive'):
        part = text.split('SootopolisCity_EventScript_RayquazaSceneFrom' + path + '::', 1)[1].split('\n\tend', 1)[0]
        assert part.index('camera_scene') < part.index('fadescreenspeed FADE_TO_BLACK') < part.index('camera_end') < part.index('special Script_DoRayquazaScene')
        assert part.index('special Script_DoRayquazaScene') < part.index('clearflag FLAG_LEGENDARIES_IN_SOOTOPOLIS') < part.index('warpwhitefade')
print('PASS original resolution preserved and camera released before animation')
