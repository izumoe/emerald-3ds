"""Preserve the original crisis events and their exit handoffs."""
from pathlib import Path
import subprocess
import tempfile
root = Path(__file__).resolve().parents[2]
cases = [('SkyPillar_Top', '0143-sky-pillar-awakening-camera'), ('SeafloorCavern_Room9', '0144-seafloor-awakening-camera'), ('SootopolisCity', '0145-wallace-thanks-camera')]
for name, patchname in cases:
    rel = Path('data/maps') / name / 'scripts.inc'
    patch = root / 'patches/pokeemerald' / (patchname + '.patch')
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / rel
        target.parent.mkdir(parents=True)
        target.write_bytes((root / 'build/production' / rel).read_bytes())
        subprocess.run(['git', 'apply', '-R', str(patch)], cwd=tmp, check=True)
        before = target.read_bytes()
        subprocess.run(['git', 'apply', '--check', str(patch)], cwd=tmp, check=True)
        subprocess.run(['git', 'apply', str(patch)], cwd=tmp, check=True)
        after = target.read_bytes()
        def cpp(b): return subprocess.check_output(['cpp', '-w', '-P', '-x', 'c', '-'], input=b)
        assert cpp(before) == cpp(after), name
        text = after.decode()
        if name == 'SkyPillar_Top':
            scene = text.split('SkyPillar_Top_EventScript_AwakenRayquaza::', 1)[1].split('\n\tend', 1)[0]
            assert scene.index('camera_return') < scene.index('removeobject LOCALID_RAYQUAZA_SLEEPING') < scene.index('releaseall')
        elif name == 'SeafloorCavern_Room9':
            scene = text.split('SeafloorCavern_Room9_EventScript_ArchieAwakenKyogre::', 1)[1].split('\n\tend', 1)[0]
            assert scene.index('camera_end', scene.index('Text_MaxieComeOnPlayer')) < scene.index('warp MAP_ROUTE128') < scene.index('releaseall')
        else:
            scene = text.split('SootopolisCity_EventScript_GiveWaterfall::', 1)[1].split('\n\tend', 1)[0]
            assert scene.index('giveitem ITEM_HM_WATERFALL') < scene.index('camera_end') < scene.index('call_if_eq VAR_FACING') < scene.index('release')
print('PASS unchanged original events and camera exit ordering')
