"""Authored Oldale boutique meshes and original, deterministic pixel motifs.

Map collision/warps belong to the boutique map generator. Geometry here names
that contract explicitly; it does not infer furniture from floor textures.
The texture is generated from original color swatches and a hand-drawn hanger
motif, never a captured game map or bundled ROM artwork.
"""
from pathlib import Path
import math
import re
import struct
from PIL import Image, ImageColor, ImageDraw
import voxel_building as vb
from voxel_interior_meshes import _box, _textured_quad

MART_LAYOUT = 'LAYOUT_OLDALE_TOWN_MART_BOUTIQUE'
ROOM_LAYOUT = 'LAYOUT_OLDALE_TOWN_BOUTIQUE'
WIDTH, HEIGHT = 11, 10
# Every raised furnishing lies in one of these blocked cells. The attendant
# and the complete central aisle are deliberately outside this set.
FURNITURE_CELLS = {(1, 3), (2, 3), (9, 2), (7, 7), (8, 7)} | {
    (x, y) for x in (8, 9) for y in (3, 5)}
WALK_ROUTE = {(5, y) for y in range(2, 10)} | {(x, 4) for x in range(3, 10)} | {
    (3, 3), (7, 3), (7, 5), (8, 6), (9, 6)}
CATALOG = ('ORIGINAL', 'OCEAN', 'SUNSET', 'PLUM')
RACK_ITEMS = ((8, 3, 0), (9, 3, 1), (8, 5, 2), (9, 5, 3))

COLORS = {
    'cream': '#eee2c8', 'mint': '#70b890', 'ink': '#244d44',
    'wood': '#8e6548', 'wood_light': '#bd9270', 'wood_dark': '#634b3d',
    'floor': '#ddd1b5', 'floor_alt': '#e3d8bf', 'floor_seam': '#c6b99e',
    'wall': '#e4dfcb', 'wall_light': '#f2ead7', 'wall_shadow': '#c1cdbd',
    'blue': '#428bad', 'blue_dark': '#296383', 'gold': '#e6ac52',
    'gold_dark': '#b57b39', 'plum': '#a57bbd', 'plum_dark': '#73528b',
    'mirror': '#9cc5c5', 'mirror_light': '#dceee6', 'metal': '#b5aa83',
}
COLOR_INDEX = {name: i for i, name in enumerate(COLORS)}
SIGN = (
    '......111......', '.....1...1.....', '........1......',
    '.......1.......', '......111......', '....1122211....',
    '..33222222233..', '.3222222222223.', '.3322222222233.',
    '...322222223...', '...322222223...', '...333333333...',
)
TEXTURE_Y = 160
SIGN_UV = (32, TEXTURE_Y, 47, TEXTURE_Y + 12)
CATALOG_RAMPS = Path(__file__).resolve().parents[1] / 'assets/voxel/trainer_colorways.inc'


def catalog_palette(style, avatar, game=None):
    """The exact native preview palette, with both real Original variants."""
    if style not in range(4) or avatar not in (0, 1):
        raise ValueError('unknown boutique catalog style/avatar')
    root = Path(game or vb.ROOT)
    name = 'may' if avatar else 'brendan'
    palette = list(struct.unpack('<16H', (root / 'graphics/object_events/palettes' / (name+'.gbapal')).read_bytes()))
    rows = re.findall(r'^CTR_AVATAR_COLORWAY\((\w+),([^)]*)\)', CATALOG_RAMPS.read_text(), re.M)
    if [name for name, _ in rows] != list(CATALOG[1:]):
        raise ValueError('shared native/catalog ramp order changed')
    if style:
        channels = [int(v.strip()) for v in rows[style-1][1].split(',')]
        if len(channels) != 12 or any(not 0 <= v <= 31 for v in channels):
            raise ValueError('invalid shared RGB555 clothing ramp')
        palette[10:14] = [r | (g << 5) | (b << 10) for r, g, b in
                          (channels[i:i+3] for i in range(0, 12, 3))]
    return palette


