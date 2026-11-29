"""Small room-specific meshes whose shapes are not in the source drawing.

Their colours are sampled from the original metatiles. Coordinates passed to
the factories are room pixels; vertices and texture coordinates are local to
the generated model, as in the other interior pieces.
"""

from voxel_building import PlanPrism, SHADE_ART, SHADE_BACK, SHADE_EAST, SHADE_WEST


def _quad(mesh, name, points, normal, uv, shade):
    # One source texel per face avoids pulling neighbouring floor pixels onto
    # the hidden sides of a narrow piece of furniture.
    q = [(x, y, z, uv[0] + 0.5, uv[1] + 0.5) for x, y, z in points]
    for tri in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
        PlanPrism._tri(mesh, tri, normal, shade, name + '~clamp')


def _textured_quad(mesh, name, points, normal, uvs, shade):
    q = [(x, y, z, u, v) for (x, y, z), (u, v) in zip(points, uvs)]
    for tri in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
        PlanPrism._tri(mesh, tri, normal, shade, name + '~clamp')


def _box(mesh, name, x0, z0, x1, z1, y0, y1, top, side):
    _quad(mesh, name + '.top', [(x0,y1,z0),(x1,y1,z0),(x1,y1,z1),(x0,y1,z1)],
          (0,1,0), top, SHADE_ART)
    _quad(mesh, name + '.bottom', [(x0,y0,z0),(x1,y0,z0),(x1,y0,z1),(x0,y0,z1)],
          (0,-1,0), side, SHADE_BACK)
    for a, b, normal, shade in [((x0,z1),(x1,z1),(0,0,1),SHADE_ART),
                                 ((x1,z0),(x0,z0),(0,0,-1),SHADE_BACK),
                                 ((x0,z0),(x0,z1),(-1,0,0),SHADE_WEST),
                                 ((x1,z1),(x1,z0),(1,0,0),SHADE_EAST)]:
        ax, az = a
        bx, bz = b
        _quad(mesh, name + '.side', [(ax,y0,az),(bx,y0,bz),(bx,y1,bz),(ax,y1,az)],
              normal, side, shade)


class AquaSideSofa:
    """A low side-facing seat, back and arms in the Aqua Hideout."""

    def __init__(self, ox, oz):
        self.ox, self.oz = ox, oz

    def emit(self, mesh):
        ox, oz = self.ox, self.oz
        def box(name, bounds, lo, hi, top, side):
            x0, z0, x1, z1 = bounds
            _box(mesh, 'aqua_sofa.' + name, x0 - ox, z0 - oz, x1 - ox, z1 - oz,
                 lo, hi, (top[0] - ox, top[1] - oz), (side[0] - ox, side[1] - oz))
        box('base', (337,140,351,166), 0, 3, (338,165), (338,165))
        box('seat', (337,143,349,160), 3, 5, (340,149), (339,145))
        box('back', (348,137,352,166), 0, 10, (349,145), (350,158))
        box('north_arm', (337,138,348,143), 0, 7, (340,140), (338,143))
        box('south_arm', (337,160,348,166), 0, 7, (340,160), (340,164))


class InstituteChair:
    """A small side-facing office chair, using its own green and dark art."""

    def __init__(self, ox, oz, west):
        self.ox, self.oz, self.west = ox, oz, west

    def emit(self, mesh):
        # The drawing is mirrored for the seats on the other side of a desk.
        # Both fit within their original, walkable single tile.
        def mirror(x):
            return x if self.west else 16 - x

        def box(name, x0, z0, x1, z1, lo, hi, top, side):
            xa, xb = sorted((mirror(x0), mirror(x1)))
            def uv(p):
                u, v = p
                return (u if self.west else 15-u, v)
            _box(mesh, 'institute_chair.' + name, xa, z0, xb, z1, lo, hi,
                 uv(top), uv(side))

        box('foot', 5, 6, 12, 12, 0, 2, (2, 0), (2, 0))
        box('seat_frame', 4, 4, 14, 14, 2, 4, (2, 0), (2, 0))
        box('seat_pad', 5, 5, 13, 13, 4, 6, (7, 6), (7, 12))
        box('back', 1, 4, 4, 13, 2, 10, (2, 2), (2, 0))
        # Both faces of the thin back have upholstery, as seen while the
        # camera moves around the desk.
        for position, normal in ((0.95, -1), (4.05, 1)):
            x = mirror(position)
            _quad(mesh, 'institute_chair.back_pad',
                  [(x,4,5),(x,4,12),(x,9,12),(x,9,5)],
                  ((normal if self.west else -normal,0,0)),
                  ((2 if self.west else 13), 2), SHADE_ART)


