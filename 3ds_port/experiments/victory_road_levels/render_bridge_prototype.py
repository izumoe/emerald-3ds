#!/usr/bin/env python3
"""Composite the isolated bridge with existing models in the host renderer.

The output is a design preview from two separate scene dumps. It is NOT a
combined game pack or a gameplay recording. The original game objects are
kept from the normal pack; only the 16 bridge cells are taken from the
isolated prototype.
"""
import argparse
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
GAME = ROOT / 'build/production'
sys.path.insert(0, str(GAME / '3ds_port/scripts'))
import voxel_engine_view as ev
import voxel_relief_lines as vl
import voxel_building as vb

LAYOUT = 'LAYOUT_VICTORY_ROAD_1F'
BRIDGE_TILES = {0x2bb, 0x2bc, 0x2bd, 0x2c3, 0x2c4, 0x2c5}
GROUND_TILE = 0x201


def footprint(tri):
    x = sum(p[0] for p in tri) / 3
    y = sum(p[1] for p in tri) / 3
    z = sum(p[2] for p in tri) / 3
    return 12 <= x < 20 and 34 <= z < 36 and abs(y) < 0.01


def run(pack, relief, out, at, yaw, pitch, distance):
    vl.use_relief(str(relief.resolve()))
    # The original full pack contributes the surroundings and other models.
    os.environ.pop('VOXEL_BUILDINGS', None)
    base, pages, bld, _ = ev.scene(LAYOUT)
    original = base['atlas']
    base['atlas'] = [t for t in original if not (footprint(t) and vl.atlas_id(t) in BRIDGE_TILES)]
    removed = len(original) - len(base['atlas'])
    # The prototype pack contributes its actual lower floor and bridge mesh.
    os.environ['VOXEL_BUILDINGS'] = str(pack.resolve())
    isolated, iso_pages, iso_bld, _ = ev.scene(LAYOUT)
    floor = [t for t in isolated['atlas'] if footprint(t) and vl.atlas_id(t) == GROUND_TILE]
    bridge_tris = [t for tris in iso_pages.values() for t in tris]
    if removed == 0 or not floor or not bridge_tris:
        raise ValueError('prototype does not match the expected bridge footprint')
    all_tris = base['atlas'] + base['trees'] + [t for ts in pages.values() for t in ts] + floor + bridge_tris
    cam = vl.camera(all_tris, at, pitch, distance, yaw)
    W, H = cam.width * 2, cam.height * 2
    camera = vb.Camera(cam.target, cam.pitch, cam.yaw, cam.distance, cam.fov, W, H)
    ras = vl.Raster(W, H, bg=(255, 0, 255))
    reach = cam.distance * 2.2

    def draw(tris, tex, uvmap):
        px = tex.load()
        for k, tri in enumerate(tris):
            mx = sum(p[0] for p in tri) / 3 - cam.target[0]
            mz = sum(p[2] for p in tri) / 3 - cam.target[2]
            if abs(mx) > reach or abs(mz) > reach:
                continue
            points = []
            for x, y, z, u, v, shade in tri:
                projected = camera.project((x, y, z))
                if projected is None:
                    break
                sx, sy, depth, iw = projected
                tu, tv = uvmap(u, v)
                points.append((sx, sy, depth, iw, tu * iw, tv * iw))
            else:
                ras.draw(points, tex, px, tuple(p[5] for p in tri), k)

    for tris, texture, mapping in ev.textures(LAYOUT, base, bld, pages):
        draw(tris, texture, mapping)
    extra = ev.textures(LAYOUT, {'atlas': floor, 'trees': []}, iso_bld, iso_pages)
    draw(*extra[0])
    for item in extra[2:]:
        draw(*item)
    ras.image().save(out)
    print(f'Composite preview: removed {removed} flat bridge triangles, '
          f'added {len(floor)} ground and {len(bridge_tris)} mesh triangles -> {out}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--pack', type=Path, required=True)
    ap.add_argument('--relief', type=Path, required=True)
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--at', default='13,36')
    ap.add_argument('--yaw', type=float, default=35)
    ap.add_argument('--pitch', type=float, default=40)
    ap.add_argument('--dist', type=float, default=11)
    a = ap.parse_args()
    run(a.pack, a.relief, a.output, tuple(map(int, a.at.split(','))), a.yaw, a.pitch, a.dist)
