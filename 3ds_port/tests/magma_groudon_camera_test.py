"""Preserve the Magma Hideout story while adding awakening shots."""
from pathlib import Path
import subprocess
import tempfile
root = Path(__file__).resolve().parents[2]
rel = Path('data/maps/MagmaHideout_4F/scripts.inc')
patch = root / 'patches/pokeemerald/0148-magma-groudon-camera.patch'
with tempfile.TemporaryDirectory() as tmp:
    target = Path(tmp) / rel; target.parent.mkdir(parents=True)
    target.write_bytes((root / 'build/production' / rel).read_bytes())
    subprocess.run(['git', 'apply', '-R', str(patch)], cwd=tmp, check=True)
    before = target.read_bytes()
    subprocess.run(['git', 'apply', '--check', str(patch)], cwd=tmp, check=True)
    subprocess.run(['git', 'apply', str(patch)], cwd=tmp, check=True)
    after = target.read_bytes()
    def cpp(data): return subprocess.check_output(['cpp', '-w', '-P', '-x', 'c', '-'], input=data)
    assert cpp(before) == cpp(after), 'base game event changed'
    scene = after.decode().split('MagmaHideout_4F_EventScript_Maxie::', 1)[1].split('\n\tend', 1)[0]
    assert scene.index('camera_scene') < scene.index('special DoOrbEffect')
    assert scene.index('special FadeOutOrbEffect') < scene.index('camera_scene', scene.index('special FadeOutOrbEffect'))
    assert scene.index('camera_end', scene.index('MagmaHideout_4F_Movement_GroudonExit')) < scene.index('removeobject LOCALID_MAGMA_HIDEOUT_4F_GROUDON\n')
    assert scene.index('trainerbattle_no_intro TRAINER_MAXIE_MAGMA_HIDEOUT') < scene.index('FLAG_GROUDON_AWAKENED_MAGMA_HIDEOUT') < scene.index('releaseall')
print('PASS original Magma Hideout event and camera handoffs')