class AquaPoolRim:
    """A low rock lip around water; the animated ground stays underneath."""

    def __init__(self, sides):
        self.sides = sides

    def emit(self, mesh):
        if 'n' in self.sides:
            _box(mesh, 'aqua_pool.north', 0, 0, 16, 3, 0, 3, (8, 1), (8, 1))
            _textured_quad(mesh, 'aqua_pool.north_top',
                           [(0,3.04,0),(16,3.04,0),(16,3.04,3),(0,3.04,3)], (0,1,0),
                           [(0.05,0.05),(15.95,0.05),(15.95,2.95),(0.05,2.95)], SHADE_ART)
            _textured_quad(mesh, 'aqua_pool.north_face',
                           [(0,0,3.04),(16,0,3.04),(16,3,3.04),(0,3,3.04)], (0,0,1),
                           [(0.05,2.95),(15.95,2.95),(15.95,0.05),(0.05,0.05)], SHADE_ART)
        if 'w' in self.sides:
            start = 3 if 'n' in self.sides else 0
            _box(mesh, 'aqua_pool.west', 0, start,
                 3, 16, 0, 3, (1, 8), (1, 8))
            _textured_quad(mesh, 'aqua_pool.west_top',
                           [(0,3.04,start),(3,3.04,start),(3,3.04,16),(0,3.04,16)], (0,1,0),
                           [(0.05,start+.05),(2.95,start+.05),(2.95,15.95),(0.05,15.95)], SHADE_ART)
            _textured_quad(mesh, 'aqua_pool.west_face',
                           [(3.04,0,start),(3.04,0,16),(3.04,3,16),(3.04,3,start)], (1,0,0),
                           [(2.95,start+.05),(2.95,15.95),(0.05,15.95),(0.05,start+.05)], SHADE_ART)
        if 'e' in self.sides:
            start = 3 if 'n' in self.sides else 0
            _box(mesh, 'aqua_pool.east', 13, start,
                 16, 16, 0, 3, (14, 8), (14, 8))
            _textured_quad(mesh, 'aqua_pool.east_top',
                           [(13,3.04,start),(16,3.04,start),(16,3.04,16),(13,3.04,16)], (0,1,0),
                           [(13.05,start+.05),(15.95,start+.05),(15.95,15.95),(13.05,15.95)], SHADE_ART)
            _textured_quad(mesh, 'aqua_pool.east_face',
                           [(12.96,0,start),(12.96,0,16),(12.96,3,16),(12.96,3,start)], (-1,0,0),
                           [(13.05,start+.05),(13.05,15.95),(15.95,15.95),(15.95,start+.05)], SHADE_ART)


class AquaCargoCap:
    """Keep the four dark outline pixels at a cargo column's upper edge."""

    def __init__(self, height):
        self.height = height

    def emit(self, mesh):
        h = self.height
        for x in (0, 7, 8, 15):
            _quad(mesh, 'aqua_cargo.cap', [(x,h,h),(x+1,h,h),(x+1,h,h+1),(x,h,h+1)],
                  (0,1,0), (x,0), SHADE_ART)


