"""Victory Road 1F's five raised crossings and connected landings.

The saved field was authored from the map's level labels and reviewed in
the surrounding terrain. The level labels select a one-tile physical height;
they are not interpreted as literal heights. Separate closed decks preserve
the lower paths at the shared-elevation cells.
"""

import hashlib
import json
from pathlib import Path

from PIL import Image

import voxel_building as vb
import voxel_cave_elevation as ce
import voxel_relief_fixes as vf
import voxel_victory_bridge as bridge

LAYOUT = 'LAYOUT_VICTORY_ROAD_1F'
HEIGHT = 16
RECTS = ((18, 17, 6, 2), (27, 17, 9, 2), (4, 25, 8, 2),
         (24, 27, 9, 2), (12, 34, 8, 2))
PATCH = Path(__file__).resolve().parents[1] / 'assets/voxel/caves/victory_1f_bridges.json'


def reviewed_crossings():
    patch = json.loads(PATCH.read_text(encoding='utf-8'))
    if (patch.get('version') != 1 or patch['layout'] != LAYOUT
            or tuple(map(tuple, patch['model_rects'])) != RECTS
            or patch['physical_height_px'] != HEIGHT):
        raise ValueError('Victory Road 1F crossing data changed')
    entry = vf.layout_entry(LAYOUT)
    raw = (Path(vf.ROOT) / entry['blockdata_filepath']).read_bytes()
    if hashlib.sha256(raw).hexdigest() != patch['map_sha256']:
        raise ValueError('Victory Road 1F map changed; review its crossings')
    profile = ce.read_profile(ce.DEFAULT_PROFILE)
    profile['level_heights'][4] = HEIGHT
    cave = ce.layout_from_game(ce.DEFAULT_GAME, LAYOUT, profile)
    found = ce.analyze(cave)['bridges']
    spans = []
    for x, y, width, rows in RECTS:
        span = next(s for s in found if (x, y) in map(tuple, s['cells']))
        if (set(map(tuple, span['cells'])) != {(a, b) for b in range(y, y + rows)
                                              for a in range(x, x + width)}
                or span['deck_level'] != 4):
            raise ValueError(f'Victory Road 1F bridge at {x},{y} changed')
        spans.append(span)
    return patch, spans


def model_name(index):
    return f'victory_1f_bridge_{index}'


def deck_table(names=None):
    _, spans = reviewed_crossings()
    return [(LAYOUT, *item['cell'], item['top_px'], item['bottom_px'], item['gate'], 1)
            for index, span in enumerate(spans) if names is None or model_name(index) in names
            for item in span['proposed_deck_cells']]


class GroundBacking:
    """Tile the cave floor below the landings without duplicate surfaces."""

    def __init__(self, rect, claimed):
        self.rect, self.claimed = rect, claimed

    def emit(self, mesh):
        x0, y0, width, rows = self.rect
        v0, v1 = (rows + 1) * 16 + .01, (rows + 2) * 16 - .01
        for z in range(-2, rows + 4):
            for x in range(-2, width + 2):
                if (x0 + x, y0 + z) in self.claimed:
                    continue
                xa, xb, za, zb = x * 16, (x + 1) * 16, z * 16, (z + 1) * 16
                mesh.poly([(xa, -4, za, .01, v0), (xb, -4, za, 15.99, v0),
                           (xb, -4, zb, 15.99, v1), (xa, -4, zb, .01, v1)],
                          vb.SHADE_ART, 'floor.backing')


def build_models(only=None):
    reviewed_crossings()
    layout = vb.LayoutArt(LAYOUT)
    models, claimed = [], set()
    for index, (x, y, width, rows) in enumerate(RECTS):
        name = model_name(index)
        if only and not name.startswith(only):
            continue
        art = Image.new('RGBA', (width * 16, (rows + 2) * 16))
        for cy in range(rows):
            for cx in range(width):
                art.paste(layout.cell_image(layout.metatile(x + cx, y + cy)), (cx * 16, cy * 16))
        for cx in range(width):
            art.paste(layout.cell_image(0x219), (cx * 16, rows * 16))
            art.paste(layout.cell_image(0x201), (cx * 16, (rows + 1) * 16))
        rect = (x, y, width, rows)
        shapes = [bridge.PhysicalDeck(width, rows, HEIGHT),
                  bridge.LandingEnds(width, rows, HEIGHT), GroundBacking(rect, claimed.copy())]
        model = vb.Model(name, art, shapes, (width, rows), 0x201)
        model.spec = {'name': name, 'layout': LAYOUT, 'rect': rect, 'ground': [0x201],
                      'placed': [(LAYOUT, x, y, 0x201)], 'physical_bridge': True,
                      'deck_height_px': HEIGHT}
        model.layout = layout
        model.owned = {(a, b) for b in range(rows) for a in range(width)}
        model.live = []
        models.append(model)
        claimed.update((x + a, y + b) for b in range(-2, rows + 4)
                       for a in range(-2, width + 2))
    return models


def apply_relief(terrain, selected=None):
    if selected is not None and LAYOUT not in selected:
        return False
    patch, _ = reviewed_crossings()
    lid = vf.layout_index(LAYOUT)
    if lid not in terrain['layouts']:
        return False
    cells, cuts, depths = terrain['layouts'][lid]['cells'], terrain['cuts'], terrain['depths']
    for item in patch['cells']:
        x, y = item['cell']
        # A fresh solve with the bridge models installed can retain a few
        # low rock pixels that the earlier complete pack omitted. Accept
        # only the explicitly reviewed alternative grids, never an arbitrary
        # changed preimage.
        expected = [item['before'], *item.get('alternate_before', [])]
        if cells.get((x, y)) not in expected or depths.get((lid, x, y)) != item['before_depth']:
            raise ValueError(f'{LAYOUT} {x},{y}: relief changed; review the crossings')
    for item in patch['cuts']:
        x, y = item['cell']
        if cuts.get((lid, x, y)) != item['before']:
            raise ValueError(f'{LAYOUT} {x},{y}: stair cut changed; review the crossings')
    for item in patch['cells']:
        x, y = item['cell']
        for target, key, value in ((cells, (x, y), item['after']),
                                   (depths, (lid, x, y), item['after_depth'])):
            if value is None:
                target.pop(key, None)
            else:
                target[key] = value
    for item in patch['cuts']:
        x, y = item['cell']
        if item['after'] is None:
            cuts.pop((lid, x, y), None)
        else:
            cuts[(lid, x, y)] = item['after']
    return True


def apply_relief_file(path, selected=None):
    path = Path(path)
    terrain = vf.parse(path.read_bytes())
    if apply_relief(terrain, selected):
        path.write_bytes(vf.pack(terrain))
        print('Victory Road 1F: five physical bridges and their landings')
