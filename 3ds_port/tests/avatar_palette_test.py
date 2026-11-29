"""Compile the portable clothing palette helper against original palette fixtures.

With a prepared game tree, also check every pixel of four directions of the
actual walking/running/bike/surf artwork. No original sprite data is embedded.
"""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
ORIGINAL = (
    (0x530e, 0x5b5f, 0x4b1f, 0x3a5b, 0x210f, 0x3d27, 0x30e5, 0x28a3,
     0x1c82, 0x779b, 0x3b2e, 0x2a49, 0x2d9f, 0x2118, 0x7fff, 0x0000),
    (0x530e, 0x677f, 0x4a9b, 0x3a19, 0x296f, 0x398c, 0x20e5, 0x29b4,
     0x1cc9, 0x6f39, 0x234d, 0x12a8, 0x2d9f, 0x2118, 0x7fff, 0x0000),
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--cc', default='gcc')
    parser.add_argument('--sanitize', action='store_true')
    parser.add_argument('--tree', type=Path)
    args = parser.parse_args()
    trees = [args.tree] if args.tree else [ROOT.parent, ROOT.parent/'build/production']
    tree = next((p for p in trees if (p/'graphics/object_events/palettes/brendan.gbapal').is_file()), None)
    if args.tree and tree is None:
        raise SystemExit('The requested game tree has no original trainer palettes')
    art = []
    if tree:
        for sex, name in enumerate(('brendan', 'may')):
            palette = tree/'graphics/object_events/palettes'/f'{name}.gbapal'
            assert struct.unpack('<16H', palette.read_bytes()) == ORIGINAL[sex], palette
            for kind in ('walking', 'running', 'mach_bike', 'surfing'):
                path = tree/'graphics/object_events/pics/people'/name/(kind+'.4bpp')
                if not path.is_file():
                    raise SystemExit(f'Build original 4bpp trainer art first: {path}')
                art.append((sex, 16 if kind in ('walking', 'running') else 32, kind == 'surfing', path))
    source = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "3ds_avatar_palette.h"
#include "voxel_sprite_slots.h"
'''
    source += 'static const uint16_t original[2][16] = {'
    source += ','.join('{'+','.join(hex(c) for c in colors)+'}' for colors in ORIGINAL) + '};\n'
    source += r'''
static void Art(unsigned sex,unsigned width,bool surf,const char *path) {
    uint8_t picture[8192];
    FILE *file=fopen(path,"rb");assert(file);
    size_t length=fread(picture,1,sizeof(picture),file);assert(!ferror(file));fclose(file);
    for(unsigned direction=0;direction<4;direction++) {
        unsigned frame=direction==3?2:direction;
        if(surf) frame*=2;
        unsigned bytes=width*32/2;assert((frame+1)*bytes<=length);
        const uint8_t *tiles=picture+frame*bytes;
        for(unsigned palette=1;palette<=3;palette++) {
            uint16_t out[16];unsigned changed=0,untouched=0;
            CtrAvatarPalette_Apply(out,original[sex],sex,palette);
            for(unsigned y=0;y<32;y++)for(unsigned x=0;x<width;x++) {
                unsigned index=VoxelSlots_TilePixel(tiles,width,direction==3?width-1-x:x,y,false);
                if(index>=10 && index<=13) {assert(out[index]!=original[sex][index]);changed++;}
                else {assert(out[index]==original[sex][index]);untouched++;}
            }
            assert(changed && untouched);
        }
    }
}
int main(void) {
    for(unsigned sex=0;sex<2;sex++) {
        uint16_t source[16],out[16],inplace[16],previous[16]={0};
        memcpy(source,original[sex],sizeof(source));
        CtrAvatarPalette_Apply(out,source,sex,0);assert(!memcmp(out,source,sizeof(out)));
        for(unsigned palette=1;palette<=3;palette++) {
            CtrAvatarPalette_Apply(out,source,sex,palette);
            memcpy(inplace,source,sizeof(inplace));CtrAvatarPalette_Apply(inplace,inplace,sex,palette);
            assert(!memcmp(inplace,out,sizeof(out)));
            for(unsigned i=0;i<16;i++) {
                if(i>=10 && i<=13) assert(out[i]!=source[i]);
                else assert(out[i]==source[i]); /* skin/hair/eyes/white/outline/transparent */
            }
            assert(!memcmp(source,original[sex],sizeof(source)));
            if(palette>1) assert(memcmp(out,previous,sizeof(out)));
            memcpy(previous,out,sizeof(out));
        }
        CtrAvatarPalette_Apply(out,source,sex,255);assert(!memcmp(out,source,sizeof(out)));
        CtrAvatarPalette_Apply(out,source,255,1);assert(!memcmp(out,source,sizeof(out)));
        for(unsigned palette=1;palette<=3;palette++) {
            memset(source,0,sizeof(source));CtrAvatarPalette_Apply(out,source,sex,palette);
            assert(!memcmp(out,source,sizeof(out))); /* full black fade */
            for(unsigned i=0;i<16;i++)source[i]=0x7fff;
            CtrAvatarPalette_Apply(out,source,sex,palette);assert(!memcmp(out,source,sizeof(out)));
            memcpy(source,original[sex],sizeof(source));
            source[14]=source[15]=0x2312;CtrAvatarPalette_Apply(out,source,sex,palette);
            for(unsigned i=10;i<=13;i++)assert(out[i]==0x2312); /* colored fade endpoint */
            memcpy(source,original[sex],sizeof(source));source[14]=0x3def;
            CtrAvatarPalette_Apply(out,source,sex,palette);
            for(unsigned i=10;i<=13;i++)assert((out[i]&31)<=15 && ((out[i]>>5)&31)<=15 && ((out[i]>>10)&31)<=15);
        }
    }
'''
    for sex, width, surf, path in art:
        source += f'Art({sex},{width},{str(surf).lower()},{json.dumps(str(path))});\n'
    source += 'return 0;\n}\n'
    with tempfile.TemporaryDirectory(prefix='avatar-palette-') as tmp:
        p = Path(tmp)
        (p/'test.c').write_text(source)
        command = [args.cc, '-std=c99', '-Wall', '-Wextra', '-Werror', '-Wno-unused-function',
                   '-I'+str(ROOT/'include'), '-I'+str(ROOT/'src/voxel'), str(p/'test.c'),
                   str(ROOT/'src/3ds_avatar_palette.c'), str(ROOT/'src/voxel/voxel_sprite_slots.c'), '-lm', '-o', str(p/'test')]
        if args.sanitize:
            command[1:1] = ['-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-g']
        subprocess.run(command, check=True)
        subprocess.run([str(p/'test')], check=True)
    print('PASS: original palette identity, clothing-only ramps, skin/hair/eye/outline protection, fades and fallback')
    print(f'PASS: four directions of {len(art)} original trainer artwork sheets' if art else 'Original art unavailable; fixture checks only (use --tree after building artwork).')


if __name__ == '__main__':
    main()