def garment_indices():
    """Original 16x16 tunic silhouette using only wearable palette roles.

    10/11: shoulder/hem trim;12/13: tunic fabric;14: collar;15: outline.
    The art contains no trainer skin, face, hair or copied sprite pixels.
    """
    art = Image.new('P', (16, 16), 0)
    draw = ImageDraw.Draw(art)
    draw.polygon([(5,0),(10,0),(11,2),(15,4),(13,8),(11,7),
                  (11,15),(4,15),(4,7),(2,8),(0,4),(4,2)], fill=15)
    draw.polygon([(5,1),(10,1),(10,3),(14,5),(13,6),(10,5),
                  (10,14),(5,14),(5,5),(2,6),(1,5),(5,3)], fill=12)
    px = art.load()
    for y in range(16):
        for x in range(16):
            if px[x,y] != 12: continue
            if y <= 4: px[x,y] = 10
            elif x >= 10: px[x,y] = 13
            elif x <= 2 or x >= 13: px[x,y] = 11
            elif y >= 13: px[x,y] = 11 if y == 14 else 10
    for x,y in ((6,1),(7,1),(8,1),(9,1),(6,2),(9,2),(7,3),(8,3)):
        if px[x,y] != 0: px[x,y] = 14
    return art


def garment_image(style, avatar=0, game=None):
    indices = garment_indices()
    palette = catalog_palette(style, avatar, game)
    rgba = Image.new('RGBA', indices.size)
    for y in range(indices.height):
        for x in range(indices.width):
            index = indices.getpixel((x,y))
            if index:
                value = palette[index]
                rgba.putpixel((x,y), ((value & 31) << 3, ((value >> 5) & 31) << 3,
                                      ((value >> 10) & 31) << 3, 255))
    return rgba


def garment_uv(style, avatar):
    return (64 + style*16, TEXTURE_Y + avatar*16,
            80 + style*16, TEXTURE_Y + (avatar+1)*16)


def authored_texture():
    """Compactable texture bands below the room's logical 160px drawing."""
    art = Image.new('RGBA', (WIDTH * 16, 208), (0, 0, 0, 0))
    for name, index in COLOR_INDEX.items():
        art.putpixel((index, TEXTURE_Y), ImageColor.getrgb(COLORS[name]) + (255,))
    for y, row in enumerate(SIGN):
        for x, pixel in enumerate(row):
            if pixel != '.':
                art.putpixel((32 + x, TEXTURE_Y + y),
                             ImageColor.getrgb(COLORS[{'1': 'cream', '2': 'mint', '3': 'ink'}[pixel]]) + (255,))
    for style in range(4):
        for avatar in (0,1):
            u,v,_,_ = garment_uv(style,avatar)
            art.paste(garment_image(style,avatar),(u,v))
    return art


def uv(color):
    return COLOR_INDEX[color], TEXTURE_Y


def box(mesh, tag, bounds, bottom, top, color, side=None):
    x0, z0, x1, z1 = bounds
    _box(mesh, tag, x0, z0, x1, z1, bottom, top, uv(color), uv(side or color))


def patch(mesh, tag, bounds, color, height=.06):
    x0, z0, x1, z1 = bounds
    u, v = uv(color)
    mesh.poly([(x0,height,z0,u+.5,v+.5),(x1,height,z0,u+.5,v+.5),
               (x1,height,z1,u+.5,v+.5),(x0,height,z1,u+.5,v+.5)],
              vb.SHADE_ART, tag+'~clamp')


def panel(mesh, tag, a, b, lo, hi, color):
    """A two-sided upright panel between ground endpoints a and b."""
    u, v = uv(color)
    pts = [(a[0],lo,a[1],u+.5,v+.5),(b[0],lo,b[1],u+.5,v+.5),
           (b[0],hi,b[1],u+.5,v+.5),(a[0],hi,a[1],u+.5,v+.5)]
    mesh.poly(pts, vb.SHADE_ART, tag+'~clamp')
    mesh.poly(list(reversed(pts)), vb.SHADE_ART, tag+'.back~clamp')


