"""A recessed entrance and a small surrounding rock mass on Route 122."""
import hashlib

from PIL import Image
import voxel_building as vb
import voxel_cave_mouth as cave

LAYOUT = 'LAYOUT_ROUTE122'
# The last row is deliberately unowned: the renderer anchors a model on its
# south-west cell, which here is the flat grass in front of the cave.
RECT = (21, 28, 3, 3)
OWNED = {(x, y) for x in range(3) for y in range(2)}


class MoveMouth:
    """Put the shared cave recess in the middle of the local rock atlas."""
    def __init__(self, part):
        self.part = part

    def emit(self, mesh):
        tmp = vb.Mesh()
        self.part.emit(tmp)
        for tri, shade, tag in tmp.tris:
            pts = []
            for x, y, z, u, v in tri:
                pts.append((x + 16, y, z, u + (32 if tag.startswith('mouth.reveal') else 16), v))
            mesh.tri(*pts, shade=shade, tag=tag)


class MouthBacking:
    """Keep the grass behind the model from showing through the recess."""
    def __init__(self, mask):
        self.mask = mask

    def emit(self, mesh):
        for x0, v0, x1, v1 in cave.rectangles(self.mask):
            mesh.poly([(16+x0, 32-v1, 24.1, 24.5, 20.5),
                       (16+x1, 32-v1, 24.1, 24.5, 20.5),
                       (16+x1, 32-v0, 24.1, 24.5, 20.5),
                       (16+x0, 32-v0, 24.1, 24.5, 20.5)],
                      vb.SHADE_ART, 'pyre.mouth.backing~behind~clamp')


class RockOutcrop:
    """Continue the rock beside the arch as a solid sloped outcrop."""
    def emit(self, mesh):
        for xa, xb in ((0, 16), (32, 48)):
            mesh.poly([(xa, 0, 32, xa, 32), (xb, 0, 32, xb, 32),
                       (xb, 32, 32, xb, 0), (xa, 32, 32, xa, 0)],
                      vb.SHADE_ART, 'pyre.rock.front~proj')
        # The rising back and sides meet the opening's roof; from the
        # original 45-degree camera they collapse behind its top edge.
        for z in range(0, 32, 8):
            mesh.poly([(0, z, z, 64, 0), (48, z, z, 112, 0),
                       (48, z + 8, z + 8, 112, 16), (0, z + 8, z + 8, 64, 16)],
                      vb.SHADE_ART, 'pyre.rock.top~behind')
        for x, shade in ((0, vb.SHADE_WEST), (48, vb.SHADE_EAST)):
            tri = [(x, 0, 0, 64, 0), (x, 0, 32, 96, 0),
                   (x, 32, 32, 96, 32)]
            vb.PlanPrism._tri(mesh, tri, (-1, 0, 0) if x == 0 else (1, 0, 0),
                              shade, 'pyre.rock.side~behind')


def parts(art):
    layout = vb.LayoutArt(LAYOUT)
    tiles = tuple(layout.metatile(x, y) for y in (28, 29) for x in (21, 22, 23))
    if tiles != (0x0a9, 0x09f, 0x0a9, 0x091, 0x0a7, 0x091):
        raise ValueError('Mt. Pyre entrance tiles changed; review the outcrop')
    if art.size != (48, 48):
        raise ValueError('Mt. Pyre entrance artwork dimensions changed')
    art = art.crop((0, 0, 48, 32))
    if hashlib.sha256(art.tobytes()).hexdigest() != '5dd9bf67e08455a5bc62c26214e790bf4f2594ac8a452cf80c8ab6f8a857c7c9':
        raise ValueError('Mt. Pyre entrance artwork changed; review the outcrop')
    middle = art.crop((16, 0, 32, 32))
    mouth, mouth_tex = cave.style_parts_art(middle, 'standard')
    tex = Image.new('RGBA', (128, 32))
    tex.paste(art, (0, 0))
    tex.paste(mouth_tex.crop((16, 0, 32, 32)), (48, 0))
    rock = art.crop((0, 0, 16, 16))
    for x in range(64, 128, 16):
        for y in (0, 16):
            tex.paste(rock, (x, y))
    return [RockOutcrop(), MouthBacking(cave.opening_mask(middle))] + [MoveMouth(part) for part in mouth], tex
