#!/usr/bin/env python3
"""Reproduce an *unshipped*, deliberately incomplete Victory Road bridge trial.

Run from the full game tree after building the normal voxel assets:
  python3 /path/to/preview.py --game-root . --output /tmp/victory-trial.bin
  VOXEL_RELIEF=/tmp/victory-trial.bin python3 3ds_port/scripts/voxel_engine_view.py view LAYOUT_VICTORY_ROAD_1F 13,36 /tmp/trial.png --yaw 35 --dist 11

This is a review experiment, not a replacement for relief.bin: its raised
platform opens gaps from the opposite side and it has not been tested in-game.
"""
import argparse
from pathlib import Path
import re
import sys

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument('--game-root', required=True, type=Path)
ap.add_argument('--output', required=True, type=Path)
a = ap.parse_args()
game = a.game_root.resolve()
sys.path.insert(0, str(game / '3ds_port/scripts'))
import voxel_relief_fixes as fixes
source = game / '3ds_port/romfs/voxel/relief.bin'
if a.output.resolve() == source.resolve():
    ap.error('the experiment cannot overwrite the game relief')
header = (game / 'include/constants/layouts.h').read_text()
match = re.search(r'^#define\s+LAYOUT_VICTORY_ROAD_1F\s+(\d+)\s*$', header, re.M)
if not match:
    raise SystemExit('Victory Road layout not found')
relief = fixes.parse(source.read_bytes())
cells = relief['layouts'][int(match.group(1))]['cells']
# Hand-selected first-floor bridge and both ends, not a collision-wide pass.
for y in range(32, 38):
    for x in range(7, 25):
        cells.pop((x, y), None)

def height(x, y):
    return max(0, min(16, (x - 8) * 16, (24 - x) * 16,
                       (y - 32) * 16, (38 - y) * 8))

for y in range(32, 38):
    for x in range(8, 24):
        grid = [int(height(x + i / 4, y + j / 4))
                for j in range(5) for i in range(5)]
        if max(grid):
            cells[x, y] = grid
a.output.write_bytes(fixes.pack(relief))
print('Wrote experimental relief:', a.output)
