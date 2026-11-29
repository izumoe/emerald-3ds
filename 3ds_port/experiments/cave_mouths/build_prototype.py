#!/usr/bin/env python3
"""Build an isolated pack for the new cave mouths, never a game asset."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
GAME = ROOT / 'build/production'
sys.path.insert(0, str(GAME / '3ds_port/scripts'))

from PIL import Image
import gen_voxel_buildings as gen
import voxel_building as vb
import voxel_cave_mouth as mouths
import voxel_relief_fixes as vrf


def new_placements(style):
    placed = mouths.STYLES[style]['placed']
    # The three Rusturf mouths are already in the installed production pack.
    return [p for p in placed if style != 'standard' or p[0] == 'LAYOUT_EVER_GRANDE_CITY']


def build(pack, relief_path):
    assets = (GAME / '3ds_port/romfs/voxel').resolve()
    if pack.resolve() == relief_path.resolve() or any(
            p.resolve() == assets or assets in p.resolve().parents for p in (pack, relief_path)):
        raise ValueError('prototype must not overwrite game assets')
    models = []
    for style, config in mouths.STYLES.items():
        layout_id, x, y, ground = config['placed'][0]
        layout = vb.LayoutArt(layout_id)
        source = Image.new('RGBA', (16, 32))
        for i, tile in enumerate(config['tiles']):
            source.paste(layout.cell_image(tile), (0, i * 16))
        parts, image = mouths.style_parts_art(source, style)
        model = vb.Model('prototype_cave_' + style, image, parts, (1, 2), ground)
        model.spec = {'name': model.name, 'layout': layout_id, 'rect': (x, y, 1, 2),
                      'ground': [ground], 'placed': new_placements(style)}
        model.layout = layout
        model.owned = {(0, 0), (0, 1)}
        model.live = []
        models.append(model)
    gen.voxel_bridge.deck_table = lambda: []
    gen.voxel_fortree.deck_table = lambda: []
    gen.specs.mossdeep_gym_decks = lambda: []
    gen.export(models, str(pack))

    relief = vrf.parse((assets / 'relief.bin').read_bytes())
    entries = json.loads((GAME / 'data/layouts/layouts.json').read_text())['layouts']
    indices = {entry['id']: i + 1 for i, entry in enumerate(entries)}
    for style in mouths.STYLES:
        for layout_id, x, y, _ in new_placements(style):
            index = indices[layout_id]
            cells = relief['layouts'][index]['cells']
            # The model stands at the foot of the bottom tile. Keep that
            # height as a flat foundation so elevated mouths do not fall
            # back to the map's base when their sloped relief is removed.
            old_foot = cells.get((x, y + 1))
            floor = old_foot[-1] if old_foot else 0
            for yy in (y, y + 1):
                cells[(x, yy)] = [floor] * 25
                relief['cuts'].pop((index, x, yy), None)
    relief_path.write_bytes(vrf.pack(relief))
    print('prototype only:', sum(len(new_placements(s)) for s in mouths.STYLES),
          'mouths; wrote', pack, 'and', relief_path)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pack', type=Path, required=True)
    parser.add_argument('--relief', type=Path, required=True)
    args = parser.parse_args()
    build(args.pack, args.relief)
