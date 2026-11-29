"""The Route 119 Weather Institute, rebuilt from its original map artwork.

The source art includes the cliff, a tree and a sign. Only the building's
pixels are owned by the model; the ordinary placement patches retain the rest.
Its roof, two rounded wings, front wall and instruments are real geometry.
"""
import hashlib
import math
import struct

from PIL import Image

import voxel_building as vb

LAYOUT = 'LAYOUT_ROUTE119'
RECT = (1, 26, 11, 8)
ROWS = 128
# The drawn facade extends over walkable entrance cells. Put the physical
# building behind those cells while keeping its original facade texture.
DEPTH_SHIFT = 24
# This model masks shared artwork and depends on the doorway's walkable
# footprint. A changed map or palette needs an artist's review, not a guess.
EXPECTED_BLOCKS_SHA256 = '82a652dfb107310ee813fe50a294ec2274e7f59e7994cfd161974b146f1aa3af'
EXPECTED_ART_SHA256 = '4b34cef39ad1a172a9ffbab8886d815c38404496039586c699ceda5f8698bd14'
# Cells that actually contain building pixels. The cliff at each end of the
# upper row and the nearby tree, sign and path must stay independent terrain.
OWNED = ({(i, 0) for i in range(1, 10)}
         | {(i, j) for j in range(1, 6) for i in range(11)}
         | {(i, 6) for i in range(1, 11)}
         | {(i, 7) for i in range(3, 8)})
# Only the cells on the sloping rock behind the roof need their relief kept.
# On the level lawn, ordinary model ground/patches remove the flat artwork.
BARE_CLIFF = {(i, 0) for i in range(1, 10)} | {(i, 1) for i in range(8, 11)}

# Colours in the building's tiles. The green tree/grass and reddish cliff use
# other colours, even where their artwork shares a metatile with the building.
BUILDING_COLOURS = {
    (189, 164, 131), (230, 213, 172), (65, 74, 106), (123, 123, 123),
    (246, 238, 189), (123, 197, 222), (255, 255, 255), (106, 106, 197),
    (189, 230, 238), (172, 180, 197), (230, 255, 255),
}


class TextureBand:
    """Move a part's texture coordinates to an independent atlas band."""
    def __init__(self, part, visible, hidden=None):
        self.part, self.visible = part, visible
        self.hidden = visible if hidden is None else hidden
        self.name = getattr(part, 'name', 'weather_part')

    def emit(self, mesh):
        temp = vb.Mesh()
        self.part.emit(temp)
        for tri, shade, tag in temp.tris:
            offset = ROWS * (self.hidden if '~behind' in tag else self.visible)
            mesh.tri(*[(x, y, z, u, v + offset) for x, y, z, u, v in tri],
                     shade=shade, tag=tag)


class MoveBehindEntrance:
    """Move geometry north of the walkable approach without changing its UVs."""
    def __init__(self, part):
        self.part = part
        self.name = getattr(part, 'name', 'weather_part')

    def emit(self, mesh):
        temp = vb.Mesh()
        self.part.emit(temp)
        for tri, shade, tag in temp.tris:
            mesh.tri(*[(x, y, z - DEPTH_SHIFT, u, v) for x, y, z, u, v in tri],
                     shade=shade, tag=tag)


class RoofPod:
    """A shallow, closed octagonal instrument platform on the roof."""
    def __init__(self, cx, cz):
        self.cx, self.cz = cx, cz

    def emit(self, mesh):
        ring = [(self.cx + 23 * math.cos(2 * math.pi * i / 12),
                 self.cz + 16 * math.sin(2 * math.pi * i / 12)) for i in range(12)]
        # The reserved flat-colour texel is part of the building's art.
        def p(x, y, z):
            return (x, y, z, 2.5, ROWS + 2.5)
        top = [p(x, 66, z) for x, z in ring]
        for i in range(1, len(top) - 1):
            vb.PlanPrism._tri(mesh, (top[0], top[i], top[i + 1]), (0, 1, 0),
                              vb.SHADE_ART, 'weather.pod.top~clamp')
        for i, (xa, za) in enumerate(ring):
            xb, zb = ring[(i + 1) % len(ring)]
            nx, nz = zb - za, xa - xb
            q = (p(xa, 64, za), p(xb, 64, zb), p(xb, 66, zb), p(xa, 66, za))
            for tri in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
                vb.PlanPrism._tri(mesh, tri, (nx, 0, nz), vb.SHADE_WEST,
                                  'weather.pod.side~clamp')


