#!/usr/bin/env python3
"""Projected rock mouth with a recessed, pixel-shaped interior.

The original two-tile artwork remains exact in the normal projection. The
opening has a real back and rock-textured reveal faces at oblique angles.
"""
from PIL import Image, ImageEnhance
import voxel_building as vb

DARK = (0x41, 0x31, 0x41)  # the original general-tileset cave interior
DEPTH = 8  # pixels; shallower at the foot so the back never drops below ground

# Deliberately enumerate the permanent entrances: some apparently identical
# doors, such as Island Cave, are swapped by story scripts and need a separate
# conditional model. Entries are layout, upper-tile x/y, ground metatile.
STYLES = {
    'standard': {
        'tiles': (0x09f, 0x0a7), 'rock': ('LAYOUT_ROUTE116', 0x091),
        'placed': [('LAYOUT_ROUTE116', 47, 7, 0x001),
                   ('LAYOUT_ROUTE116', 65, 9, 0x001),
                   ('LAYOUT_VERDANTURF_TOWN', 8, 0, 0x204),
                   ('LAYOUT_EVER_GRANDE_CITY', 18, 40, 0x001),
                   ('LAYOUT_EVER_GRANDE_CITY', 18, 26, 0x001)],
    },
    'granite': {
        'tiles': (0x064, 0x0a7), 'rock': ('LAYOUT_ROUTE106', 0x091),
        'placed': [('LAYOUT_ROUTE106', 48, 15, 0x124)],
    },
    'fiery': {
        'tiles': (0x256, 0x25e), 'rock': ('LAYOUT_ROUTE112', 0x274),
        'placed': [('LAYOUT_ROUTE112', 11, 35, 0x271),
                   ('LAYOUT_ROUTE112', 22, 9, 0x001)],
    },
    'meteor': {
        'tiles': (0x259, 0x261), 'rock': ('LAYOUT_ROUTE114', 0x265),
        'placed': [('LAYOUT_ROUTE114', 8, 62, 0x241),
                   ('LAYOUT_ROUTE115', 27, 36, 0x241)],
    },
}


def opening_mask(art):
    """Contiguous opening pixels, excluding the rock/threshold underneath."""
    image = art.convert('RGB')
    # Meteor Falls uses the same opening shape in a blue-black palette.
    # Read its interior colour rather than substituting the Rusturf palette.
    dark = image.getpixel((8, 20))
    mask = set()
    for y in range(11, 29):
        xs = [x for x in range(16) if image.getpixel((x, y)) == dark]
        if xs:
            mask.update((x, y) for x in range(min(xs), max(xs) + 1))
    if not mask or not any(y < 16 for _, y in mask) or not any(y >= 16 for _, y in mask):
        raise ValueError('source art does not match the two-tile cave mouth')
    return mask


def rectangles(mask):
    """Tile a binary image with rectangles, joining identical runs vertically."""
    pending = set(mask)
    result = []
    while pending:
        x, y = min(pending, key=lambda p: (p[1], p[0]))
        x1 = x
        while (x1, y) in pending:
            x1 += 1
        y1 = y + 1
        while y1 < 32 and all((xx, y1) in pending for xx in range(x, x1)):
            y1 += 1
        for yy in range(y, y1):
            for xx in range(x, x1):
                pending.remove((xx, yy))
        result.append((x, y, x1, y1))
    return result


def boundary_runs(mask):
    """Merge adjacent contour edges, keeping texture and depth breaks."""
    groups = {}
    for x, y in mask:
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            if (x + dx, y + dy) in mask:
                continue
            if dx:
                key = (dx, dy, x if dx < 0 else x + 1)
                along = y
            else:
                key = (dx, dy, y if dy < 0 else y + 1)
                along = x
            groups.setdefault(key, set()).add(along)
    result = []
    for (dx, dy, fixed), positions in sorted(groups.items()):
        values = sorted(positions)
        start = previous = values[0]
        for value in values[1:] + [None]:
            # The rear surface bends at v=24 and the wall material repeats
            # at v=16; merging across either would interpolate incorrectly.
            split = value is None or value != previous + 1 or (dx and value in (16, 24))
            if split:
                end = previous + 1
                if dx < 0: a, b = (fixed, start), (fixed, end)
                elif dx > 0: a, b = (fixed, end), (fixed, start)
                elif dy < 0: a, b = (end, fixed), (start, fixed)
                else: a, b = (start, fixed), (end, fixed)
                result.append(((dx, dy), a, b))
                start = value
            previous = value
    return result


