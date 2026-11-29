#!/usr/bin/env python3
"""Check that Steven's room shelves meet each other and their cave belt."""
import json
from pathlib import Path

path = Path(__file__).resolve().parents[1] / "assets/voxel/relief_fixes.json"
room = json.loads(path.read_text())["layouts"]["LAYOUT_GRANITE_CAVE_STEVENS_ROOM"]
cells = room["cells"]
assert room["drawn"] and room["depth_transition"] and room["belt"] == 48

# The entrance, player and Steven remain on the original level floor.
for cell in ("7,3", "7,8", "7,9"):
    assert cell not in cells or not any(cells[cell]["grid"])
for y, tile, side in ((2, 0x20C, 0), (3, 0x214, 1)):
    assert cells[f"7,{y}"]["cut"] == {"variant": "none", "wall": tile,
                                       "ground": 0x201, "sides": side, "flags": 254}

# Adjacent cells must share every point of the height lattice. A mismatch can
# expose the clear colour when the camera turns to the side.
for key, value in cells.items():
    x, y = map(int, key.split(","))
    grid = value["grid"]
    for dx, dy, ours, theirs in (
        (1, 0, (4, 9, 14, 19, 24), (0, 5, 10, 15, 20)),
        (0, 1, (20, 21, 22, 23, 24), (0, 1, 2, 3, 4)),
    ):
        other = cells.get(f"{x + dx},{y + dy}")
        if other:
            assert [grid[i] for i in ours] == [other["grid"][i] for i in theirs], (key, dx, dy)

# The outside of the room meets the three-tile-high cave belt on all sides.
for y in range(14):
    for x in range(15):
        if x not in (0, 14) and y not in (0, 13):
            continue
        grid = cells[f"{x},{y}"]["grid"]
        indices = ([] if x else [0, 5, 10, 15, 20])
        indices += ([] if x != 14 else [4, 9, 14, 19, 24])
        indices += ([] if y else [0, 1, 2, 3, 4])
        indices += ([] if y != 13 else [20, 21, 22, 23, 24])
        assert all(grid[i] == room["belt"] for i in indices), (x, y)

# Each of the three central ledges has a level top and a single steep riser;
# its separate rock tile is requested by the renderer through a cut record.
for y in (11, 12, 13):
    cell = cells[f"7,{y}"]
    low = (y - 11) * 16
    assert cell["grid"][:20] == [low] * 20
    assert cell["grid"][20:] == [low + 16] * 5
    assert cell["cut"] == {"variant": "none", "wall": 0x212,
                           "ground": None, "sides": 0, "flags": 255}
print("PASS Steven room: shelf levels, seams, belt, doorway and walkable floor")