class EntranceSteps:
    """Three shallow, solid treads in front of the institute's doorway.

    Coordinates are before MoveBehindEntrance: the resulting stairs run
    from z=96 to z=108, and meet the floor at the player's warp-tile anchor.
    Their faces sample the original doorway's light and dark stair pixels.
    """
    name = 'weather.steps'
    tiers = ((120, 124, 6), (124, 128, 4), (128, 132, 2))

    @staticmethod
    def point(x, y, z, fallback):
        row = z - y
        # Outside the original 8-pixel stair drawing, continue its own
        # light tread and darker riser colours instead of stretching art.
        if row > 120:
            row = fallback
        else:
            row = min(119.99, max(112.01, row))
        return (x, y, z, min(95.99, max(80.01, x)), ROWS + row)

    def emit(self, mesh):
        def face(points, normal, shade, tag, fallback):
            q = [self.point(x, y, z, fallback) for x, y, z in points]
            for tri in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
                vb.PlanPrism._tri(mesh, tri, normal, shade, tag)

        for index, (back, front, height) in enumerate(self.tiers):
            lower = self.tiers[index + 1][2] if index + 1 < len(self.tiers) else 0
            face(((80, height, back), (96, height, back),
                  (96, height, front), (80, height, front)),
                 (0, 1, 0), vb.SHADE_ART, 'weather.steps.tread~proj', 112.5)
            face(((80, lower, front), (96, lower, front),
                  (96, height, front), (80, height, front)),
                 (0, 0, 1), vb.SHADE_ART, 'weather.steps.riser~proj', 113.5)
            for x, nx, shade in ((80, -1, vb.SHADE_WEST), (96, 1, vb.SHADE_EAST)):
                face(((x, 0, back), (x, 0, front),
                      (x, height, front), (x, height, back)),
                     (nx, 0, 0), shade, 'weather.steps.side~behind~proj', 113.5)


class InstrumentDome:
    """A closed dome: its back repeats its own drawing, not clear pixels."""
    def __init__(self, name, cx, cz, rx, rz, h, seg, rings):
        self.name, self.cx, self.cz = name, cx, cz
        self.rx, self.rz, self.h = rx, rz, h
        self.seg, self.rings = seg, rings

    def emit(self, mesh):
        def point(k, i, back):
            phi = math.pi * k / (2 * self.rings)
            angle = 2 * math.pi * i / self.seg
            x = self.cx + self.rx * math.cos(phi) * math.cos(angle)
            z = self.cz + self.rz * math.cos(phi) * math.sin(angle)
            y = 66 + self.h * math.sin(phi)
            # At the rear, turn the front drawing round the dome, so the
            # unpainted side has the same material and an opaque silhouette.
            sampled_z = 2 * self.cz - z if back else z
            return (x, y, z, x, sampled_z - y)
        for k in range(self.rings):
            for i in range(self.seg):
                back = math.sin(2 * math.pi * (i + .5) / self.seg) < 0
                a, b = point(k, i, back), point(k, i + 1, back)
                c, d = point(k + 1, i + 1, back), point(k + 1, i, back)
                tag = self.name + ('.back~behind~proj' if back else '~proj')
                if k == self.rings - 1:
                    mesh.tri(a, b, c, vb.SHADE_ART, tag)
                else:
                    mesh.poly((a, b, c, d), vb.SHADE_ART, tag)


def _building_pixels(art):
    """The drawing's own pixels, excluding the cliff, tree and sign."""
    out = Image.new('RGBA', art.size, (0, 0, 0, 0))
    src, dst = art.load(), out.load()
    for v in range(ROWS):
        for u in range(art.width):
            c = src[u, v]
            if c[3] >= 128 and c[:3] in BUILDING_COLOURS and not (u >= 128 and v >= 112):
                dst[u, v] = c
    return out


def shifted_reference(model):
    """The original drawing at the model's deliberately shifted depth."""
    out = Image.new('RGBA', model.art.size, (0, 0, 0, 0))
    out.paste(model.art.crop((0, DEPTH_SHIFT, 176, ROWS)), (0, 0))
    return out