class RecessedMouth:
    def __init__(self, mask):
        self.mask = mask

    @staticmethod
    def front(x, v):
        # Wall is at local z=32px, with original drawing v = z - height.
        return (x, 32-v, 32, x, v)

    @staticmethod
    def back(x, v):
        depth = min(DEPTH, 32-v)
        # Keep the dark threshold just above the ground to avoid depth-fighting;
        # shifting z by the same amount preserves its projected pixel.
        height = max(0.25, 32-v-depth)
        return (x, height, v+height, x, v)

    def emit(self, mesh):
        total = {(x, y) for y in range(32) for x in range(16)}
        for region, method, label in ((total - self.mask, self.front, 'front'),
                                      (self.mask, self.back, 'back')):
            for x0, y0, x1, y1 in rectangles(region):
                mesh.poly([method(x0,y0),method(x1,y0),method(x1,y1),method(x0,y1)],
                          vb.SHADE_ART, 'mouth.' + label + '~proj')
        # Side and lintel surfaces collapse to the opening contour in the
        # original projection; merge collinear edges to reduce geometry.
        for (dx, dy), a, b in boundary_runs(self.mask):
            fa, fb, ba, bb = self.front(*a), self.front(*b), self.back(*a), self.back(*b)
            da, db = fa[2] - ba[2], fb[2] - bb[2]
            if dx:
                # Along vertical sides, texture rows follow world height.
                # The back is lower as well as deeper, so its v coordinate
                # must advance by the drop to avoid shear and stretching.
                va, vb_ = a[1], b[1]
                pts=[(*fa[:3],16,va),(*fb[:3],16,vb_),
                     (*bb[:3],16+db,vb_+db),(*ba[:3],16+da,va+da)]
            else:
                # Its y/z diagonal has the projected texel density of the
                # original 45-degree artwork: two texels per depth pixel.
                ua, ub = 16 + a[0], 16 + b[0]
                pts=[(*fa[:3],ua,0),(*fb[:3],ub,0),
                     (*bb[:3],ub,2*db),(*ba[:3],ua,2*da)]
            mesh.poly(pts, vb.SHADE_WEST if dx < 0 else vb.SHADE_EAST if dx > 0
                      else vb.SHADE_BACK, 'mouth.reveal')

        # A one-pixel overlap behind the opening prevents background-colour
        # slivers at oblique angles without obscuring the cliff in front.
        expanded = {(x+dx, y+dy) for x, y in self.mask
                    for dx, dy in ((0,0), (-1,0), (1,0), (0,-1), (0,1))
                    if 0 <= x+dx < 16 and 11 <= y+dy < 30}
        for x0, y0, x1, y1 in rectangles(expanded):
            # The back plane bends where its lower edge reaches the ground.
            for v0, v1 in ((y0, min(y1, 24)), (max(y0, 24), y1)):
                if v0 >= v1:
                    continue
                pts = []
                for x, v in ((x0,v0), (x1,v0), (x1,v1), (x0,v1)):
                    _, h, z, _, _ = self.back(x,v)
                    pts.append((x, h-0.01, z-0.01, 8.5, 20.5))
                mesh.poly(pts, vb.SHADE_ART, 'mouth.backstop~clamp')


def style_parts_art(art, style):
    """Build one carefully placed opening style, using its own rock palette."""
    if art.size != (16, 32):
        raise ValueError('cave mouth reference must be one by two tiles')
    config = STYLES[style]
    reference = None
    # Do not silently apply a model if a map revision changes its tiles or
    # a tileset changes the artwork despite retaining the same tile IDs.
    for lid, x, y, _ in config['placed']:
        layout = vb.LayoutArt(lid)
        if (layout.metatile(x, y), layout.metatile(x, y + 1)) != config['tiles']:
            raise ValueError(f'{lid} {x},{y}: cave mouth tiles changed')
        source = tuple(layout.cell_image(tile).convert('RGBA').tobytes()
                       for tile in config['tiles'])
        if reference is None:
            reference = source
        elif source != reference:
            raise ValueError(f'{lid} {x},{y}: cave mouth palette or art changed')
    mask = opening_mask(art)
    out = Image.new('RGBA', (32, 32), (0, 0, 0, 0))
    out.paste(art, (0, 0))
    # A recessed reveal receives less light than the exposed cliff.
    rock_layout, rock_tile = config['rock']
    rock = ImageEnhance.Brightness(vb.LayoutArt(rock_layout).cell_image(rock_tile)).enhance(0.68)
    out.paste(rock, (16, 0))
    out.paste(rock, (16, 16))
    return [RecessedMouth(mask)], out


def parts_art(art):
    """The general-tileset mouth used by Rusturf and Victory Road."""
    return style_parts_art(art, 'standard')


def granite_parts_art(art):
    return style_parts_art(art, 'granite')


def fiery_parts_art(art):
    return style_parts_art(art, 'fiery')


def meteor_parts_art(art):
    return style_parts_art(art, 'meteor')
