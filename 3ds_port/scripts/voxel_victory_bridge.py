#!/usr/bin/env python3
"""Victory Road B1F: an independently positioned bridge and its landings.

The source tile art is taken from the prepared game tree. The adjacent relief
is an authored, guarded patch rather than an inference from elevation labels.
"""
from pathlib import Path
import json

import voxel_building as vb
import voxel_cave_elevation as ce
from PIL import Image

PORT = Path(__file__).resolve().parents[1]
GAME = ce.DEFAULT_GAME
PATCH = PORT / 'assets/voxel/caves/victory_b1f_bridge.json'
LAYOUT = 'LAYOUT_VICTORY_ROAD_B1F'
RECT = (23, 8, 6, 2)
HEIGHT = 32
CORE = (19, 8, 33, 12)
BLEND = 3

class PhysicalDeck:
    """Closed two-pixel plank deck at its original x/z and real height."""
    def __init__(self, width, rows, height=HEIGHT):
        self.width, self.rows, self.height = width, rows, height

    def emit(self, mesh):
        w, h = self.width * 16, self.rows * 16
        top, bot = self.height, self.height - 2
        def poly(points, shade, tag):
            mesh.poly(points, shade, tag)
        for y in range(self.rows):
            for x in range(self.width):
                xa, xb, za, zb = x*16, (x+1)*16, y*16, (y+1)*16
                ua, ub = max(.01, xa), min(w-.01, xb)
                va, ve = max(.01, za), min(h-.01, zb)
                poly([(xa,top,za,ua,va), (xb,top,za,ub,va),
                      (xb,top,zb,ub,ve), (xa,top,zb,ua,ve)], vb.SHADE_ART, 'deck.top')
        u0,u1,v0,v1 = .01,w-.01,.01,h-.01
        poly([(0,bot,h,u0,v1), (w,bot,h,u1,v1),
              (w,bot,0,u1,v0), (0,bot,0,u0,v0)], vb.SHADE_BACK, 'deck.underside')
        poly([(0,top,h,u0,v1-2),(w,top,h,u1,v1-2),
              (w,bot,h,u1,v1),(0,bot,h,u0,v1)],vb.SHADE_ART,'deck.south')
        poly([(w,top,0,u1,v0),(0,top,0,u0,v0),
              (0,bot,0,u0,v0+2),(w,bot,0,u1,v0+2)],vb.SHADE_BACK,'deck.north')
        poly([(0,top,0,u0,v0),(0,top,h,u0,v1),
              (0,bot,h,u0+2,v1),(0,bot,0,u0+2,v0)],vb.SHADE_WEST,'deck.west')
        poly([(w,top,h,u1,v1),(w,top,0,u1,v0),
              (w,bot,0,u1-2,v0),(w,bot,h,u1-2,v1)],vb.SHADE_EAST,'deck.east')


