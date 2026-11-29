"""The Mt. Pyre summit's three stones and altar, in their original cells.

Each stone has a closed back so it remains solid in the story camera's
orbits. The original pixels cover the fronts, and grown copies of those
pixels texture the unseen backs. Neither the events nor the open ground in
front of the altar are part of the model.
"""

from PIL import Image

import voxel_building as vb

LAYOUT = 'LAYOUT_MT_PYRE_SUMMIT'
RECT = (22, 2, 3, 3)
TILES = (0x001, 0x32a, 0x001,
         0x32a, 0x001, 0x32a,
         0x32c, 0x32d, 0x32e)


class TranslatedStone:
    """Move a closed stone and its texture band into the shared atlas."""

    def __init__(self, part, x, z, u, v):
        self.part, self.x, self.z, self.u, self.v = part, x, z, u, v

    def emit(self, mesh):
        local = vb.Mesh()
        self.part.emit(local)
        for triangle, shade, tag in local.tris:
            points = tuple((x + self.x, y, z + self.z, u + self.u, v + self.v)
                           for x, y, z, u, v in triangle)
            mesh.tri(*points, shade, tag)


def drawing(model):
    """Judge the visible drawing, not the hidden-face texture bands."""
    result = Image.new('RGBA', model.art.size)
    result.paste(model.art.crop((0, 0, 48, 48)), (0, 0))
    return result


def parts_art(art):
    layout = vb.LayoutArt(LAYOUT)
    actual = tuple(layout.metatile(x, y) for y in range(2, 5) for x in range(22, 25))
    if actual != TILES or art.size != (48, 48):
        raise ValueError('Mt. Pyre summit altar artwork changed; review its model')
    texture = Image.new('RGBA', (48, 96))
    texture.paste(art, (0, 0))
    parts = []
    for name, x, z, u in (('back', 16, 0, 0), ('left', 0, 16, 16),
                          ('right', 32, 16, 32)):
        tile = art.crop((x, z, x + 16, z + 16))
        grown = vb.Mound.with_ring(tile, ())
        texture.paste(grown, (u, 48))
        # The old shallow domes looked like rocks lying behind a tall fence.
        # A taller, narrower section keeps the drawn silhouette while making
        # each memorial read as an upright stone from the story camera.
        stone = vb.Mound('stone_' + name, grown, rise=3.0, step=2, back_steps=4, rows=16)
        parts.append(TranslatedStone(stone, x, z, u, 48))
    # Keep the altar low enough for all three stones to remain visible.
    parts.append(vb.PlanPrism('altar', [(0, 40), (48, 40), (48, 48), (0, 48)],
                              0, 8, (16, 31, 46)))
    return parts, texture


def spec():
    return {'name': 'mt_pyre_summit_altar', 'layout': LAYOUT, 'rect': RECT,
            'ground': [0x001], 'placed': [(LAYOUT, 22, 2, 0x001)],
            'parts_art': parts_art, 'drawing': drawing}


def marker_parts(art):
    """A low solid memorial, with its own art on its visible faces.

    The grown texture supplies opaque sides and backs for camera orbits.
    The original drawing remains the reference in the normal projection.
    """
    texture = vb.Mound.with_ring(art, ())
    body = vb.PlanPrism('marker', [(0, 8), (16, 8), (16, 16), (0, 16)],
                        0, 8, (4, 12, 16))
    return [vb.Grown(body, 32)], texture


def marker_drawing(model):
    result = Image.new('RGBA', model.art.size)
    result.paste(model.art.crop((0, 0, 16, 16)), (0, 0))
    return result


def marker_specs():
    """Model the summit's white, ochre and blue markers, preserving ground."""
    layout = vb.LayoutArt(LAYOUT)
    result = []
    for tile, expected in ((0x32b, 2), (0x324, 14), (0x325, 18)):
        points = [(x, y) for y in range(layout.h) for x in range(layout.w)
                  if layout.metatile(x, y) == tile]
        if len(points) != expected or any(((layout.blocks[y * layout.w + x] >> 10) & 3) == 0
                                          for x, y in points):
            raise ValueError(f'Mt. Pyre marker {tile:03x} placements changed; review them')
        x, y = points[0]
        result.append({
            'name': f'pyre_summit_marker_{tile:03x}', 'layout': LAYOUT,
            'rect': (x, y, 1, 1), 'owned': {(0, 0)}, 'ground': [0x001, 0x00d],
            'parts_art': marker_parts, 'drawing': marker_drawing,
            'quads': {(0, 0): 15},
            'at': [(LAYOUT, px, py) for px, py in points],
        })
    return result