class DoorFrame:
    """Static jambs and a wall plaque; no leaf over the animated opening.

    Local rect is cells 4..5,0..1. The original door occupies its right 16px;
    the plaque is fixed to the wall to its left, outside the sliding leaf.
    """
    def emit(self, mesh):
        # The source door's upper window contains clear backdrop pixels.
        # Close the wall's recess behind them, behind both the authentic
        # closed card (z32) and native animation overlay (z32.48).
        panel(mesh,'boutique_door.recess_backing',(16,31.7),(32,31.7),0,30,'ink')
        box(mesh,'boutique_door.jamb_w',(15,29,17,32),0,32,'wood_light','wood')
        box(mesh,'boutique_door.jamb_e',(31,29,32,32),0,32,'wood_light','wood')
        box(mesh,'boutique_door.lintel',(15,29,32,32),30,32,'cream','wood_light')
        box(mesh,'boutique_door.threshold',(17,29,31,32),0,.5,'wood_dark')
        # Recessed plaque, supported by the back wall. It never overlaps
        # x17..31, where the original animated door card is drawn.
        box(mesh,'boutique_door.plaque',(0,31.6,15,32.2),16,30,'ink')
        u0,v0,u1,v1 = SIGN_UV
        _textured_quad(mesh,'boutique_door.hanger',
            [(0,17,32.21),(15,17,32.21),(15,29,32.21),(0,29,32.21)],
            (0,0,1), [(u0,v1),(u1,v1),(u1,v0),(u0,v0)],vb.SHADE_ART)


