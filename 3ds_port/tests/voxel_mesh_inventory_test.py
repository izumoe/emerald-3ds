#!/usr/bin/env python3
"""Checks the inventory's packed-format readers and shared-status parsing."""

import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import voxel_mesh_inventory as inventory


class InventoryTest(unittest.TestCase):
    def test_building_ownership_and_conditional_placements(self):
        # One 2x2 model, one transparent ownership cell, placed twice. The
        # second placement is conditional, so the reported cells are a union.
        blob = bytearray(28)
        blob[:4] = b"VXB9"
        struct.pack_into("<6H", blob, 4, 1, 1, 1, 2, 4, 0)
        struct.pack_into("<IHH", blob, 16, 0, 0, 0)
        struct.pack_into("<H", blob, 24, 1)
        blob += struct.pack("<HHI", 8, 8, 0)
        blob += struct.pack("<BBHIII", 2, 2, 0, 0, 0, 0)
        blob += struct.pack("<HHhh", 0, 0, 0, 0)
        blob += struct.pack("<HHHHHHI", 7, 0, 2, 3, 0, 0, 0)
        blob += struct.pack("<HHHHHHI", 7, 0, 3, 3, 0, 0, 0)
        blob += bytes([0, 255, 1, 2])
        blob += bytes(12)  # height-related tables, no masks or variants
        blob += struct.pack("<HHBB", 1, 42, 3, 3)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "buildings.bin"
            path.write_bytes(blob)
            rows, meta = inventory.building_coverage(path)
        self.assertEqual(meta["conditional_placements"], 1)
        self.assertEqual(rows[7]["placements"], 2)
        self.assertEqual(rows[7]["conditional"], 1)
        self.assertEqual(rows[7]["cells"], {(2, 3), (2, 4), (3, 3), (3, 4), (4, 4)})

    def test_relief_cell_locations(self):
        blob = bytearray(b"VXL4" + struct.pack("<HH", 1, 5))
        blob += struct.pack("<HHHHIh", 7, 2, 8, 8, 22, 3)
        blob += bytes([1, 2]) + bytes(25)
        blob += bytes([4, 5]) + bytes(25)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "relief.bin"
            path.write_bytes(blob)
            rows = inventory.relief_coverage(path)
        self.assertEqual(rows[7]["cells"], {(1, 2), (4, 5)})
        self.assertEqual(rows[7]["base"], 3)

    def test_shared_status_rows_are_not_lost(self):
        text = """## Towns and cities
### First town
| Area | Layout | Buildings | Terrain | Notes |
|---|---|---|---|---|
| Mart | `LAYOUT_MART` ×2 | 🟦 | — | First note |
### Second town
| Area | Layout | Buildings | Terrain | Notes |
|---|---|---|---|---|
| Mart | `LAYOUT_MART` ×2 | 🟧 | — | Second note |
"""
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "status.md"
            path.write_text(text, encoding="utf-8")
            rows = inventory.status_rows(path)
        self.assertEqual([r["buildings"] for r in rows["LAYOUT_MART"]], ["🟦", "🟧"])
        self.assertEqual([r["notes"] for r in rows["LAYOUT_MART"]], ["First note", "Second note"])


if __name__ == "__main__":
    unittest.main()
