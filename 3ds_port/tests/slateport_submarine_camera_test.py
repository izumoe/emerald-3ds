"""Check the harbor camera preserves the four approach paths."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
patch = root / 'patches/pokeemerald/0149-slateport-submarine-camera.patch'
paths = [Path('data/maps/SlateportCity/scripts.inc'), Path('data/maps/SlateportCity_Harbor/scripts.inc')]
with tempfile.TemporaryDirectory() as tmp:
    for rel in paths:
        target = Path(tmp) / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((root / 'build/production' / rel).read_bytes())
    subprocess.run(['git', 'apply', '-R', str(patch)], cwd=tmp, check=True)
    before = [(Path(tmp) / rel).read_bytes() for rel in paths]
    subprocess.run(['git', 'apply', str(patch)], cwd=tmp, check=True)
    after = [(Path(tmp) / rel).read_bytes() for rel in paths]
    def cpp(data):
        return subprocess.check_output(['cpp', '-w', '-P', '-x', 'c', '-'], input=data)
    assert all(cpp(a) == cpp(b) for a, b in zip(before, after)), 'original event changed'
    scene = after[1].decode().split('SlateportCity_Harbor_EventScript_AquaEscapeScene::', 1)[1].split('SlateportCity_Harbor_EventScript_SternApproachPlayer0::', 1)[0]
    assert 'copyvar VAR_TEMP_6, VAR_0x8008' in scene
    assert scene.index('copyvar VAR_0x8008, VAR_TEMP_6', scene.index('camera_pair LOCALID_SLATEPORT_HARBOR_ARCHIE')) < scene.index('call_if_eq VAR_0x8008, 0')
    assert all(f'call_if_eq VAR_0x8008, {i},' in scene for i in range(4))
    assert scene.index('camera_pair LOCALID_SLATEPORT_HARBOR_ARCHIE') < scene.index('SlateportCity_Harbor_Movement_SubmarineExit') < scene.index('removeobject LOCALID_SLATEPORT_HARBOR_SUBMARINE')
print('PASS original Slateport events and four approach selectors')