class LandingEnds:
    def __init__(self, width, rows, height=HEIGHT):
        self.width, self.rows, self.height = width, rows, height
    def emit(self, mesh):
        v0, v1 = self.rows * 16 + .01, (self.rows + 1) * 16 - .01
        for side in (0, self.width * 16):
            for level in range((self.height + 15) // 16):
                for row in range(self.rows):
                    h0,h1,z0,z1=level*16,min((level+1)*16,self.height),row*16,(row+1)*16
                    q=[(side,h0,z0,.01,v1),(side,h0,z1,15.99,v1),
                       (side,h1,z1,15.99,v0),(side,h1,z0,.01,v0)]
                    if side: q.reverse()
                    mesh.poly(q, vb.SHADE_WEST if side == 0 else vb.SHADE_EAST, 'landing.end')


class GroundBacking:
    def __init__(self, width, rows): self.width, self.rows = width, rows
    def emit(self, mesh):
        v0,v1=(self.rows+1)*16+.01,(self.rows+2)*16-.01
        # Below the ordinary cave floor; fills openings beside the landings
        # without covering water, actors, or terrain on the original floor.
        for z in range(-2, self.rows + 4):
            for x in range(-2, self.width + 2):
                xa,xb,za,zb=x*16,(x+1)*16,z*16,(z+1)*16
                mesh.poly([(xa,-4,za,.01,v0),(xb,-4,za,15.99,v0),
                           (xb,-4,zb,15.99,v1),(xa,-4,zb,.01,v1)],
                          vb.SHADE_ART,'floor.backing')


def blend_depths(terrain, lid):
    cells = terrain['layouts'][lid]['cells']
    depths = terrain.setdefault('depths', {})
    for (x,y), grid in cells.items():
        if x < CORE[0]-BLEND-1 or x > CORE[2]+BLEND or y < CORE[1]-BLEND-1 or y > CORE[3]+BLEND:
            continue
        values=[]
        for j in range(5):
            for i in range(5):
                px,py=x+i/4,y+j/4
                dist=max(CORE[0]-px,0,px-CORE[2],CORE[1]-py,py-CORE[3])
                values.append(round(grid[j*5+i]*min(1.0,dist/BLEND)))
        key=(lid,x,y)
        if key in depths and depths[key] != values:
            raise ValueError(f'existing independent depth at {key}; review before overwriting')
        if values != grid:
            depths[key]=values
    # A depth blend must not create a new crack along a formerly joined edge,
    # or turn any lattice segment back through itself in the z direction.
    for (key_lid,x,y), values in list(depths.items()):
        if key_lid != lid: continue
        orig=cells[(x,y)]
        for dx,dy,a,b in ((1,0,(4,9,14,19,24),(0,5,10,15,20)),
                          (-1,0,(0,5,10,15,20),(4,9,14,19,24)),
                          (0,1,(20,21,22,23,24),(0,1,2,3,4)),
                          (0,-1,(0,1,2,3,4),(20,21,22,23,24))):
            neighbor=cells.get((x+dx,y+dy),[0]*25)
            other=depths.get((lid,x+dx,y+dy),neighbor)
            if [orig[i] for i in a] == [neighbor[i] for i in b] and [values[i] for i in a] != [other[i] for i in b]:
                raise ValueError(f'new depth seam at {(x,y)} / {(x+dx,y+dy)}')
        for j in range(4):
            for i in range(5):
                if 4 + values[(j+1)*5+i] - values[j*5+i] < 0:
                    raise ValueError(f'depth folds over at {(x,y,i,j)}')


def reviewed_crossing():
    patch=json.loads(PATCH.read_text(encoding='utf-8'))
    x,y,w,h=RECT
    if patch['layout'] != LAYOUT or tuple(patch['model_rect']) != RECT or patch['physical_height_px'] != HEIGHT:
        raise ValueError('reviewed Victory Road bridge dimensions changed')
    profile=ce.read_profile(ce.DEFAULT_PROFILE)
    profile['level_heights'][4]=HEIGHT
    cave=ce.layout_from_game(GAME,LAYOUT,profile)
    for key,change in patch['cells'].items():
        p=tuple(map(int,key.split(',')))
        if cave.raw(p) != change['block']:
            raise ValueError(f'{LAYOUT} {key}: original map tile changed; review bridge')
    span=next(s for s in ce.analyze(cave)['bridges'] if (x,y) in s['cells'])
    if set(span['cells']) != {(a,b) for b in range(y,y+h) for a in range(x,x+w)} or span['deck_level'] != 4:
        raise ValueError('Victory Road bridge footprint or elevation changed')
    return patch,span


def deck_table():
    _,span=reviewed_crossing()
    return [(LAYOUT,*d['cell'],d['top_px'],d['bottom_px'],d['gate'],1)
            for d in span['proposed_deck_cells']]


def build_model():
    reviewed_crossing()
    x,y,w,h=RECT
    layout=vb.LayoutArt(LAYOUT)
    art=Image.new('RGBA',(w*16,(h+2)*16))
    for cy in range(h):
        for cx in range(w):
            art.paste(layout.cell_image(layout.metatile(x+cx,y+cy)),(cx*16,cy*16))
    for cx in range(w):
        art.paste(layout.cell_image(0x219),(cx*16,h*16))
        art.paste(layout.cell_image(0x201),(cx*16,(h+1)*16))
    model=vb.Model('victory_b1f_bridge',art,
                   [PhysicalDeck(w,h),LandingEnds(w,h),GroundBacking(w,h)],(w,h),0x201)
    model.spec={'name':model.name,'layout':LAYOUT,'rect':RECT,'ground':[0x201],
                'placed':[(LAYOUT,x,y,0x201)],'physical_bridge':True}
    model.layout=layout
    model.owned={(a,b) for b in range(h) for a in range(w)}
    model.live=[]
    return model


def validate_model(model):
    """Physical checks for a model intentionally not at its old drawn depth."""
    errors=[]
    x,y,w,h=model.spec['rect']
    height=model.spec.get('deck_height_px', HEIGHT)
    top=[t for t,shade,tag in model.mesh.tris if tag=='deck.top']
    if len(top) != w*h*2:
        errors.append('each deck cell needs two top triangles')
    for tri in top:
        for px,py,pz,u,v in tri:
            if py != height or not (0 <= px <= 16*w and 0 <= pz <= 16*h):
                errors.append('top does not lie over the original bridge footprint')
                break
            if abs(u-px) > .011 or abs(v-pz) > .011:
                errors.append('top texture is not aligned to its original tile')
                break
    tags={tag for _,_,tag in model.mesh.tris}
    for tag in ('deck.underside','deck.north','deck.south','deck.east','deck.west','landing.end','floor.backing'):
        if tag not in tags:
            errors.append(f'missing {tag}')
    return sorted(set(errors))


def apply_relief(terrain):
    """Apply the guarded manual patch, preserving every unrelated layout."""
    patch,_=reviewed_crossing()
    import voxel_relief_fixes as vf
    lid=vf.layout_index(LAYOUT)
    if lid not in terrain['layouts']:
        return False
    cells=terrain['layouts'][lid]['cells']
    cuts=terrain['cuts']
    for key,change in patch['cells'].items():
        x,y=map(int,key.split(','))
        if cells.get((x,y)) != change['before']['grid'] or cuts.get((lid,x,y)) != change['before']['cut']:
            raise ValueError(f'{LAYOUT} {key}: relief changed; review the bridge patch')
    for key,change in patch['cells'].items():
        x,y=map(int,key.split(','))
        for target,k,value in ((cells,(x,y),change['after']['grid']),
                               (cuts,(lid,x,y),change['after']['cut'])):
            if value is None: target.pop(k,None)
            else: target[k]=value
    x,y,w,h=RECT
    if any((a,b) in cells or (lid,a,b) in cuts for b in range(y,y+h) for a in range(x,x+w)):
        raise ValueError('separate bridge cells must not also have relief lift')
    blend_depths(terrain,lid)
    return True


def apply_relief_file(path):
    import voxel_relief_fixes as vf
    path=Path(path)
    terrain=vf.parse(path.read_bytes())
    if apply_relief(terrain):
        path.write_bytes(vf.pack(terrain))
        print('Victory Road B1F: physical crossing and landings installed in relief')
