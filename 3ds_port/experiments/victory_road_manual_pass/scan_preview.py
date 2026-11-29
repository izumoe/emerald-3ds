#!/usr/bin/env python3
"""Scan the same two-pack composite shown by render_preview.py.

This combines host scene dumps, not game assets. Side/deformed candidates are
reported for review; a zero-hole sample is not a guarantee of a watertight
playable map or of sufficient clearance for characters.
"""
import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
GAME = ROOT / 'build/production'
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(GAME / '3ds_port/scripts'))
import voxel_engine_view as ev
import voxel_relief_lines as vl
import voxel_view_scan as scan


def check(case, pack, relief, yaw=None, local_only=False):
    patch = json.loads((HERE / (case + '.json')).read_text())
    layout = patch['layout']
    x, y, width, height = patch['model_rect']
    original_scene, original_textures = ev.scene, ev.textures
    extra_textures = []

    def footprint(triangle):
        cx = sum(v[0] for v in triangle) / 3
        h = sum(v[1] for v in triangle) / 3
        cz = sum(v[2] for v in triangle) / 3
        return x <= cx < x + width and y <= cz < y + height and abs(h) < 0.01

    def composite_scene(name):
        previous = os.environ.pop('VOXEL_BUILDINGS', None)
        try:
            base, pages, buildings, chunks = original_scene(name)
            os.environ['VOXEL_BUILDINGS'] = str(pack.resolve())
            isolated, iso_pages, iso_buildings, _ = original_scene(name)
        finally:
            if previous is None:
                os.environ.pop('VOXEL_BUILDINGS', None)
            else:
                os.environ['VOXEL_BUILDINGS'] = previous
        bridge_tiles = {0x2bb, 0x2bc, 0x2bd, 0x2c3, 0x2c4, 0x2c5}
        base['atlas'] = [t for t in base['atlas']
                         if not (footprint(t) and vl.atlas_id(t) in bridge_tiles)]
        floor = [t for t in isolated['atlas'] if footprint(t) and vl.atlas_id(t) == 0x201]
        if not floor or not iso_pages:
            raise ValueError('isolated pack did not supply the expected bridge and lower floor')
        base['atlas'] += floor
        extra_textures.extend(original_textures(name, isolated, iso_buildings, iso_pages)[2:])
        return base, pages, buildings, chunks

    def composite_textures(name, groups, buildings, pages):
        return original_textures(name, groups, buildings, pages) + extra_textures

    ev.scene, ev.textures = composite_scene, composite_textures
    try:
        scene = scan.Scene(layout, str(relief.resolve()))
        try:
            box = tuple(patch['working_box'])
            if yaw is None:
                total, _ = scan.scan(layout, step=4, scene=scene, box=box)
            else:
                spots = [(cx, cy) for cy in range(1, scene.h - 1, 4)
                         for cx in range(1, scene.w - 1, 4)
                         if box[0] <= cx < box[2] and box[1] <= cy < box[3]]
                cams = [scene.camera(at, pitch, distance, yaw)
                        for at in spots for pitch in scan.PITCHES for distance in scan.DISTANCES]
                views, _ = scan.run(scene, cams)
                total = defaultdict(lambda: defaultdict(lambda: [0, 0]))
                for view in views:
                    for (cell, kind), count in view.items():
                        if count >= scan.MIN_PX:
                            item = total[(cell % scene.w, cell // scene.w)][kind]
                            item[0] += count
                            item[1] += 1
        finally:
            scan.cleanup(scene)
    finally:
        ev.scene, ev.textures = original_scene, original_textures
    pixels, cells, local_cells = Counter(), Counter(), Counter()
    for position, by_type in total.items():
        for kind, (count, views) in by_type.items():
            if views >= scan.MIN_VIEWS:
                pixels[kind] += count
                cells[kind] += 1
                if box[0] <= position[0] < box[2] and box[1] <= position[1] < box[3]:
                    local_cells[kind] += 1
    for kind in (scan.HOLE, scan.SIDE, scan.DEFORMED):
        print(f'{scan.NAMES[kind]}: {cells[kind]} cells ({pixels[kind]} accumulated pixels)')
    if local_only:
        print(f'holes within the working box: {local_cells[scan.HOLE]}; '
              f'visible outside it: {cells[scan.HOLE] - local_cells[scan.HOLE]}')
    return (local_cells if local_only else cells)[scan.HOLE] == 0


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('case', choices=('entrance', 'basement', 'basement-one-tile'))
    ap.add_argument('--pack', type=Path, required=True)
    ap.add_argument('--relief', type=Path, required=True)
    ap.add_argument('--yaw', type=float, help='also sample the working area at this camera angle')
    ap.add_argument('--local-only', action='store_true',
                    help='use holes within the working box for exit status; still report the entire view')
    args = ap.parse_args()
    sys.exit(0 if check(args.case, args.pack, args.relief, args.yaw, args.local_only) else 1)
