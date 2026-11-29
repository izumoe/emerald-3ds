#!/usr/bin/env python3
"""Build one isolated Victory Road study. The outputs are NOT game packs.

The terrain patch is checked against the current map and relief before it is
applied. The buildings pack contains only the bridge being studied; it must
never replace the full game's buildings pack. See README.md.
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
HERE = Path(__file__).resolve().parent


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_outputs(pack, relief):
    assets = (GAME / '3ds_port/romfs/voxel').resolve()
    outputs = [pack.resolve(), relief.resolve()]
    if (outputs[0] == outputs[1]
            or (outputs[0].exists() and outputs[1].exists()
                and os.path.samefile(outputs[0], outputs[1]))):
        raise ValueError('model and terrain outputs must be different')
    originals = [assets / 'buildings.bin', assets / 'relief.bin']
    for output in outputs:
        if output == assets or assets in output.parents:
            raise ValueError('study output must be outside the game voxel assets directory')
        if output.exists() and any(original.exists() and os.path.samefile(output, original)
                                   for original in originals):
            raise ValueError('study output must not alias a game asset')


class GroundBacking:
    """Tiled ground below the two raised landing corners in the B1F study."""

    def __init__(self, spec, deck_rows, shade):
        self.spec, self.deck_rows, self.shade = spec, deck_rows, shade

    def emit(self, mesh):
        z0, z1 = self.spec['z_range']
        floor = self.spec['height_px']
        v0, v1 = self.deck_rows * 16 + .01, self.deck_rows * 16 + 15.99
        for tz in range(z0, z1):
            for start, end in self.spec['x_ranges']:
                for tx in range(start, end):
                    x0, x1 = tx * 16, (tx + 1) * 16
                    za, zb = tz * 16, (tz + 1) * 16
                    mesh.poly([(x0, floor, za, .01, v0), (x1, floor, za, 15.99, v0),
                               (x1, floor, zb, 15.99, v1), (x0, floor, zb, .01, v1)],
                              self.shade, 'deck.ground_backing')


def build(case, pack, relief):
    check_outputs(pack, relief)
    sys.path[:0] = [str(GAME / '3ds_port/scripts'), str(ROOT / '3ds_port/scripts')]
    import gen_voxel_buildings as gen
    import voxel_building as vb
    import voxel_cave_elevation as ce
    import voxel_relief_fixes as vrf
    from PIL import Image

    patch = json.loads((HERE / (case + '.json')).read_text(encoding='utf-8'))
    if patch['version'] != 1:
        raise ValueError('unsupported patch version')
    layout = patch['layout']
    x, y, width, height = patch['model_rect']
    deck_height = patch['physical_height_px']
    if not isinstance(deck_height, int) or not 1 <= deck_height <= 255:
        raise ValueError('deck height must fit the runtime deck table')
    profile = ce.read_profile(ce.DEFAULT_PROFILE)
    # Elevation labels do not have inherent physical heights; this one is
    # specified per study and does not change any other map or its profile.
    profile['level_heights'][4] = deck_height
    cave = ce.layout_from_game(GAME, layout, profile)
    plan = ce.analyze(cave)
    span = next(b for b in plan['bridges'] if (x, y) in map(tuple, b['cells']))
    footprint = {(cx, cy) for cy in range(y, y + height) for cx in range(x, x + width)}
    if set(map(tuple, span['cells'])) != footprint or span['deck_level'] != 4:
        raise ValueError('bridge no longer matches the saved study')
    if any(d['top_px'] != patch['physical_height_px'] for d in span['proposed_deck_cells']):
        raise ValueError('cave level profile no longer matches this study')

    entries = json.loads((GAME / 'data/layouts/layouts.json').read_text())['layouts']
    lid = next(i + 1 for i, entry in enumerate(entries) if entry['id'] == layout)
    terrain = vrf.parse((GAME / '3ds_port/romfs/voxel/relief.bin').read_bytes())
    cells, cuts = terrain['layouts'][lid]['cells'], terrain['cuts']
    if case in ('basement', 'basement-one-tile'):
        # A current game pack already contains the physical B1F crossing.
        # Reconstruct the reviewed pre-bridge relief in this isolated copy so
        # the old one- and two-tile studies remain reproducible after a build.
        import voxel_victory_bridge as physical
        saved, _ = physical.reviewed_crossing()
        applied = all(cells.get(tuple(map(int, key.split(',')))) == change['after']['grid']
                      and cuts.get((lid, *map(int, key.split(',')))) == change['after']['cut']
                      for key, change in saved['cells'].items())
        if applied:
            candidate = dict(terrain, depths={})
            physical.blend_depths(candidate, lid)
            for key, depth in candidate['depths'].items():
                if key in terrain.get('depths', {}) and terrain['depths'][key] != depth:
                    raise ValueError(f'{layout} {key[1:]}: independent depth changed; review study')
                terrain.get('depths', {}).pop(key, None)
            for key, change in saved['cells'].items():
                cx, cy = map(int, key.split(','))
                for target, k, value in ((cells, (cx, cy), change['before']['grid']),
                                         (cuts, (lid, cx, cy), change['before']['cut'])):
                    if value is None:
                        target.pop(k, None)
                    else:
                        target[k] = value
    # Fail closed if someone has changed a cell or its source metatile since
    # the pass was authored. Unrelated terrain and every other layout survive.
    for key, change in patch['cells'].items():
        cx, cy = map(int, key.split(','))
        if (cave.raw((cx, cy)) != change['block']
                or cells.get((cx, cy)) != change['before']['grid']
                or cuts.get((lid, cx, cy)) != change['before']['cut']):
            raise ValueError(f'{layout} {key}: map or terrain changed; review this patch')
    for key, change in patch['cells'].items():
        cx, cy = map(int, key.split(','))
        for target, k, value in ((cells, (cx, cy), change['after']['grid']),
                                 (cuts, (lid, cx, cy), change['after']['cut'])):
            if value is None:
                target.pop(k, None)
            else:
                target[k] = value
    if any(p in cells or (lid, *p) in cuts for p in footprint):
        raise ValueError('the separate bridge footprint must not also have terrain lift')

    # Reuse the previously inspected closed plank deck, setting dimensions
    # explicitly for this crossing. The model is made from local game tiles.
    bridge = load_module('victory_bridge_study',
                         ROOT / '3ds_port/experiments/victory_road_levels/build_bridge_prototype.py')
    bridge.X, bridge.Y, bridge.W, bridge.H = x, y, width, height
    bridge.HEIGHT = deck_height
    art_layout = vb.LayoutArt(layout)
    underlay = patch.get('underlay')
    art = Image.new('RGBA', (width * 16, (height + (1 if underlay else 0)) * 16))
    for cy in range(height):
        for cx in range(width):
            tile = art_layout.metatile(x + cx, y + cy)
            art.paste(art_layout.cell_image(tile), (cx * 16, cy * 16))
    shapes = [bridge.PlankDeck()]
    if underlay:
        if underlay['tile'] != cave.profile['ground'] or underlay['height_px'] >= 0:
            raise ValueError('ground backing must use the cave floor below the main floor')
        ground = art_layout.cell_image(underlay['tile'])
        for cx in range(width):
            art.paste(ground, (cx * 16, height * 16))
        shapes.append(GroundBacking(underlay, height, vb.SHADE_ART))
    model = vb.Model('victory_' + case + '_study', art, shapes,
                     (width, height), cave.profile['ground'])
    model.spec = {'name': model.name, 'layout': layout, 'rect': (x, y, width, height),
                  'ground': [cave.profile['ground']],
                  'placed': [(layout, x, y, cave.profile['ground'])]}
    model.layout = art_layout
    model.owned = {(cx, cy) for cy in range(height) for cx in range(width)}
    model.live = []
    records = [(layout, *d['cell'], d['top_px'], d['bottom_px'], d['gate'])
               for d in span['proposed_deck_cells']]
    gen.voxel_bridge.deck_table = lambda: records
    gen.voxel_fortree.deck_table = lambda: []
    gen.specs.mossdeep_gym_decks = lambda: []
    gen.export([model], str(pack))
    relief.write_bytes(vrf.pack(terrain))
    print(f'Isolated {case} study: {deck_height}px deck, {len(patch["cells"])} edited cells, '
          f'{len(records)} deck records')
    print('NOT PLAYABLE: the model pack contains only this crossing.')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('case', choices=('entrance', 'basement', 'basement-one-tile'))
    ap.add_argument('--pack', type=Path, required=True)
    ap.add_argument('--relief', type=Path, required=True)
    args = ap.parse_args()
    build(args.case, args.pack, args.relief)
