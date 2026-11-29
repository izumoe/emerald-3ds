"""Compare catalog cutout texels to the actual native trainer palette helper."""
import argparse
import ast
from collections import deque
import ctypes
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import voxel_boutique as b


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--tree',type=Path)
    args=parser.parse_args()
    tree=args.tree or (ROOT.parent if (ROOT.parent/'graphics/object_events/palettes/brendan.gbapal').exists() else ROOT.parent/'build/production')
    import voxel_building
    voxel_building.ROOT=str(tree)
    # Compile the real runtime helper, including its shared authored ramps.
    with tempfile.TemporaryDirectory(prefix='boutique-catalog-') as tmp:
        library=Path(tmp)/'palette.so'
        subprocess.run(['cc','-std=c99','-Wall','-Wextra','-Werror','-shared','-fPIC',
                        '-I'+str(ROOT/'include'),str(ROOT/'src/3ds_avatar_palette.c'),
                        '-o',str(library)],check=True)
        native=ctypes.CDLL(str(library)).CtrAvatarPalette_Apply
        array=ctypes.c_uint16*16
        native.argtypes=[ctypes.POINTER(ctypes.c_uint16),ctypes.POINTER(ctypes.c_uint16),ctypes.c_uint8,ctypes.c_uint8]
        indices=b.garment_indices()
        assert {indices.getpixel((x,y)) for y in range(16) for x in range(16)}=={0,10,11,12,13,14,15}
        visible={(x,y) for y in range(16) for x in range(16) if indices.getpixel((x,y))}
        # Every sleeve/hem/collar belongs to one connected garment, no head,
        # skin pixels or stray fragments extracted from a trainer sprite.
        seen={next(iter(visible))};queue=deque(seen)
        while queue:
            x,y=queue.popleft()
            for point in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
                if point in visible-seen:seen.add(point);queue.append(point)
        assert seen==visible and len(visible)<256
        art=b.authored_texture()
        for avatar,name in enumerate(('brendan','may')):
            original=struct.unpack('<16H',(tree/'graphics/object_events/palettes'/f'{name}.gbapal').read_bytes())
            for style in range(4):
                output=array();native(output,array(*original),avatar,style)
                assert list(output)==b.catalog_palette(style,avatar,tree)
                picture=b.garment_image(style,avatar,tree)
                assert picture.getchannel('A').getbbox()==indices.getbbox()
                for y in range(16):
                    for x in range(16):
                        index=indices.getpixel((x,y));color=output[index]
                        expect=((color&31)<<3,((color>>5)&31)<<3,((color>>10)&31)<<3,255) if index else (0,0,0,0)
                        assert picture.getpixel((x,y))==expect,(style,avatar,x,y)
                assert art.crop(b.garment_uv(style,avatar)).tobytes()==picture.tobytes()
        # Original outfits really have different green trim; both are shown.
        assert b.garment_image(0,0).tobytes()!=b.garment_image(0,1).tobytes()
        assert all(b.garment_image(s,0).tobytes()==b.garment_image(s,1).tobytes() for s in (1,2,3))
    room=b.make_model('oldale_boutique_room',b.ROOM_LAYOUT,(0,0,11,10),b.BoutiqueRoom())
    assert b.RACK_ITEMS==((8,3,0),(9,3,1),(8,5,2),(9,5,3))
    for x,y,style in b.RACK_ITEMS:
        for avatar,face in ((0,'front'),(1,'reverse')):
            tag='boutique.rack.item_'+b.CATALOG[style].lower()+'.'+face+'~clamp'
            vertices=[p for tri,shade,t in room.mesh.tris if t==tag for p in tri]
            assert len(vertices)==6,tag
            assert (min(p[0] for p in vertices)+max(p[0] for p in vertices))/2==x*16+8
            assert all(y*16<=p[2]<(y+1)*16 for p in vertices)
            u0,v0,u1,v1=b.garment_uv(style,avatar)
            assert {p[3] for p in vertices}=={u0,u1}
            assert {p[4] for p in vertices}=={v0,v1}
    release=ast.parse((ROOT.parent/'tools/build_release.py').read_text())
    payload=next(ast.literal_eval(n.value) for n in release.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='VOXELGEN_FILES' for t in n.targets))
    assert 'assets/voxel/trainer_colorways.inc' in payload
    print('PASS: all8 garment cards match compiled native RGB555 palettes; connected cutouts, exact catalog tiles, both faces and release payload')


if __name__=='__main__':main()