class StairFrame:
    """A shallow arch, coloured from the frame in the original room art."""

    def __init__(self, ox, oz, kind):
        self.ox, self.oz, self.kind = ox, oz, kind

    def emit(self, mesh):
        ox, oz = self.ox, self.oz
        if self.kind == 'museum':
            spans = [(87, 96, -6, 25), (112, 121, -6, 25),
                     (87, 121, 25, 28)]
            top, side = (89, 20), (91, 15)
            trims = [(90,91,0,24), (117,118,0,24), (91,117,26,27)]
        elif self.kind == 'space':
            spans = [(192, 196, -6, 24), (236, 240, -6, 24),
                     (196, 236, 20, 24)]
            top, side = (208, 3), (196, 10)
            trims = [(195,196,0,20), (236,237,0,20), (196,236,20,21)]
        else:
            raise ValueError('unknown stair frame')
        for n, (xa, xb, lo, hi) in enumerate(spans):
            _box(mesh, 'stair_frame.%d' % n, xa - ox, 29 - oz, xb - ox, 32 - oz,
                 lo, hi, (top[0] - ox, top[1] - oz), (side[0] - ox, side[1] - oz))
        for n, (xa, xb, lo, hi) in enumerate(trims):
            _quad(mesh, 'stair_frame.trim%d' % n,
                  [(xa-ox,lo,32.2-oz),(xb-ox,lo,32.2-oz),
                   (xb-ox,hi,32.2-oz),(xa-ox,hi,32.2-oz)],
                  (0,0,1), (top[0]-ox,top[1]-oz), SHADE_ART)


class StairFlight:
    """Four treads and a closed recess, rising or descending into a warp."""

    def __init__(self, direction, width, top_row, riser_row, back_row):
        if direction not in (-1, 1):
            raise ValueError('stairs must rise or descend')
        self.direction, self.width = direction, width
        self.top_row, self.riser_row, self.back_row = top_row, riser_row, back_row

    def emit(self, mesh):
        # The front meets the room floor; the back rises six pixels or
        # descends three. The player uses a matching continuous height ramp.
        width = self.width
        u = width // 2
        left, right = 0.2, width - 0.2
        # Close the back and sides of the stairwell so a low camera cannot
        # see through the removed floor into the void beyond the room.
        for z, normal in ((0, (0,0,1)), (-0.2, (0,0,-1))):
            _quad(mesh, 'stairs.back', [(-0.2,-6,z),(width+0.2,-6,z),
                                       (width+0.2,20,z),(-0.2,20,z)],
                  normal, (u, self.back_row), SHADE_BACK)
        # The frame's inside also lies on this boundary: inset the recess
        # slightly so its wall cannot flicker against the frame at an angle.
        for x, normal in ((0.2, (1,0,0)), (width - 0.2, (-1,0,0))):
            _quad(mesh, 'stairs.side', [(x,-6,0),(x,-6,16),(x,25,16),(x,20,0)],
                  normal, (u, self.back_row), SHADE_BACK)
        # A shallow ceiling closes the space between the recessed back wall
        # and the lintel, including when the camera looks up into the arch.
        for offset, normal in ((0, (0,1,0)), (-0.2, (0,-1,0))):
            _quad(mesh, 'stairs.ceiling', [(-0.2,20+offset,0),(width+0.2,20+offset,0),
                                          (width+0.2,25+offset,16),(-0.2,25+offset,16)],
                  normal, (u, self.back_row), SHADE_BACK)
        heights = ([6, 4, 2, 0] if self.direction > 0 else [-3, -2, -1, 0])
        for i, height in enumerate(heights):
            za, zb = i * 4, (i + 1) * 4
            _quad(mesh, 'stairs.tread', [(left,height,za),(right,height,za),
                                         (right,height,zb),(left,height,zb)],
                  (0,1,0), (u, self.top_row), SHADE_ART)
            if self.direction < 0 and i < len(heights) - 1:
                # A dark lip on the tread makes a descending flight legible
                # from the game's shallower camera without inventing depth.
                _quad(mesh, 'stairs.nosing', [(left,height+0.12,za),(right,height+0.12,za),
                                              (right,height+0.12,za+0.75),(left,height+0.12,za+0.75)],
                      (0,1,0), (u, self.riser_row), SHADE_ART)
            if i < len(heights) - 1:
                other = heights[i + 1]
                lo, hi = min(height, other), max(height, other)
                # Both sides of a riser can be seen from different cameras.
                for rz, normal in ((zb, (0,0,1)), (zb-0.2, (0,0,-1))):
                    _quad(mesh, 'stairs.riser', [(left,lo,rz),(right,lo,rz),
                                                (right,hi,rz),(left,hi,rz)],
                          normal, (u, self.riser_row), SHADE_ART)
