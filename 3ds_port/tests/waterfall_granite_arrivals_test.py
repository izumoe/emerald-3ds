"""Check first-arrival integration and unchanged original map scripts."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
patch = root / 'patches/pokeemerald/0137-waterfall-granite-arrivals.patch'
names = ('EverGrandeCity', 'GraniteCave_1F')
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
    after = {}
    for name in names:
        after[name] = (folder / 'data/maps' / name / 'scripts.inc').read_bytes()
        assert cpp(before[name]) == cpp(after[name]), name
    ever = after['EverGrandeCity'].decode()
    event = ever.split('EverGrandeCity_EventScript_SetVisitedEverGrande::', 1)[1].split('\n\n', 1)[0]
    assert event.index('call_if_unset FLAG_VISITED_EVER_GRANDE_CITY') < event.index('setflag FLAG_VISITED_EVER_GRANDE_CITY') < event.index('setvar VAR_TEMP_1, 1')
    granite = after['GraniteCave_1F'].decode()
    assert 'call_if_unset FLAG_DELIVERED_STEVEN_LETTER' in granite
    assert 'goto_if_set FLAG_UNUSED_0x024' in granite
    for text, label in ((ever, 'EverGrandeCity_CameraWaterfall:'), (granite, 'GraniteCave_1F_CameraArrival::')):
        scene = text.split(label, 1)[1].split('#endif', 1)[0]
        assert scene.index('lockall') < scene.index('camera_scene') < scene.index('camera_return') < scene.index('camera_end') < scene.index('releaseall')
print('PASS waterfall landing and cave guards, unchanged base scripts, camera return ordering')
