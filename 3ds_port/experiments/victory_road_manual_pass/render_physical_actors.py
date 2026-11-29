#!/usr/bin/env python3
"""Host illustration of one actor on each route; not a gameplay recording."""
import argparse
import math
import os
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
GAME=ROOT/'build/production'
sys.path.insert(0,str(GAME/'3ds_port/scripts'))
import voxel_engine_view as ev
import voxel_relief_lines as vl
import voxel_building as vb
from PIL import Image,ImageDraw


def run(pack,relief,out):
    vl.use_relief(str(relief.resolve()))
    os.environ.pop('VOXEL_BUILDINGS',None)
    base,pages,bld,_=ev.scene('LAYOUT_VICTORY_ROAD_B1F')
    tiles={0x2bb,0x2bc,0x2bd,0x2c3,0x2c4,0x2c5}
    def footprint(tri):
        x=sum(p[0] for p in tri)/3;y=sum(p[1] for p in tri)/3;z=sum(p[2] for p in tri)/3
        return 23<=x<29 and 8<=z<10 and abs(y)<.01
    base['atlas']=[t for t in base['atlas'] if not (footprint(t) and vl.atlas_id(t) in tiles)]
    os.environ['VOXEL_BUILDINGS']=str(pack.resolve())
    iso,ipages,ibld,_=ev.scene('LAYOUT_VICTORY_ROAD_B1F')
    floor=[t for t in iso['atlas'] if footprint(t) and vl.atlas_id(t)==0x201]
    if not floor or not ipages:
        raise ValueError('no isolated bridge floor or geometry')
    items=list(ev.textures('LAYOUT_VICTORY_ROAD_B1F',base,bld,pages))
    extras=ev.textures('LAYOUT_VICTORY_ROAD_B1F',{'atlas':floor,'trees':[]},ibld,ipages)
    items += [extras[0],*extras[2:]]
    original=Image.open(GAME/'graphics/object_events/pics/people/brendan/walking.png').crop((0,0,16,31))
    indices=original.load();sprite=original.convert('RGBA');px=sprite.load()
    for y in range(sprite.height):
        for x in range(sprite.width):
            if indices[x,y]==0:px[x,y]=(0,0,0,0)
    # A visual aid using the same 16 px/tile, pitch stretch and camera-facing
    # card as the engine. The sprite is placed twice at the same x/z: these
    # are separate renders, not two simultaneous actors or gameplay.
    width,height=800,480
    def render(elevation):
        yaw,pitch=(35.0,38.0) if elevation==4 else (0.0,20.0)
        target=(25.9,1.05,9.1) if elevation==4 else (25.9,.85,9.1)
        camera=vb.Camera(target,pitch=pitch,yaw=yaw,distance=8.5,
                         fov=vl.FOV,width=width,height=height)
        # The empty space beyond the map is the host renderer's backdrop.
        ras=vl.Raster(width,height,bg=(15,9,12))
        def draw(tris,tex,uvmap):
            tex=tex.convert('RGBA');tpx=tex.load()
            for k,tri in enumerate(tris):
                if abs(sum(p[0] for p in tri)/3-camera.target[0])>22 or abs(sum(p[2] for p in tri)/3-camera.target[2])>22:
                    continue
                pts=[]
                for x,y,z,u,v,shade in tri:
                    proj=camera.project((x,y,z))
                    if proj is None:break
                    sx,sy,d,iw=proj;tu,tv=uvmap(u,v)
                    pts.append((sx,sy,d,iw,tu*iw,tv*iw))
                else: ras.draw(pts,tex,tpx,tuple(p[5] for p in tri),k)
        for item in items:draw(*item)
        narrow=math.sqrt(math.cos(math.radians(pitch)))
        rx,rz=math.cos(math.radians(yaw))*narrow,-math.sin(math.radians(yaw))*narrow
        hw=.5;cx,cz=25.5,8.75
        lift=2.0 if elevation==4 else 1/16
        body=31/16/narrow
        a=(cx-rx*hw,lift,cz-rz*hw,0.01,30.99,1)
        b=(cx+rx*hw,lift,cz+rz*hw,15.99,30.99,1)
        c=(b[0],lift+body,b[2],15.99,.01,1)
        d=(a[0],lift+body,a[2],.01,.01,1)
        draw([(a,b,c),(a,c,d)],sprite,lambda u,v:(u,v))
        return ras.image()
    upper,lower=render(4),render(3)
    canvas=Image.new('RGB',(width*2,height+34),(20,20,20));canvas.paste(upper,(0,34));canvas.paste(lower,(width,34))
    draw=ImageDraw.Draw(canvas)
    draw.text((12,10),'ABOVE: elevation 4',fill='white')
    draw.text((width+12,10),'BELOW: elevation 3 (same map cell)',fill='white')
    canvas.save(out)
    print('Host illustration (not gameplay):',out)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--pack',type=Path,required=True);p.add_argument('--relief',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();run(a.pack,a.relief,a.output)
