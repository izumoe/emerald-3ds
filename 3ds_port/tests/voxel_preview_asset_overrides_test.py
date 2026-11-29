"""The host preview must use the same trial packs as the C scene dump."""
from pathlib import Path
import os
import struct
import sys
import tempfile

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / '3ds_port/scripts'))
import voxel_relief_lines as preview

with tempfile.TemporaryDirectory() as directory:
    directory = Path(directory)
    # One ground variant in an otherwise empty VXB9 pack.
    buildings = bytearray(28)
    buildings[:4] = b'VXB9'
    struct.pack_into('<IHH', buildings, 16, 0, 1, 0)
    buildings += struct.pack('<HHBB', 35, 0x2AE, 5, 0)
    building_path = directory / 'trial-buildings.bin'
    building_path.write_bytes(buildings)
    # One distinct cut variant and its footer.
    masks = tuple(range(16))
    data = struct.pack('<HHHH16H', 1, 0, 35, 0x2A5, *masks)
    relief_path = directory / 'trial-relief.bin'
    relief_path.write_bytes(data + struct.pack('<I', 0) + b'CUTS')
    old_buildings, old_relief = os.environ.get('VOXEL_BUILDINGS'), os.environ.get('VOXEL_RELIEF')
    try:
        os.environ['VOXEL_BUILDINGS'] = str(building_path)
        os.environ['VOXEL_RELIEF'] = str(relief_path)
        assert preview.building_variants() == [(35, 0x2AE, 5)]
        assert preview.relief_cuts() == [(35, 0x2A5, masks)]
    finally:
        for key, old in (('VOXEL_BUILDINGS', old_buildings), ('VOXEL_RELIEF', old_relief)):
            if old is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = old
print('PASS: preview atlas reads both trial asset packs')
