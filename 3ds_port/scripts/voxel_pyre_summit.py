"""Open Mt. Pyre summit's three central flights into walkable 3D stairs.

The existing relief already has the two levels and the continuous height
lattices actors walk on.  Give the flight and adjacent landing independent
depths so the renderer can lay out physical treads, then blend that depth
back into the surrounding cliffs. Two old corner cutouts beside the lower
landing expose the clear color from the normal camera; drawing their ground
underlay across the complete cell closes those openings. Collision and the
map's story events stay untouched.
"""

from copy import deepcopy
from pathlib import Path

import voxel_landmark_stairs as stairs
import voxel_relief_fixes as vf

LAYOUT = 'LAYOUT_MT_PYRE_SUMMIT'
FLIGHTS = ((10, 24), (14, 8))
XS = (22, 23, 24)


def apply_relief(relief, selected=None):
    if selected is not None and LAYOUT not in selected:
        return

    expected = {(x, y): tile for y in (10, 14, 17)
                for x, tile in zip(XS, (0x0af, 0x0cf, 0x0cf))}
    stairs._guard_tiles(LAYOUT, expected)
    lid = vf.layout_index(LAYOUT)
    if lid not in relief['layouts']:
        raise ValueError('Mt. Pyre summit relief is missing')
    before = deepcopy(relief)
    cells = relief['layouts'][lid]['cells']

    # The depth fade also touches previously flat cells. Supplying their zero
    # grids makes shared edges explicit, so an absent flat neighbor cannot
    # leave a slit alongside a flight.
    for y in range(6, 20):
        for x in range(18, 30):
            cells.setdefault((x, y), [0] * 25)

    for y, midpoint in FLIGHTS:
        for x in XS:
            stairs._guard_row(cells, x, y,
                              tuple(midpoint + 8 - 4*j for j in range(5)))
            if (lid, x, y) in relief['cuts']:
                raise ValueError(f'{LAYOUT} {x},{y}: existing cut needs review')
            relief['cuts'][(lid, x, y)] = [vf.NO_VARIANT, 0, vf.NONE16,
                                            vf.NONE16, 0, stairs.STAIRS_FLAG]

    # These corner masks expose the void between the cliff and the grass.
    # The cut's ground tile is already correct; remove only its mask so the
    # underlay covers the corner. Resolve the variant by content, not index,
    # because regenerating a complete pack can reorder the variant table.
    for x, metatile, rest in (
        (19, 0x06a, [0, 1, vf.NONE16, 255, 1]),
        (27, 0x068, [0, 1, 0x079, 240, 1]),
    ):
        cut = relief['cuts'].get((lid, x, 15))
        if (not cut or cut[0] == vf.NO_VARIANT or cut[1:] != rest
                or relief['variants'][cut[0]][1] != metatile):
            raise ValueError(f'{LAYOUT} {x},15: cliff corner cut changed; review it')
        cut[0] = vf.NO_VARIANT

    # One shared landing avoids overlapping depth fades between the flights.
    stairs._blend_depths(relief, LAYOUT, (22, 10, 25, 15), (2, 3, 2, 3), 16)
    apply_lower_flight(relief)
    repair_east_middle_corner(relief)
    stairs._validate_seams(before, relief, lid, LAYOUT)


def repair_east_middle_corner(relief):
    """Rejoin the blocked eastern cliff corner to the middle terrace.

    The automatic reading assigns zero height to parts of this corner even
    though both its neighboring terrace and the matching west corner are at
    16 pixels. Those points pulled the rock down into the landing. The two
    cells are blocked rock, not the walkable stairs or the story actors.
    Keep their existing depth so the terrain does not fold back on itself.
    """
    expected = {(21, 12): 0x06a, (25, 12): 0x068,
                (21, 13): 0x07a, (25, 13): 0x078}
    stairs._guard_tiles(LAYOUT, expected)
    entry = vf.layout_entry(LAYOUT)
    blocks = vf.blocks(entry)
    for x, y in expected:
        if ((blocks[y * entry['width'] + x] >> 10) & 3) == 0:
            raise ValueError(f'{LAYOUT} {x},{y}: terrace corner is no longer blocked')
    lid = vf.layout_index(LAYOUT)
    cells = relief['layouts'][lid]['cells']
    for y, edge in ((12, (16, 16, 0, 0, 0)), (13, (0, 0, 0, 16, 16))):
        source, dest = cells.get((21,y)), cells.get((25,y))
        if source is None or dest is None or tuple(dest[j*5] for j in range(5)) != edge:
            raise ValueError(f'{LAYOUT} 25,{y}: terrace corner changed; review it')
        cells[(25,y)] = [source[j*5+4-i] for j in range(5) for i in range(5)]
        cut = relief['cuts'].get((lid,25,y))
        if not cut:
            raise ValueError(f'{LAYOUT} 25,{y}: terrace backing is missing')
        cut[1] = 16


def apply_lower_flight(relief):
    """Split the lower rise while retaining the earlier landing depths."""
    lid = vf.layout_index(LAYOUT)
    cells = relief['layouts'][lid]['cells']
    stairs._guard_tiles(LAYOUT, {(x, 17): tile for x, tile in zip(XS, (0x0af, 0x0cf, 0x0cf))})
    for x in XS:
        stairs._guard_row(cells, x, 14, (16, 12, 8, 4, 0))
        stairs._guard_row(cells, x, 17, (0, 0, 0, 0, 0))
        if (lid, x, 17) in relief['cuts']:
            raise ValueError(f'{LAYOUT} {x},17: existing cut needs review')
    # Divide the old 16-pixel rise over the two lower flights: the middle
    # flight goes 16 -> 8, the landing stays at 8, and the last flight goes
    # 8 -> 0. This keeps both ends at their existing heights without raising
    # the nearby memorials or moving the story actors to a new floor.
    # Depth stays as authored above, so no surface folds back through itself.
    def lift(x, y):
        across = max(0., min(1., x - 21., 26. - x))
        along = max(0., min(1., y - 14., 18. - y))
        return 2 * round(4 * across * along)

    for y in range(13, 19):
        for x in range(20, 27):
            old_height = cells.get((x, y), [0] * 25)
            addition = [lift(x + i / 4, y + j / 4) for j in range(5) for i in range(5)]
            if not any(addition):
                continue
            new_height = [a + b for a, b in zip(old_height, addition)]
            key = (lid, x, y)
            depth = relief['depths'].get(key, old_height)
            cells[(x, y)] = new_height
            if depth != new_height:
                relief['depths'][key] = depth
    for x in XS:
        stairs._guard_row(cells, x, 14, (16, 14, 12, 10, 8))
        stairs._guard_row(cells, x, 17, (8, 6, 4, 2, 0))
        if (lid, x, 17) in relief['cuts']:
            raise ValueError(f'{LAYOUT} {x},17: existing cut needs review')
        relief['cuts'][(lid, x, 17)] = [vf.NO_VARIANT, 0, vf.NONE16,
                                         vf.NONE16, 0, stairs.STAIRS_FLAG]


def apply_relief_file(path, selected=None):
    if selected is not None and LAYOUT not in selected:
        return
    path = Path(path)
    relief = vf.parse(path.read_bytes())
    apply_relief(relief, selected)
    path.write_bytes(vf.pack(relief))
    print('Mt. Pyre summit: three central flights, landings and cliff corners')
