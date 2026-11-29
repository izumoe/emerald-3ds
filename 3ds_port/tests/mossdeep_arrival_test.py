"""Verify the original first-landing flag runs after the port-only reveal."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
rel = Path('data/maps/MossdeepCity/scripts.inc')
patch = root / 'patches/pokeemerald/0130-mossdeep-arrival.patch'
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
    block = after.decode().split('MossdeepCity_EventScript_VisitedMossdeep::', 1)[1].split('\n\n', 1)[0]
    assert block.index('call_if_unset FLAG_VISITED_MOSSDEEP_CITY') < block.index('setflag FLAG_VISITED_MOSSDEEP_CITY') < block.index('setvar VAR_TEMP_1, 1')
print('PASS Mossdeep landing guard and unchanged original scripts')
