#!/usr/bin/env python3
"""Isolated depth prototype for the three Rusturf Tunnel cave mouths.

Builds a temporary model pack and a relief copy, not a playable game pack.
The entrance mask comes from the original tile art on the prepared game tree.
"""
from __future__ import annotations
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
GAME = ROOT / 'build/production'
sys.path.insert(0, str(GAME / '3ds_port/scripts'))
import gen_voxel_buildings as gen
import voxel_building as vb
import voxel_relief_fixes as vrf
from PIL import Image

# Layout, first (upper) tile, ground drawn below the opening.
ENTRANCES = [('LAYOUT_ROUTE116', 47, 7, 0x001),
             ('LAYOUT_ROUTE116', 65, 9, 0x001),
             ('LAYOUT_VERDANTURF_TOWN', 8, 0, 0x204)]
from voxel_cave_mouth import parts_art


def build(pack, relief_path):
    assets = (GAME / '3ds_port/romfs/voxel').resolve()
    for out in (pack.resolve(), relief_path.resolve()):
        if assets in out.parents or any(out.exists() and original.exists() and os.path.samefile(out, original)
                                        for original in (assets/'buildings.bin', assets/'relief.bin')):
            raise ValueError('prototype must not overwrite game assets')
    if pack.resolve() == relief_path.resolve():
        raise ValueError('pack and relief must be different files')
    layout = vb.LayoutArt('LAYOUT_ROUTE116')
    reference = Image.new('RGBA', (16, 32), (0,0,0,0))
    for j, tile in enumerate((0x09f, 0x0a7)):
        reference.paste(layout.cell_image(tile), (0,j*16))
    parts, image = parts_art(reference)
    mask = parts[0].mask
    for lid,x,y,_ in ENTRANCES:
        a = vb.LayoutArt(lid)
        if (a.metatile(x,y),a.metatile(x,y+1)) != (0x09f,0x0a7):
            raise ValueError(f'{lid} {x},{y}: source mouth tiles differ')
    model = vb.Model('rusturf_mouth_recess_prototype', image, parts, (1,2), 0x001)
    model.spec = {'name':model.name, 'layout':'LAYOUT_ROUTE116', 'rect':(47,7,1,2),
                  'ground':[0x001], 'placed':[(lid,x,y,ground) for lid,x,y,ground in ENTRANCES]}
    model.layout=layout;model.owned={(0,0),(0,1)};model.live=[]
    gen.voxel_bridge.deck_table=lambda:[]
    gen.voxel_fortree.deck_table=lambda:[]
    gen.specs.mossdeep_gym_decks=lambda:[]
    gen.export([model],str(pack))
    source=assets/'relief.bin'
    r=vrf.parse(source.read_bytes())
    entries=json.loads((GAME/'data/layouts/layouts.json').read_text())['layouts']
    indices={e['id']:i+1 for i,e in enumerate(entries)}
    for lid,x,y,_ in ENTRANCES:
        index=indices[lid]
        for yy in (y,y+1):
            r['layouts'][index]['cells'].pop((x,yy),None)
            r['cuts'].pop((index,x,yy),None)
    relief_path.write_bytes(vrf.pack(r))
    counts=Counter(tag.split('.')[1].split('~')[0] for _,_,tag in model.mesh.tris)
    print('prototype only:',len(mask),'opening pixels,',len(model.mesh.tris),'triangles',dict(counts))
    print('wrote',pack,'and',relief_path)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--pack',type=Path,required=True)
    ap.add_argument('--relief',type=Path,required=True)
    a=ap.parse_args()
    build(a.pack,a.relief)
