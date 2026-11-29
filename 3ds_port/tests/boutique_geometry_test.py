"""Physical, collision and provenance checks for the authored Oldale room."""
import argparse
import ast
from collections import deque
import hashlib
import json
from pathlib import Path
import struct
import sys
import types

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import voxel_boutique as b


def main():
    p=argparse.ArgumentParser();p.add_argument('--tree',type=Path)
    args=p.parse_args()
    tree=args.tree or (ROOT.parent if (ROOT.parent/'data/layouts/layouts.json').exists() else ROOT.parent/'build/production')
    import dump_region_art, voxel_building
    dump_region_art.ROOT=voxel_building.ROOT=str(tree)
    import voxel_building_specs as specs
    room=b.make_model('oldale_boutique_room',b.ROOM_LAYOUT,(0,0,11,10),b.BoutiqueRoom())
    door=b.make_model('oldale_mart_boutique_frame',b.MART_LAYOUT,(4,0,2,2),b.DoorFrame())
    assert not b.validate_model(room),b.validate_model(room)
    assert not b.validate_model(door),b.validate_model(door)
    assert room.triangle_count()<1200 and door.triangle_count()<100
    assert not room.owned & b.WALK_ROUTE
    assert all((x,y) not in room.owned for x,y in b.WALK_ROUTE)
    assert hashlib.sha256(b.authored_texture().tobytes()).digest()==hashlib.sha256(b.authored_texture().tobytes()).digest()
    allowed={tuple(int(value[i:i+2],16) for i in (1,3,5))+(255,) for value in b.COLORS.values()}
    for style in range(4):
        for avatar in (0,1):
            for color in b.catalog_palette(style,avatar,tree)[10:16]:
                allowed.add(((color&31)<<3,((color>>5)&31)<<3,((color>>10)&31)<<3,255))
    art=b.authored_texture()
    assert {art.getpixel((x,y)) for y in range(art.height) for x in range(art.width)} <= allowed|{(0,0,0,0)}
    # The base Mart remains a single uninterrupted original wall. The new
    # clone alone has the two wall spans and a vertical source-door card.
    wall=next(pc for pc in specs.MART if pc['name']=='wall')
    assert wall['shape']==[(7,0,169,32)]
    clone=next(pc for pc in specs.OLDALE_MART_BOUTIQUE if pc['name']=='wall')
    assert clone['shape']==[(7,0,80,32),(96,0,169,32)]
    card=next(pc for pc in specs.OLDALE_MART_BOUTIQUE if pc['name']=='boutique_door')
    assert card['card'] and card['height']==32 and card['shape']==[(80,0,96,32)]
    assert all(pc.get('alone') for pc in specs.OLDALE_MART_BOUTIQUE)
    # Mirror glass is just in front of the wood frame toward the standard
    # south camera, so it does not disappear inside its own backing panel.
    frame=[p for t,s,tag in room.mesh.tris if tag=='boutique.mirror.frame~clamp' for p in t]
    glass=[p for t,s,tag in room.mesh.tris if tag=='boutique.mirror.glass~clamp' for p in t]
    assert frame and glass and min(p[2]-p[0] for p in glass)>max(p[2]-p[0] for p in frame)
    # Removing a jamb or placing geometry through the door must fail checks.
    original=list(door.mesh.tris)
    door.mesh.tris=[v for v in original if '.jamb_' not in v[2]]
    assert b.validate_model(door)
    door.mesh.tris=original+[((((20,10,32,0,160),(28,10,32,0,160),(28,20,32,0,160))),1,'bad.leaf')]
    assert any('animated door' in e for e in b.validate_model(door))
    door.mesh.tris=original
    original_room=list(room.mesh.tris)
    room.mesh.tris += [(((84,8,84,0,160),(92,8,84,0,160),(92,8,92,0,160)),1,'boutique.rack.bad')]
    assert any('blocked cells' in e for e in b.validate_model(room))
    room.mesh.tris=original_room
    # Exercise the actual placement lookup after exporter texture compaction.
    # Authored art is a tiny swatch band, not a full room screenshot, and
    # explicit placement must not index it using room-cell coordinates.
    parsed=ast.parse((ROOT/'scripts/gen_voxel_buildings.py').read_text())
    node=next(n for n in parsed.body if isinstance(n,ast.FunctionDef) and n.name=='find_placements')
    scope={'OWN_GROUND':65535}
    exec(compile(ast.Module(body=[node],type_ignores=[]),'<actual find_placements>','exec'),scope)
    compact=types.SimpleNamespace(layout=None,spec=room.spec,art=b.authored_texture().crop((0,160,1,161)))
    assert scope['find_placements'](compact,[{'id':b.ROOM_LAYOUT}])==[(1,0,0,0x201,b.ROOM_LAYOUT,[])]
    compact.spec={'rect':(0,0,11,10),'at':[(b.ROOM_LAYOUT,0,0)]}
    assert scope['find_placements'](compact,[{'id':b.ROOM_LAYOUT}])==[(1,0,0,65535,b.ROOM_LAYOUT,[])]
    tree=args.tree or (ROOT.parent if (ROOT.parent/'data/layouts/layouts.json').exists() else ROOT.parent/'build/production')
    layouts_path=tree/'data/layouts/layouts.json'
    if not layouts_path.exists():raise SystemExit('Prepare a game tree before checking boutique collisions')
    layouts=json.loads(layouts_path.read_text())['layouts'];by_id={v['id']:v for v in layouts}
    assert [v['id'] for v in layouts[441:443]]==[b.MART_LAYOUT,b.ROOM_LAYOUT]
    entry=by_id[b.ROOM_LAYOUT];assert(entry['width'],entry['height'])==(11,10)
    raw=(tree/entry['blockdata_filepath']).read_bytes();cells=struct.unpack('<110H',raw)
    blocked={(x,y) for y in range(10) for x in range(11) if (cells[y*11+x]>>10)&3}
    assert b.FURNITURE_CELLS<=blocked and not (b.WALK_ROUTE & blocked)
    start=(5,8);seen={start};q=deque([start])
    while q:
        x,y=q.popleft()
        for nx,ny in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
            if 0<=nx<11 and 0<=ny<10 and (nx,ny) not in blocked|seen:
                seen.add((nx,ny));q.append((nx,ny))
    assert b.WALK_ROUTE<=seen and (3,4) in seen and (5,9) in seen
    original_mart=by_id['LAYOUT_MART'];clone_mart=by_id[b.MART_LAYOUT]
    a=(tree/original_mart['blockdata_filepath']).read_bytes();c=(tree/clone_mart['blockdata_filepath']).read_bytes()
    aa=struct.unpack('<88H',a);cc=struct.unpack('<88H',c)
    assert {i for i,(x,y) in enumerate(zip(aa,cc)) if x!=y}=={5,16}
    assert (cc[5]&0x3ff,cc[16]&0x3ff)==(0x27d,0x285)
    assert not ((cc[27]>>10)&3) # approach5,2
    print('PASS: authored bounds, vertical unmasked doorway, mirror planes, geometry budgets and deterministic original art')
    print('PASS: actual boutique collision/entry/clerk paths; only Oldale Mart door cells changed')


if __name__=='__main__':main()
