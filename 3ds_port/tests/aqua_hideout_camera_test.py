"""Check the escape camera additions preserve the story script."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
scenes = [
    ('data/maps/AquaHideout_B2F/scripts.inc', '0150-aqua-hideout-escape-camera.patch'),
]
for rel, name in scenes:
    patch = root / 'patches/pokeemerald' / name
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / rel
        target.parent.mkdir(parents=True)
        target.write_bytes((root / 'build/production' / rel).read_bytes())
        subprocess.run(['git', 'apply', '-R', str(patch)], cwd=tmp, check=True)
        before = target.read_bytes()
        subprocess.run(['git', 'apply', str(patch)], cwd=tmp, check=True)
        after = target.read_bytes()
        def cpp(data):
            return subprocess.check_output(['cpp', '-w', '-P', '-x', 'c', '-'], input=data)
        assert cpp(before) == cpp(after), f'original event changed: {rel}'
        if 'AquaHideout' in rel:
            scene = after.decode().split('AquaHideout_B2F_EventScript_SubmarineEscape::', 1)[1].split('AquaHideout_B2F_Movement_SumbarineDepartLeft:', 1)[0]
            assert scene.index('setvar VAR_0x8009, LOCALID_AQUA_HIDEOUT_SUBMARINE', scene.index('camera_pair LOCALID_AQUA_HIDEOUT_MATT, LOCALID_AQUA_HIDEOUT_SUBMARINE')) < scene.index('applymovement VAR_0x8009, AquaHideout_B2F_Movement_SumbarineDepartLeft')
            assert scene.index('setvar VAR_0x8008, LOCALID_AQUA_HIDEOUT_MATT', scene.index('removeobject VAR_0x8009')) < scene.index('applymovement VAR_0x8008, Common_Movement_FacePlayer', scene.index('removeobject VAR_0x8009'))
print('PASS original Aqua Hideout event and camera handoffs')
