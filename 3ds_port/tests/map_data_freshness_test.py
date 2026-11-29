"""Exercise the real Make rule after same-size map and border edits."""
from pathlib import Path
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

PORT = Path(__file__).resolve().parents[1]
ROOT = PORT.parent


def main():
    source = (PORT / 'full.mk').read_text()
    inputs = re.search(r'^ROMFS_MAP_INPUTS := .*$', source, re.M)
    rule = re.search(r'^build/maps\.s build/map_layouts\.inc .*?(?=\n\n)', source, re.M | re.S)
    assert inputs and rule
    with tempfile.TemporaryDirectory(prefix='map-freshness-') as temporary:
        root = Path(temporary)
        port = root / '3ds_port'
        port.mkdir()
        scripts = root / 'tools/port_common'
        scripts.mkdir(parents=True)
        shutil.copyfile(ROOT / 'tools/port_common/gen_map_data.py', scripts / 'gen_map_data.py')
        layout = root / 'data/layouts/Test'
        layout.mkdir(parents=True)
        mapfile, border = layout / 'map.bin', layout / 'border.bin'
        mapfile.write_bytes(b'\x33\x06\x34\x06')
        border.write_bytes(b'\x01\x32')
        (root / 'data/layouts/layouts.inc').write_text(
            'TestBorder::\n\t.incbin "data/layouts/Test/border.bin"\n'
            'TestMap::\n\t.incbin "data/layouts/Test/map.bin"\n')
        (root / 'data/maps.s').write_text('\t.include "data/layouts/layouts.inc"\n')
        (port / 'Makefile').write_text(
            f'ROOT := {root}\nSCRIPTS := {scripts}\nPYTHON := {sys.executable}\n'
            'ROMFS_MAP_OUT := romfs/maps/layouts.bin\n' + inputs[0] + '\n' + rule[0] + '\n')
        outputs = [port / p for p in ('build/maps.s', 'build/map_layouts.inc', 'romfs/maps/layouts.bin')]
        static_time = time.time() - 20
        for dependency in (scripts / 'gen_map_data.py', root / 'data/maps.s',
                           root / 'data/layouts/layouts.inc', mapfile, border):
            os.utime(dependency, (static_time, static_time))

        def build():
            subprocess.run(['make', '--no-print-directory', 'romfs/maps/layouts.bin'],
                           cwd=port, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            assert outputs[2].read_bytes() == border.read_bytes() + mapfile.read_bytes()

        build()
        before = [p.stat().st_mtime_ns for p in outputs]
        build()
        assert [p.stat().st_mtime_ns for p in outputs] == before
        for path, data in ((mapfile, b'\x01\x32\x01\x32'), (border, b'\x02\x32')):
            # Only this edited binary may be newer than the generated files.
            old = time.time() - 2
            for output in outputs:
                os.utime(output, (old, old))
            for binary in (mapfile, border):
                os.utime(binary, (static_time, static_time))
            path.write_bytes(data)
            build()
            assert all(p.stat().st_mtime > old for p in outputs)
        assert '\t.4byte 2, 4, 0' in outputs[1].read_text()
    print('PASS: real grouped Make rule refreshes map payloads after same-size map/border edits')


if __name__ == '__main__':
    main()