class BoutiqueRoom:
    def floor(self, mesh):
        # Broad, quiet wooden boards, with sparse staggered joints. The
        # walkway stays low contrast so the trainer and clothes read first.
        for y in range(2, HEIGHT):
            patch(mesh,'boutique.floor',(0,y*16,WIDTH*16,(y+1)*16),
                  'floor' if y%2 else 'floor_alt')
            patch(mesh,'boutique.floor.joint',(0,y*16,WIDTH*16,y*16+.5), 'floor_seam',.07)
            for x in range(24 if y%2 else 48, WIDTH*16, 48):
                patch(mesh,'boutique.floor.end',(x,y*16,x+.5,(y+1)*16),'floor_seam',.07)
        # A restrained runner makes the fixed return visually discoverable.
        patch(mesh,'boutique.entry_mat',(80,143,96,160),'ink',.09)
        patch(mesh,'boutique.entry_mat.center',(82,145,94,158),'mint',.10)

    def walls(self, mesh):
        box(mesh,'boutique.wall.back',(0,28,176,32),0,32,'wall_light','wall')
        box(mesh,'boutique.wall.baseboard',(0,31,176,32.8),0,4,'wood','wood_dark')
        box(mesh,'boutique.wall.rail',(0,31.8,176,32.8),19,20,'mint')
        for x in range(8,176,16):
            box(mesh,'boutique.wall.panel',(x,31.9,x+.5,32.3),4,19,'wall_shadow')
        for x0,x1 in ((0,4),(172,176)):
            box(mesh,'boutique.wall.side',(x0,32,x1,160),0,28,'wall_light','wall')
            box(mesh,'boutique.wall.side_foot',(x0,32,x1,160),0,3,'wood')
        # Low cutaway rim at the front leaves the entrance and both actors
        # visible from the standard and side cameras.
        box(mesh,'boutique.wall.front_w',(0,157,80,160),0,2,'wood_light','wood')
        box(mesh,'boutique.wall.front_e',(96,157,176,160),0,2,'wood_light','wood')

    def counter(self, mesh):
        box(mesh,'boutique.counter.body',(17,49,47,63),1,11,'wood','wood_dark')
        box(mesh,'boutique.counter.top',(16,48,48,64),11,14,'cream','wood_light')
        box(mesh,'boutique.counter.band',(17,63,47,63.5),7,9,'mint')
        # Small till, angled readout and two folded tunics beside it.
        box(mesh,'boutique.counter.till',(20,50,30,57),14,18,'ink')
        box(mesh,'boutique.counter.readout',(21,50,29,52),18,21,'metal','ink')
        box(mesh,'boutique.counter.screen',(22,51.9,28,52.1),18.5,20,'mint')
        box(mesh,'boutique.counter.folded_cream',(34,52,45,60),14,15,'cream')
        box(mesh,'boutique.counter.folded_mint',(34,52,45,59),15,17,'mint')
        box(mesh,'boutique.counter.fold',(34,56,45,56.5),16.9,17.1,'ink')

    def shirt(self, mesh, cx, z, style):
        # Cutout front/back cards carry the catalog's actual native palette.
        # Original's front is Brendan's variant, reverse is May's; the three
        # authored ramps are identical for both. Neither face includes skin.
        tag = 'boutique.rack.item_'+CATALOG[style].lower()
        box(mesh,tag+'.hook',(cx-.5,z-.5,cx+.5,z+.5),23,25,'metal')
        for avatar, direction in ((0,1),(1,-1)):
            u0,v0,u1,v1 = garment_uv(style,avatar)
            zz = z + direction*.02
            if direction == 1:
                points = [(cx-6,9,zz),(cx+6,9,zz),(cx+6,23,zz),(cx-6,23,zz)]
                tex = [(u0,v1),(u1,v1),(u1,v0),(u0,v0)]
            else:
                points = [(cx+6,9,zz),(cx-6,9,zz),(cx-6,23,zz),(cx+6,23,zz)]
                tex = [(u0,v1),(u1,v1),(u1,v0),(u0,v0)]
            _textured_quad(mesh,tag+('.front' if avatar == 0 else '.reverse'),
                           points,(0,0,direction),tex,vb.SHADE_ART)

    def racks(self, mesh):
        for row, styles in ((54,(0,1)), (86,(2,3))):
            box(mesh,'boutique.rack.stage',(128,row-6,160,row+10),0,1.5,'wood_light','wood')
            for x in (130,156):
                box(mesh,'boutique.rack.foot',(x-1,row-4,x+3,row+4),1.5,3,'ink')
                box(mesh,'boutique.rack.post',(x,row-1,x+2,row+1),3,26,'wood','wood_dark')
            box(mesh,'boutique.rack.rail',(130,row-1,158,row+1),25,27,'metal','wood_dark')
            for center, style in zip((136,152),styles):
                self.shirt(mesh,center,row+1,style)

    def mirror(self, mesh):
        # Freestanding and diagonal inside blocked cell 9,2. Reflection is a
        # stylized cool surface with a restrained glint, not a false room.
        a,b=(147,35),(159,47)
        panel(mesh,'boutique.mirror.frame',a,b,2,29,'wood_dark')
        panel(mesh,'boutique.mirror.glass',(148,36.3),(158,46.3),4,27,'mirror')
        panel(mesh,'boutique.mirror.glint',(150,38.5),(152,40.5),6,25,'mirror_light')
        panel(mesh,'boutique.mirror.glint_small',(155,43.5),(156,44.5),14,25,'cream')
        box(mesh,'boutique.mirror.foot_w',(146,34,151,38),0,3,'wood')
        box(mesh,'boutique.mirror.foot_e',(155,43,160,48),0,3,'wood')

    def bench(self, mesh):
        for x in (115,137):
            for z in (115,123):
                box(mesh,'boutique.bench.leg',(x,z,x+3,z+3),0,6,'wood_dark')
        box(mesh,'boutique.bench.base',(113,113,143,127),5,7,'wood')
        box(mesh,'boutique.bench.pad',(114,114,142,126),7,9,'mint','ink')
        box(mesh,'boutique.bench.seam',(127,114,127.5,126),8.9,9.1,'ink')

    def emit(self, mesh):
        self.floor(mesh)
        self.walls(mesh)
        self.counter(mesh)
        self.racks(mesh)
        self.mirror(mesh)
        self.bench(mesh)