def parts(art):
    """Return the mesh and its four-band texture for the building exporter."""
    if art.size != (176, ROWS):
        raise ValueError('Weather Institute drawing dimensions changed')
    layout = vb.LayoutArt(LAYOUT)
    x0, y0, width, height = RECT
    blocks = [layout.blocks[y * layout.w + x]
              for y in range(y0, y0 + height) for x in range(x0, x0 + width)]
    encoded = struct.pack('<%dH' % len(blocks), *blocks)
    if hashlib.sha256(encoded).hexdigest() != EXPECTED_BLOCKS_SHA256:
        raise ValueError('Weather Institute map cells changed; review its footprint')
    if hashlib.sha256(art.tobytes()).hexdigest() != EXPECTED_ART_SHA256:
        raise ValueError('Weather Institute artwork changed; review its pixel mask')
    own = _building_pixels(art)
    body = own.copy()
    bp, op = body.load(), own.load()

    # The west wing is hidden by tree artwork in the map. Continue the
    # symmetrical glass from the unobscured east wing behind that tree.
    for v in range(80, 112):
        for u in range(8, 48):
            if op[u, v][3] < 128:
                bp[u, v] = op[175 - u, v]

    # The top is a real roof, rather than a second flat copy of the domes.
    # Continue the central roof's repeated courses beneath their platforms.
    for v in range(0, 56):
        for u in range(8, 168):
            bp[u, v] = op[64 + (u - 64) % 8, 16 + v % 8]
    # Uniform cream reserved outside the model's plan, for the pod mesh.
    for v in range(ROWS):
        for u in range(8):
            bp[u, v] = (230, 213, 172, 255)

    domes = Image.new('RGBA', own.size, (0, 0, 0, 0))
    dp = domes.load()
    # The white roof domes, then the smaller instruments in front of them.
    for cx, cy, rx, ry in ((32, 20, 14, 14), (144, 20, 14, 14),
                           (18, 40, 7, 7), (32, 40, 6, 6),
                           (144, 40, 6, 6), (158, 40, 7, 7)):
        for v in range(max(0, cy - ry - 1), min(ROWS, cy + ry + 2)):
            for u in range(max(0, cx - rx - 1), min(art.width, cx + rx + 2)):
                if ((u + .5 - cx) / rx) ** 2 + ((v + .5 - cy) / ry) ** 2 <= 1.1:
                    dp[u, v] = op[u, v]

    grown_body = vb.Mound.with_ring(body, ()).crop((0, 2 * ROWS, art.width, 3 * ROWS))
    grown_domes = vb.Mound.with_ring(domes, ()).crop((0, 2 * ROWS, art.width, 3 * ROWS))
    # The body's rear uses central facade columns, while the domes' backs
    # use only these side regions. They can share one opaque backing band.
    for x0, x1 in ((0, 48), (128, 176)):
        grown_body.paste(grown_domes.crop((x0, 0, x1, 52)), (x0, 0))
    tex = Image.new('RGBA', (art.width, 4 * ROWS), (0, 0, 0, 0))
    for i, band in enumerate((own, body, domes, grown_body)):
        tex.paste(band, (0, i * ROWS))

    # The facade stands at its drawn front; its rounded wings return toward
    # the cliff, and the roof has real depth instead of lying on the map.
    plan = [(8, 64), (168, 64), (168, 88), (166, 98), (160, 104),
            (148, 108), (128, 112), (128, 120), (48, 120), (48, 112),
            (28, 108), (16, 104), (10, 98), (8, 88)]
    body_part = vb.PlanPrism('weather.building', plan, 0, 64, (64, 72, 104))
    result = [TextureBand(body_part, 1, 3), RoofPod(32, 88), RoofPod(144, 88),
              EntranceSteps()]
    for cx in (32, 144):
        result.append(TextureBand(InstrumentDome('weather.dome', cx, 88, 14, 12, 13,
                                                  seg=16, rings=4), 2, 3))
    for cx, radius in ((18, 7), (32, 6), (144, 6), (158, 7)):
        result.append(TextureBand(InstrumentDome('weather.instrument', cx, 106, radius,
                                                  4, 5, seg=12, rings=3), 2, 3))
    return [MoveBehindEntrance(part) for part in result], tex
