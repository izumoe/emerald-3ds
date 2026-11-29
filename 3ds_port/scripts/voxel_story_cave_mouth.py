#!/usr/bin/env python3
"""Recessed mouths for story-controlled and late-game cave entrances.

The sealed ruins and the Magma Hideout switch their two tiles in game. Both
states get models, each guarded by the live upper metatile. The relief under
both states is flattened to the path's height in relief_fixes.json.
"""
from PIL import Image
import voxel_building as vb
import voxel_cave_mouth as cave

REGI = [('LAYOUT_ROUTE105', 9, 19, 0x124),
        ('LAYOUT_ROUTE111', 29, 86, 0x121),
        ('LAYOUT_ROUTE111_NO_MIRAGE_TOWER', 29, 86, 0x121),
        ('LAYOUT_ROUTE120', 7, 54, 0x001)]
MAGMA = [('LAYOUT_JAGGED_PASS', 16, 17, 0x271)]
STYLES = {
    'regi_open': {'base': 'granite', 'placed': REGI, 'when': (0, 0, 0x064)},
    'regi_closed': {'base': 'granite', 'placed': REGI, 'when': (0, 0, 0x07c),
                    'closed_tiles': (0x07c, 0x091)},
    'magma_open': {'base': 'fiery', 'placed': MAGMA, 'when': (0, 0, 0x256)},
    'magma_closed': {'base': 'fiery', 'placed': MAGMA, 'when': (0, 0, 0x274),
                     'closed_tiles': (0x274, 0x274)},
    'sky_pillar': {'base': 'granite',
                   'placed': [('LAYOUT_SKY_PILLAR_OUTSIDE', 17, 12, 0x124)]},
    # Keep the grass-backed reference art, but only place this on the west
    # map: the east map's atlas is already full and repacking it damages a
    # nearby roof's texture.
    'artisan': {'base': 'standard',
                'reference': ('LAYOUT_ROUTE116', 47, 7, 0x001),
                'placed': [('LAYOUT_BATTLE_FRONTIER_OUTSIDE_WEST', 39, 54, 0x071)]},
}


class ClosedWall:
    """Stand the two closed-state rock tiles at the mouth's front plane."""

    def emit(self, mesh):
        mesh.poly([(0, 32, 32, 0, 0), (16, 32, 32, 16, 0),
                   (16, 0, 32, 16, 32), (0, 0, 32, 0, 32)],
                  vb.SHADE_ART, 'closed_mouth~proj')


def parts_art(art, style):
    """Verify each explicit placement and build its open or closed artwork."""
    if art.size != (16, 32):
        raise ValueError('story cave mouth reference must be one by two tiles')
    config = STYLES[style]
    tiles = cave.STYLES[config['base']]['tiles']
    reference_open = reference_closed = None
    for lid, x, y, _ in config['placed']:
        layout = vb.LayoutArt(lid)
        if (layout.metatile(x, y), layout.metatile(x, y + 1)) != tiles:
            raise ValueError(f'{lid} {x},{y}: cave mouth tiles changed')
        opened = tuple(layout.cell_image(t).convert('RGBA').tobytes() for t in tiles)
        if reference_open is None:
            reference_open = opened
        elif opened != reference_open:
            raise ValueError(f'{lid} {x},{y}: cave mouth artwork changed')
        if 'closed_tiles' in config:
            closed = tuple(layout.cell_image(t).convert('RGBA').tobytes()
                           for t in config['closed_tiles'])
            if reference_closed is None:
                reference_closed = closed
            elif closed != reference_closed:
                raise ValueError(f'{lid} {x},{y}: closed cave artwork changed')
    if 'closed_tiles' not in config:
        return cave.style_parts_art(art, config['base'])
    lid = config['placed'][0][0]
    layout = vb.LayoutArt(lid)
    closed_art = Image.new('RGBA', (16, 32))
    for i, tile in enumerate(config['closed_tiles']):
        closed_art.paste(layout.cell_image(tile), (0, i * 16))
    return [ClosedWall()], closed_art


def parts_for(style):
    """A builder callback for voxel_building_specs.py."""
    def build(art):
        return parts_art(art, style)
    return build
