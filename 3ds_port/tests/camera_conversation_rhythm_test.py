"""Validate that the camera-rhythm pass changes direction, not story flow."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
patch = root / 'patches/pokeemerald/0115-camera-conversation-rhythm.patch'
paths = re.findall(r'^\+\+\+ b/(.+)$', patch.read_text(), re.M)
assert len(paths) == len(set(paths)) == 18, paths

def preprocess(text, port):
    return subprocess.check_output(['cpp', '-P', '-x', 'c'] + (['-DPORT_BRIDGE'] if port else []) + ['-'], input=text.encode()).decode()

def story(text):
    return [line.strip() for line in text.splitlines()
            if line.strip() and not line.strip().startswith(('camera_', 'waitcamera', '@'))]

with tempfile.TemporaryDirectory() as temp:
    stage = Path(temp)
    for rel in paths:
        target = stage / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / 'build/upstream' / rel, target)
    before = {rel: (stage / rel).read_text() for rel in paths}
    subprocess.run(['git', 'apply', '--check', str(patch)], cwd=stage, check=True)
    subprocess.run(['git', 'apply', str(patch)], cwd=stage, check=True)
    for rel in paths:
        after = (stage / rel).read_text()
        assert preprocess(before[rel], False) == preprocess(after, False), rel
        assert story(preprocess(before[rel], True)) == story(preprocess(after, True)), rel
    for rel in paths:
        after = (stage / rel).read_text()
        # This pass retains all original battle-return reveals and cleanup calls.
        for cue in ('camera_reveal ', 'camera_return ', 'camera_end'):
            assert before[rel].count(cue) == after.count(cue), (rel, cue)
print('PASS camera rhythm: 18 maps preserve vanilla and non-camera story actions, reveals and cleanup')
