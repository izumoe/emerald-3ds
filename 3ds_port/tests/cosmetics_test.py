"""Exercise real account sidecar files and crash/reconnect transitions."""
from pathlib import Path
import subprocess
import tempfile

port=Path(__file__).resolve().parents[1]
tls=port/'third_party/mbedtls'
with tempfile.TemporaryDirectory(prefix='emerald-cosmetics-test-') as temporary:
    work=Path(temporary);lib=work/'mbedtls'
    subprocess.run(['make','-s','-f',str(tls/'Makefile.emerald'),'CC=cc','AR=ar','ARCH=',f'OUT={lib}','-j4'],cwd=tls,check=True)
    executable=work/'cosmetics-test';data=work/'data';data.mkdir()
    subprocess.run(['cc','-std=c99','-Wall','-Wextra','-Werror',
        '-DMBEDTLS_CONFIG_FILE="emerald_config.h"','-I'+str(port/'include'),
        '-I'+str(tls),'-I'+str(tls/'include'),str(port/'tests/cosmetics_test.c'),
        str(port/'src/3ds_online_config.c'),str(lib/'libmbedtls.a'),'-o',str(executable)],check=True)
    subprocess.run([str(executable),str(data)],check=True)
