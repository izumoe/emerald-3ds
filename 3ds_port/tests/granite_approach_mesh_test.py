"""Check the hand-placed Granite Cave and Victory Road clusters against the maps.

Run from any directory after preparing the production game source tree:
    python3 3ds_port/tests/granite_approach_mesh_test.py
"""

import importlib.util
import json
from pathlib import Path
import struct


root = Path(__file__).resolve().parents[2]
game = root / "build/production"
spec = importlib.util.spec_from_file_location(
    "voxel_building_specs", root / "3ds_port/scripts/voxel_building_specs.py"
)
models = importlib.util.module_from_spec(spec)
spec.loader.exec_module(models)
layouts = {entry["id"]: entry for entry in json.loads(
    (game / "data/layouts/layouts.json").read_text(encoding="utf-8")
)["layouts"]}

for floor in ("1F", "B1F", "B2F"):
    layout = layouts["LAYOUT_GRANITE_CAVE_" + floor]
    width, height = layout["width"], layout["height"]
    raw = (game / layout["blockdata_filepath"]).read_bytes()
    assert len(raw) == width * height * 2, floor
    blocks = struct.unpack("<%dH" % (width * height), raw)
    for tile, placements in ((0x203, models._granite_approach_rocks[floor]),
                             (0x202, models._granite_approach_rocks_small[floor])):
        actual = {(i % width, i // width) for i, block in enumerate(blocks)
                  if block & 0x3ff == tile and (block >> 10) & 3 == 1}
        planned = set(placements)
        assert len(planned) == len(placements), (floor, hex(tile), "duplicate")
        assert planned == actual, (floor, hex(tile), "missing", actual - planned,
                                   "unexpected", planned - actual)
    print("%s: both rock tiles match the blocked map cells" % floor)

for floor, pieces in (("1F", [(0x203, models._victory_rocks[0]),
                               (0x202, models._victory_rocks[1])]),
                      ("B1F", [(0x202, models._victory_b1_rock)])):
    layout = layouts["LAYOUT_VICTORY_ROAD_" + floor]
    width, height = layout["width"], layout["height"]
    raw = (game / layout["blockdata_filepath"]).read_bytes()
    assert len(raw) == width * height * 2, floor
    blocks = struct.unpack("<%dH" % (width * height), raw)
    for tile, piece in pieces:
        x0, y0, _, _ = piece["shape"][0]
        planned = [(x0 // 16, y0 // 16), *piece.get("at", ())]
        actual = {(i % width, i // width) for i, block in enumerate(blocks)
                  if block & 0x3ff == tile and (block >> 10) & 3 == 1}
        assert len(set(planned)) == len(planned)
        assert set(planned) == actual, (floor, hex(tile), actual, planned)
    print("Victory Road %s: rock tiles match the blocked map cells" % floor)
