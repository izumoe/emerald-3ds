#!/usr/bin/env python3
"""Build an isolated story-cave pack and relief copy for host review."""
from __future__ import annotations
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
GAME = ROOT / 'build/production'
sys.path.insert(0, str(GAME / '3ds_port/scripts'))
import gen_voxel_buildings as gen
import voxel_building as vb
import voxel_relief_fixes as vrf
import voxel_story_cave_mouth as cave


def build(pack, relief_path):
    assets = (GAME / '3ds_port/romfs/voxel').resolve()
    if pack.resolve() == relief_path.resolve() or any(
            p.resolve() == assets or assets in p.resolve().parents for p in (pack, relief_path)):
        raise ValueError('prototype must not overwrite game assets')
    models = []
    for name, config in cave.STYLES.items():
        lid, x, y, ground = config.get('reference', config['placed'][0])
        layout = vb.LayoutArt(lid)
        source = layout.building_art(x, y, 1, 2, layout.ground_tiles([ground]))
        parts, image = cave.parts_art(source, name)
        model = vb.Model('story_prototype_' + name, image, parts, (1, 2), ground)
        model.spec = {'name': model.name, 'layout': lid, 'rect': (x, y, 1, 2),
                      'ground': [ground], 'placed': config['placed']}
        if 'when' in config:
            model.spec['when'] = config['when']
        model.layout = layout
        model.owned = {(0, 0), (0, 1)}
        model.live = []
        models.append(model)
    gen.voxel_bridge.deck_table = lambda: []
    gen.voxel_fortree.deck_table = lambda: []
    gen.specs.mossdeep_gym_decks = lambda: []
    gen.export(models, str(pack))

    relief = vrf.parse((assets / 'relief.bin').read_bytes())
    fixes = vrf.load_fixes(str(ROOT / '3ds_port/assets/voxel/relief_fixes.json'))
    selected = {}
    for config in cave.STYLES.values():
        for lid, x, y, _ in config['placed']:
            # The Route 111 alternate inherits the same fixes via TWINS.
            if lid not in fixes['layouts']:
                continue
            cells = selected.setdefault(lid, {'cells': {}})['cells']
            for yy in (y, y + 1):
                key = f'{x},{yy}'
                cells[key] = fixes['layouts'][lid]['cells'][key]
    # Two adjacent cliff corners had open gaps above Magma Hideout.
    cells = selected['LAYOUT_JAGGED_PASS']['cells']
    for key in ('15,16', '17,16'):
        cells[key] = fixes['layouts']['LAYOUT_JAGGED_PASS']['cells'][key]
    vrf.apply(relief, {'layouts': selected})
    relief_path.write_bytes(vrf.pack(relief))
    print('prototype only:', len(models), 'models; wrote', pack, 'and', relief_path)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--pack', type=Path, required=True)
    ap.add_argument('--relief', type=Path, required=True)
    args = ap.parse_args()
    build(args.pack, args.relief)
