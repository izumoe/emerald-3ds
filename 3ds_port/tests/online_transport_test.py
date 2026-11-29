"""Exercise the actual transport facade and endpoint parser with mock radios."""
from pathlib import Path
import subprocess
import tempfile

port = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix='emerald-online-transport-') as tmp:
    exe = Path(tmp) / 'test'
    subprocess.run(['cc', '-std=c99', '-Wall', '-Wextra', '-Werror',
                    '-DCTR_LINK_HOST_TEST', '-I' + str(port / 'include'),
                    str(port / 'src/3ds_local.c'), str(port / 'src/3ds_online_config.c'),
                    str(port / 'tests/online_transport_test.c'), '-o', str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
