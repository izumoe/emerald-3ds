#!/usr/bin/env python3
"""Build an isolated test bridge model, gated deck table and relief copy.

This is a one-span experiment for Victory Road 1F, not a game asset build.
It needs the full prepared build/production tree. The resulting buildings
pack contains ONLY this span and cannot replace the game's pack.
"""
from __future__ import annotations
import argparse
import importlib.util
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
GAME = ROOT / 'build/production'
sys.path.insert(0, str(GAME / '3ds_port/scripts'))
import voxel_building as vb
import gen_voxel_buildings as gen
import voxel_relief_fixes as vrf
from PIL import Image

path = ROOT / '3ds_port/scripts/voxel_cave_elevation.py'
spec = importlib.util.spec_from_file_location('voxel_cave_elevation', path)
cave_tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cave_tool)

LAYOUT = 'LAYOUT_VICTORY_ROAD_1F'
X, Y, W, H = 12, 34, 8, 2
HEIGHT, THICKNESS = 16, 2


class PlankDeck:
    """Walkable top plus a thin underside and four closed edges.

    In the normal 45-degree drawing (x, z-y), the raised top projects to
    exactly its original 128x32 bridge image. Hidden faces use its edge
    colours; they are illustrative and need art review.
    """
    def emit(self, mesh):
        w, h, top, bottom = W * 16, H * 16, HEIGHT, HEIGHT - THICKNESS
        z0, z1 = HEIGHT, HEIGHT + h
        # Shear the underside north by its drop: its edge stays aligned in
        # the original 45-degree projection while retaining real thickness.
        bz0, bz1 = z0 - THICKNESS, z1 - THICKNESS
        def quad(a, b, c, d, shade, name):
            mesh.poly([a, b, c, d], shade, name)
        # Pixel UVs stay inside the original tile artwork.
        u0, u1, v0, v1 = 0.01, w - 0.01, 0.01, h - 0.01
        # Per-cell vertices keep host camera-height sampling and chunk
        # clipping representative even in the middle of the long span.
        for cy in range(H):
            for cx in range(W):
                x0, x1 = cx * 16, (cx + 1) * 16
                za, zb = z0 + cy * 16, z0 + (cy + 1) * 16
                ua, ub = max(u0, x0), min(u1, x1)
                va, vb_ = max(v0, cy * 16), min(v1, (cy + 1) * 16)
                quad((x0,top,za,ua,va), (x1,top,za,ub,va),
                     (x1,top,zb,ub,vb_), (x0,top,zb,ua,vb_), vb.SHADE_ART, 'deck.top')
        quad((0,bottom,bz1,u0,v1), (w,bottom,bz1,u1,v1),
             (w,bottom,bz0,u1,v0), (0,bottom,bz0,u0,v0), vb.SHADE_BACK, 'deck.underside')
        quad((0,top,z1,u0,v1-2), (w,top,z1,u1,v1-2),
             (w,bottom,bz1,u1,v1), (0,bottom,bz1,u0,v1), vb.SHADE_ART, 'deck.south')
        quad((w,top,z0,u1,v0), (0,top,z0,u0,v0),
             (0,bottom,bz0,u0,v0+2), (w,bottom,bz0,u1,v0+2), vb.SHADE_BACK, 'deck.north')
        quad((0,top,z0,u0,v0), (0,top,z1,u0,v1),
             (0,bottom,bz1,u0+2,v1), (0,bottom,bz0,u0+2,v0), vb.SHADE_WEST, 'deck.west')
        quad((w,top,z1,u1,v1), (w,top,z0,u1,v0),
             (w,bottom,bz0,u1-2,v0), (w,bottom,bz1,u1-2,v1), vb.SHADE_EAST, 'deck.east')


def build(pack, relief_path):
    assets = (GAME / '3ds_port/romfs/voxel').resolve()
    for out in (pack.resolve(), relief_path.resolve()):
        if assets in out.parents or any(out.exists() and original.exists() and os.path.samefile(out, original)
                                         for original in (assets / 'buildings.bin', assets / 'relief.bin')):
            raise ValueError('prototype must not overwrite game voxel assets')
    profile = cave_tool.read_profile(cave_tool.DEFAULT_PROFILE)
    cave = cave_tool.layout_from_game(GAME, LAYOUT, profile)
    plan = cave_tool.analyze(cave)
    bridge = next(b for b in plan['bridges'] if (X, Y) in b['cells'])
    footprint = {(x, y) for y in range(Y, Y + H) for x in range(X, X + W)}
    if set(bridge['cells']) != footprint or bridge['deck_level'] != 4:
        raise ValueError('bridge layout no longer matches the prototype')
    # Build from the game's tiles, without bundling any extracted artwork.
    art_layout = vb.LayoutArt(LAYOUT)
    art = Image.new('RGBA', (W * 16, H * 16))
    for y in range(H):
        for x in range(W):
            art.paste(art_layout.cell_image(art_layout.metatile(X + x, Y + y)), (x * 16, y * 16))
    model = vb.Model('victory_road_bridge_test', art, [PlankDeck()], (W, H), 0x201)
    model.spec = {'name': model.name, 'layout': LAYOUT, 'rect': (X, Y, W, H),
                  'ground': [0x201], 'placed': [(LAYOUT, X, Y, 0x201)]}
    model.layout = art_layout
    model.owned = {(x, y) for y in range(H) for x in range(W)}
    model.live = []
    # A gated record permits elevation 4 on top, 3 beneath in shared cells.
    records = [(LAYOUT, *d['cell'], d['top_px'], d['bottom_px'], d['gate'])
               for d in bridge['proposed_deck_cells']]
    gen.voxel_bridge.deck_table = lambda: records
    gen.voxel_fortree.deck_table = lambda: []
    gen.specs.mossdeep_gym_decks = lambda: []
    gen.export([model], str(pack))
    # Start with the level-aware visual trial and remove heightfield/cut data
    # for the model footprint. Its owned cells supply the lower floor instead.
    cave_tool.write_preview(cave, plan, (7, 31, 25, 39), GAME, relief_path)
    relief = vrf.parse(relief_path.read_bytes())
    entries = json.loads((GAME / 'data/layouts/layouts.json').read_text())['layouts']
    lid = next(i + 1 for i, entry in enumerate(entries) if entry['id'] == LAYOUT)
    for x, y in footprint:
        relief['layouts'][lid]['cells'].pop((x, y), None)
        relief['cuts'].pop((lid, x, y), None)
    relief_path.write_bytes(vrf.pack(relief))
    print(f'Wrote isolated model pack {pack} and relief {relief_path}; not playable game assets')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--pack', required=True, type=Path)
    ap.add_argument('--relief', required=True, type=Path)
    a = ap.parse_args()
    if a.pack.resolve() == a.relief.resolve():
        ap.error('pack and relief need separate paths')
    build(a.pack, a.relief)