def make_model(name, layout_id, rect, part, layout=None):
    model = vb.Model(name, authored_texture(), [part], rect[2:], 0x201)
    model.spec = {'name': name, 'layout': layout_id, 'rect': rect, 'ground': [0x201],
                  'placed': [(layout_id,rect[0],rect[1],0x201)], 'authored_boutique': True,
                  'footprints': [None]*(rect[2]*rect[3])}
    model.layout = layout
    model.owned = {(x,y) for y in range(rect[3]) for x in range(rect[2])}
    if layout_id == ROOM_LAYOUT:
        # The floor is rendered by this mesh but is not a solid building
        # cell. Otherwise ModelPush would lift every walker a pixel even in
        # the open aisle. Only real wall/furniture cells own height masks.
        model.owned = FURNITURE_CELLS | {(x,y) for y in range(HEIGHT) for x in range(WIDTH)
            if x in (0,WIDTH-1) or y < 2 or (y == HEIGHT-1 and x != 5)}
    model.live = []
    return model


def build_models(only=None):
    result=[]
    for name,lid,rect,part in (
        ('oldale_boutique_room',ROOM_LAYOUT,(0,0,11,10),BoutiqueRoom()),
        ('oldale_mart_boutique_frame',MART_LAYOUT,(4,0,2,2),DoorFrame()),
    ):
        if only and not name.startswith(only): continue
        result.append(make_model(name,lid,rect,part,vb.LayoutArt(lid)))
    return result


def validate_model(model):
    errors=[]
    w,h=model.cells
    for tri,shade,tag in model.mesh.tris:
        for x,y,z,u,v in tri:
            if not all(math.isfinite(q) for q in (x,y,z,u,v)):
                errors.append('non-finite vertex')
            if not (0<=x<=w*16+.01 and 0<=z<=h*16+.81 and 0<=y<=32):
                errors.append('geometry exceeds its room/door bounds')
            if not (0<=u<model.art.width and 0<=v<model.art.height):
                errors.append('texture coordinate outside original authored art')
    if len(model.mesh.tris)>1600:
        errors.append('authored room exceeds 1600-triangle budget')
    if model.name=='oldale_boutique_room':
        # Test every raised furnishing's triangle against the actual tile
        # footprint. Floor, walls and mat are checked separately above.
        for tri,shade,tag in model.mesh.tris:
            if not any(token in tag for token in ('.counter.','.rack.','.mirror.','.bench.')):continue
            samples=list(tri)+[tuple(sum(p[k] for p in tri)/3 for k in range(5))]
            for x,y,z,u,v in samples:
                if y<=.5:continue
                candidates={(int((x+dx)//16),int((z+dz)//16))
                            for dx in (-1e-4,1e-4) for dz in (-1e-4,1e-4)}
                if not candidates & FURNITURE_CELLS:
                    errors.append('furniture outside blocked cells: '+str((x,z)))
        if FURNITURE_CELLS & WALK_ROUTE:
            errors.append('furniture blocks entry/clerk route')
    else:
        # A doorway decoration must never become an opaque leaf that masks
        # the original native sliding-door animation (17<x<31,0<y<30).
        for tri,shade,tag in model.mesh.tris:
            if 'threshold' in tag:continue
            if 'recess_backing' in tag:
                if any(z>=31.8 for x,y,z,u,v in tri):
                    errors.append('recess backing stands in front of animated door')
                continue
            if any(17.01<x<30.99 and .5<y<29.99 for x,y,z,u,v in tri):
                errors.append('static decoration inside animated door opening')
        jamb=[tri for tri,shade,tag in model.mesh.tris if '.jamb_' in tag]
        if not jamb or max(p[1] for tri in jamb for p in tri)!=32:
            errors.append('door jambs must stand upright 32 pixels')
    return sorted(set(errors))
