"""Exercise the real world-presence coordinator with a deterministic clock."""
from pathlib import Path
import subprocess
import tempfile

port=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix='emerald-presence-') as temporary:
    executable=Path(temporary)/'presence-test'
    subprocess.run(['cc','-std=c99','-Wall','-Wextra','-Werror','-DCTR_PRESENCE_HOST_TEST',
                    '-I'+str(port/'include'),str(port/'src/3ds_presence.c'),
                    str(port/'src/3ds_online_config.c'),str(port/'src/3ds_online_ui.c'),
                    str(port/'tests/presence_test.c'),'-o',str(executable)],check=True)
    subprocess.run([str(executable)],check=True)
