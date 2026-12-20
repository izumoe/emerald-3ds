"""Mt. Chimney's meteorite machine and the rock immediately behind it.

The machine occupies two drawn cells: its top is painted over a sloping
crater tile, while its foot is on the ledge.  Its independent model owns no
terrain cells; the four guarded cut records below give the cliff clean rock
art instead of stretching the machine down the crater.
"""

from pathlib import Path

from PIL import Image

import voxel_building as vb
import voxel_relief_fixes as vf

LAYOUT = 'LAYOUT_MT_CHIMNEY'


class CraterBacking:
    """Rock beneath the two exposed cliff joins, below the walkable ledges.

    Coordinates are relative to the low lava-level anchor at (16, 7).
    The upper patch is restricted to blocked rock; the lower patch stays
    below the lava and adjoining floor. Neither claims or alters map tiles.
    """
    def emit(self, mesh):
        for y, zs, xs in ((-4, range(2, 8), range(-4, 2)),
                          (8, range(1, 7), range(-4, -1))):
            for z in zs:
                for x in xs:
                    xa, xb, za, zb = x * 16, (x + 1) * 16, z * 16, (z + 1) * 16
                    mesh.poly([(xa, y, za, 0, 0), (xb, y, za, 16, 0),
                               (xb, y, zb, 16, 16), (xa, y, zb, 0, 16)],
                              vb.SHADE_ART, 'crater.backing')


class CraterEastBacking:
    """A separate, nearby anchor keeps the far rim in the correct chunk."""
    def emit(self, mesh):
        for z in range(-3, 5):
            for x in range(-1, 4):
                xa, xb, za, zb = x * 16, (x + 1) * 16, z * 16, (z + 1) * 16
                mesh.poly([(xa, -4, za, 0, 0), (xb, -4, za, 16, 0),
                           (xb, -4, zb, 16, 16), (xa, -4, zb, 0, 16)],
                          vb.SHADE_ART, 'crater.backing.east')


def crater_backing_spec():
    layout = vb.LayoutArt(LAYOUT)
    if layout.metatile(16, 7) != 0x2bd:
        raise ValueError('Mt. Chimney crater anchor changed; review its backing')
    return {'name': 'mt_chimney_crater_backing', 'layout': LAYOUT,
            'rect': (16, 7, 1, 1), 'ground': [0x271], 'owned': set(),
            'placed': [(LAYOUT, 16, 7, 0x271)],
            'art': layout.cell_image(0x272).convert('RGBA'),
            'parts': lambda: [CraterBacking()], 'exact': []}


def crater_east_backing_spec():
    layout = vb.LayoutArt(LAYOUT)
    if layout.metatile(23, 7) != 0x2bd:
        raise ValueError('Mt. Chimney east crater anchor changed; review its backing')
    return {'name': 'mt_chimney_crater_backing_east', 'layout': LAYOUT,
            'rect': (23, 7, 1, 1), 'ground': [0x271], 'owned': set(),
            'placed': [(LAYOUT, 23, 7, 0x271)],
            'art': layout.cell_image(0x272).convert('RGBA'),
            'parts': lambda: [CraterEastBacking()], 'exact': []}


def machine_parts(_unused):
    layout = vb.LayoutArt(LAYOUT)
    if (layout.metatile(14, 5), layout.metatile(14, 6)) != (0x355, 0x304):
        raise ValueError('Mt. Chimney machine artwork changed; review its model')
    upper = layout.cell_image(0x355).convert('RGBA')
    rock = layout.cell_image(0x31c).convert('RGBA')
    lower = layout.cell_image(0x304).convert('RGBA')
    art = Image.new('RGBA', (16, 32))
    for y in range(8, 16):
        for x in range(16):
            pixel = upper.getpixel((x, y))
            if pixel != rock.getpixel((x, y)) and pixel[:3] not in {(98, 16, 0), (131, 49, 32)}:
                art.putpixel((x, y), pixel)
    art.paste(lower, (0, 16))
    body = vb.PlanPrism('base', [(0, 22), (16, 22), (16, 32), (0, 32)],
                        0, 12, (1, 3, 32), open_top=True)
    vessel = vb.ProjDome('vessel', 8, 27, 9.5, 10, 12, y0=12, seg=12, rings=3)
    return [vb.Grown(body, 64), vb.Grown(vessel, 64)], vb.Mound.with_ring(art, ())


def machine_spec():
    return {'name': 'mt_chimney_meteorite_machine', 'layout': LAYOUT,
            'rect': (14, 5, 1, 2), 'ground': [0x271], 'owned': set(),
            'placed': [(LAYOUT, 14, 5, 0x271)], 'parts_art': machine_parts,
            'exact': [(0, 0, 16, 32)]}


# The machine's own metatiles: its top (ground) and its face (wall). The
# terraces' cut draws the crater behind it from the drawing's tiles, which
# includes the machine's: on a cut they show the machine's art stretched down
# the cliff, so those two give way to the clean cliff metatile.
MACHINE_TILES = (0x355, 0x304)
CLEAN_CLIFF = 0x31c


def apply_relief(relief, selected=None):
    if selected is not None and LAYOUT not in selected:
        return
    entry = vf.layout_entry(LAYOUT)
    blocks = vf.blocks(entry)
    for x, y, tile in ((14, 5, 0x355), (14, 6, 0x304),
                       (14, 7, 0x271), (14, 8, 0x274)):
        if blocks[y * entry['width'] + x] & 0x3ff != tile:
            raise ValueError(f'{LAYOUT} {x},{y}: crater artwork changed; review machine')
    lid = vf.layout_index(LAYOUT)
    cuts = relief['cuts']
    for y in (5, 6, 7, 8):
        record = cuts.get((lid, 14, y))
        if record is None:
            raise ValueError(f'{LAYOUT} 14,{y}: no cut behind the machine; review crater')
        if record[2] in MACHINE_TILES:
            record[2] = CLEAN_CLIFF
        if record[3] in MACHINE_TILES:
            record[3] = CLEAN_CLIFF


def apply_relief_file(path, selected=None):
    if selected is not None and LAYOUT not in selected:
        return
    path = Path(path)
    relief = vf.parse(path.read_bytes())
    apply_relief(relief, selected)
    path.write_bytes(vf.pack(relief))
    print('Mt. Chimney: clean terrain behind the meteorite machine')
