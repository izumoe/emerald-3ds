"""The remaining Victory Road basement bridges and their approaches.

The existing north B1F bridge remains two tiles high. Its disconnected east
crossing and the B2F pair use a one-tile height, with separate bridge decks
over their lower paths. B2F's original water and Surf cells remain untouched.
"""

import hashlib
import json
from pathlib import Path

from PIL import Image

import voxel_building as vb
import voxel_cave_elevation as ce
import voxel_relief_fixes as vf
import voxel_victory_bridge as bridge

HEIGHT = 16
ROOT = Path(__file__).resolve().parents[1] / 'assets/voxel/caves'
FLOORS = {
    'LAYOUT_VICTORY_ROAD_B1F': ('victory_b1f_east.json', ((35, 15, 6, 2),)),
    'LAYOUT_VICTORY_ROAD_B2F': ('victory_b2f_bridges.json', ((30, 18, 9, 2), (9, 19, 10, 2))),
}


def model_name(layout, index):
    return f'victory_{"b1f_east" if layout.endswith("B1F") else "b2f"}_bridge_{index}'


def reviewed_crossings(layout):
    filename, rects = FLOORS[layout]
    patch = json.loads((ROOT / filename).read_text(encoding='utf-8'))
    if (patch.get('version') != 1 or patch['layout'] != layout
            or tuple(map(tuple, patch['model_rects'])) != rects
            or patch['physical_height_px'] != HEIGHT):
        raise ValueError(f'{layout}: crossing data changed')
    entry = vf.layout_entry(layout)
    raw = (Path(vf.ROOT) / entry['blockdata_filepath']).read_bytes()
    if hashlib.sha256(raw).hexdigest() != patch['map_sha256']:
        raise ValueError(f'{layout}: map changed; review the crossings')
    profile = ce.read_profile(ce.DEFAULT_PROFILE)
    profile['level_heights'][4] = HEIGHT
    cave = ce.layout_from_game(ce.DEFAULT_GAME, layout, profile)
    found = ce.analyze(cave)['bridges']
    spans = []
    for x, y, width, rows in rects:
        span = next(s for s in found if (x, y) in map(tuple, s['cells']))
        if (set(map(tuple, span['cells'])) != {(a, b) for b in range(y, y + rows)
                                              for a in range(x, x + width)}
                or span['deck_level'] != 4):
            raise ValueError(f'{layout}: bridge at {x},{y} changed')
        spans.append(span)
    return patch, spans


def deck_table(names=None):
    result = []
    for layout in FLOORS:
        _, spans = reviewed_crossings(layout)
        result += [(layout, *item['cell'], item['top_px'], item['bottom_px'], item['gate'], 1)
                   for index, span in enumerate(spans)
                   if names is None or model_name(layout, index) in names
                   for item in span['proposed_deck_cells']]
    return result


class EastBacking:
    """Ground below the extra B1F landing corners, below normal cave floor."""

    def __init__(self, width, rows):
        self.width, self.rows = width, rows

    def emit(self, mesh):
        v0, v1 = (self.rows + 1) * 16 + .01, (self.rows + 2) * 16 - .01
        for z in range(-4, self.rows + 5):
            for x in range(-4, self.width + 4):
                xa, xb, za, zb = x * 16, (x + 1) * 16, z * 16, (z + 1) * 16
                mesh.poly([(xa, -4, za, .01, v0), (xb, -4, za, 15.99, v0),
                           (xb, -4, zb, 15.99, v1), (xa, -4, zb, .01, v1)],
                          vb.SHADE_ART, 'floor.backing')


def build_models(only=None):
    models = []
    for name, (_, rects) in FLOORS.items():
        selected = [(i, rect) for i, rect in enumerate(rects)
                    if not only or model_name(name, i).startswith(only)]
        if not selected:
            continue
        reviewed_crossings(name)
        layout = vb.LayoutArt(name)
        for index, (x, y, width, rows) in selected:
            art = Image.new('RGBA', (width * 16, (rows + 2) * 16))
            for cy in range(rows):
                for cx in range(width):
                    art.paste(layout.cell_image(layout.metatile(x + cx, y + cy)), (cx * 16, cy * 16))
            for cx in range(width):
                art.paste(layout.cell_image(0x219), (cx * 16, rows * 16))
                art.paste(layout.cell_image(0x201), (cx * 16, (rows + 1) * 16))
            backing = EastBacking(width, rows) if name.endswith('B1F') else bridge.GroundBacking(width, rows)
            shapes = [bridge.PhysicalDeck(width, rows, HEIGHT),
                      bridge.LandingEnds(width, rows, HEIGHT), backing]
            model = vb.Model(model_name(name, index), art, shapes, (width, rows), 0x201)
            model.spec = {'name': model.name, 'layout': name, 'rect': (x, y, width, rows),
                          'ground': [0x201], 'placed': [(name, x, y, 0x201)],
                          'physical_bridge': True, 'deck_height_px': HEIGHT}
            model.layout = layout
            model.owned = {(a, b) for b in range(rows) for a in range(width)}
            model.live = []
            models.append(model)
    return models


def apply_relief(terrain, selected=None):
    changed = []
    for layout in FLOORS:
        if selected is not None and layout not in selected:
            continue
        patch, _ = reviewed_crossings(layout)
        lid = vf.layout_index(layout)
        if lid not in terrain['layouts']:
            continue
        cells, cuts, depths = terrain['layouts'][lid]['cells'], terrain['cuts'], terrain['depths']
        for item in patch['cells']:
            x, y = item['cell']
            expected = [item['before'], *item.get('alternate_before', [])]
            if cells.get((x, y)) not in expected or depths.get((lid, x, y)) != item['before_depth']:
                raise ValueError(f'{layout} {x},{y}: relief changed; review the crossing')
        for item in patch['cuts']:
            x, y = item['cell']
            if cuts.get((lid, x, y)) != item['before']:
                raise ValueError(f'{layout} {x},{y}: stair cut changed; review the crossing')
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
        changed.append(layout)
    return changed


def apply_relief_file(path, selected=None):
    path = Path(path)
    terrain = vf.parse(path.read_bytes())
    changed = apply_relief(terrain, selected)
    if changed:
        path.write_bytes(vf.pack(terrain))
        print('Victory Road: east B1F and both B2F crossings')
