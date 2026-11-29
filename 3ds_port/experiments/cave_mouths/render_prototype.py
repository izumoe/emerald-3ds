#!/usr/bin/env python3
"""Preview the isolated cave models alongside the existing map models."""
import argparse
import importlib.util
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'build/production/3ds_port/scripts'))
from build_prototype import new_placements
import voxel_cave_mouth as mouths
import voxel_relief_fixes as relief_fixes

spec = importlib.util.spec_from_file_location(
    'rusturf_preview', ROOT / '3ds_port/experiments/rusturf_entrances/render_mouth_prototype.py')
preview = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preview)
preview.MOUTHS = {}
preview.MOUTH_TILES = set()
preview.GROUND_TILES = set()
for style, config in mouths.STYLES.items():
    preview.MOUTH_TILES.update(config['tiles'])
    for lid, x, y, ground in new_placements(style):
        preview.MOUTHS.setdefault(lid, []).append((x, y))
        preview.GROUND_TILES.add(ground)


def footprint(tri, layout):
    # Unlike Route 116, some of these maps stand at a nonzero world height.
    # Match horizontal ground faces at their actual height, not y == 0.
    x = sum(p[0] for p in tri) / 3
    z = sum(p[2] for p in tri) / 3
    heights = [p[1] for p in tri]
    return (max(heights) - min(heights) < 0.01 and
            any(px <= x < px + 1 and py <= z < py + 2
                for px, py in preview.MOUTHS[layout]))


preview.footprint = footprint

if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--layout', choices=sorted(preview.MOUTHS), required=True)
    ap.add_argument('--pack', type=Path, required=True)
    ap.add_argument('--relief', type=Path, required=True)
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--at', required=True)
    ap.add_argument('--yaw', type=float, default=28)
    ap.add_argument('--pitch', type=float, default=40)
    ap.add_argument('--dist', type=float, default=6)
    args = ap.parse_args()
    # A map's relief shifts raised ground south as well as up, to preserve
    # its original projection. Use that shifted footprint for compositing.
    relief = relief_fixes.parse(args.relief.read_bytes())
    table = relief['layouts'][relief_fixes.layout_index(args.layout)]
    shifted = []
    for x, y in preview.MOUTHS[args.layout]:
        grid = table['cells'].get((x, y + 1))
        level = grid[12] if grid else 0
        shifted.append((x, y + (table['base'] + level) / 16.0))
    preview.MOUTHS[args.layout] = shifted
    preview.run(args.layout, args.pack, args.relief, args.output,
                tuple(map(int, args.at.split(','))), args.yaw, args.pitch, args.dist)
