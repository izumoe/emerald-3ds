"""Execute real local/remote sprite-slot palette refreshes in a host harness."""
import argparse
from pathlib import Path
import subprocess
import tempfile
from voxel_runtime_test import ROOT, function


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--cc', default='gcc')
    parser.add_argument('--sanitize', action='store_true')
    args=parser.parse_args()
    entity=(ROOT/'src/voxel/voxel_entities.c').read_text()
    source=r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
#include "3ds_avatar_palette.h"
#include "3ds_presence.h"
#include "voxel_sprite_slots.h"
#include "voxel_sprite_direction.h"
typedef uint8_t u8;typedef uint16_t u16;typedef uint32_t u32;
#define OBJECT_EVENTS_COUNT 16
#define VOXEL_SPRITE_SLOTS 80
#define VOXEL_SPRITE_MAX_BYTES 4096
#define VOXEL_SPRITE_SLOT_DIM 64
#define ST_OAM_AFFINE_OFF 0
#define TILE_SIZE_4BPP 32
#define DIR_SOUTH 1
#define DIR_EAST 4
#define ANIM_RUN_SOUTH 20
#define ANIM_STD_GO_SOUTH 4
#define PRESENCE_FRAMES 18
#define PRESENCE_FRAME_BYTES 512
struct SpriteFrameImage;
struct ObjectEvent { unsigned graphicsId; } gObjectEvents[16];
struct Sprite { struct { unsigned bpp,affineMode,matrixNum,tileNum,paletteNum,shape,size; } oam; } sprite;
static struct { unsigned objectEventId; } gPlayerAvatar;
static struct { unsigned playerGender; } save,*gSaveBlock2Ptr=&save;
static u8 PLTT[0x400];
static u8 display;
static unsigned decodes;
static u8 CtrCosmetics_DisplayPalette(void) { return display; }
static const u16 original[2][16]={
{0x530e,0x5b5f,0x4b1f,0x3a5b,0x210f,0x3d27,0x30e5,0x28a3,0x1c82,0x779b,0x3b2e,0x2a49,0x2d9f,0x2118,0x7fff,0},
{0x530e,0x677f,0x4a9b,0x3a19,0x296f,0x398c,0x20e5,0x29b4,0x1cc9,0x6f39,0x234d,0x12a8,0x2d9f,0x2118,0x7fff,0}};
'''
    start=entity.index('typedef struct\n{');end=entity.index('} VoxelSpriteSlot;',start)+len('} VoxelSpriteSlot;')
    source+=entity[start:end]+'\nstatic VoxelSpriteSlot sSlots[80];\n'
    source+=r'''
static void DecodeSlot(VoxelSpriteSlot *slot,unsigned index,u16 *atlas) {
    (void)slot;(void)index;(void)atlas;decodes++;
}
static void PictureSize(const struct Sprite *s,const struct ObjectEvent *obj,int *w,int *h) {
    (void)s;(void)obj;*w=16;*h=32;
}
static bool CameraSource(const struct Sprite *s,const struct ObjectEvent *obj,int w,int h,u8 *out,bool *fx,bool *fy) {
    (void)s;(void)obj;(void)w;(void)h;(void)out;(void)fx;(void)fy;return false;
}
static u32 GatherSource(const struct Sprite *s,int w,int h,bool color256,u8 *out) {
    (void)s;(void)color256;memset(out,0x11,w*h/2);return w*h/2;
}
static u8 GetSpriteExtPalette(const struct Sprite *s) { (void)s;return 255; }
static const u16 *CtrVideo_ExtPalette(unsigned p) { (void)p;return original[0]; }
'''
    source+=function(entity,'static bool RefreshSlot(')
    source+=function(entity,'static int FootPadOf(')
    source+=function(entity,'static bool RefreshPresencePixels(')
    source+=r'''
union AnimCmd { int type;struct { int imageValue;bool hFlip,vFlip; } frame; };
struct ObjectEventGraphicsInfo { int width,height;const void *images;const union AnimCmd *const *anims; };
static int sViewQuadrant;
static union AnimCmd commands[24][4];
static const union AnimCmd *anims[24];
static struct ObjectEventGraphicsInfo graphics[6];
static const unsigned sPresenceGraphics[2][3]={{0,1,2},{3,4,5}};
static struct { bool frameValid[2][3][18];u8 pixels[2][3][18][512];u16 palette[2][16]; } sPresenceArt;
static const struct ObjectEventGraphicsInfo *GetObjectEventGraphicsInfo(unsigned id) { assert(id<6);return &graphics[id]; }
'''
    source+=function(entity,'static bool RefreshPresenceSlot(')
    source+=r'''
int main(void) {
    u16 atlas[1],expected[16];u8 before[0x400];
    for(unsigned sex=0;sex<2;sex++) {
        save.playerGender=sex;memcpy(PLTT+0x200,original[sex],32);memcpy(before,PLTT,sizeof(PLTT));
        for(unsigned style=0;style<4;style++) {
            display=style;decodes=0;
            bool changed=RefreshSlot(0,&sprite,&gObjectEvents[0],atlas);
            CtrAvatarPalette_Apply(expected,original[sex],sex,style);
            assert(changed && decodes==1 && !memcmp(sSlots[0].palette,expected,32));
            assert(!RefreshSlot(0,&sprite,&gObjectEvents[0],atlas));assert(decodes==1);
            /* NPC and field-effect pictures sharing player palette RAM must
               never inherit the player's selected clothes. */
            RefreshSlot(1,&sprite,&gObjectEvents[1],atlas);
            RefreshSlot(2,&sprite,NULL,atlas);
            assert(!memcmp(sSlots[1].palette,original[sex],32));
            assert(!memcmp(sSlots[2].palette,original[sex],32));
            assert(!memcmp(PLTT,before,sizeof(PLTT)));
        }
    }
    for(unsigned i=0;i<24;i++)anims[i]=commands[i];
    for(unsigned i=0;i<6;i++)graphics[i]=(struct ObjectEventGraphicsInfo){16,32,(void*)1,anims};
    for(unsigned sex=0;sex<2;sex++) {
        memcpy(sPresenceArt.palette[sex],original[sex],32);
        for(unsigned kind=0;kind<3;kind++)for(unsigned frame=0;frame<18;frame++) {
            sPresenceArt.frameValid[sex][kind][frame]=true;
            memset(sPresenceArt.pixels[sex][kind][frame],0x11,512);
        }
        for(unsigned style=0;style<4;style++)for(unsigned facing=1;facing<=4;facing++) {
            CtrPresencePeer peer={.state={.avatar=sex,.facing=facing},.palette=style};
            /* Pick a fresh slot, then test camera-facing palette refreshes
               and the no-change cache without altering source palettes. */
            sSlots[32].valid=false;
            for(unsigned quadrant=0;quadrant<4;quadrant++) {
                sViewQuadrant=quadrant;RefreshPresenceSlot(32,&peer,atlas);
                CtrAvatarPalette_Apply(expected,original[sex],sex,style);
                assert(!memcmp(sSlots[32].palette,expected,32));
                assert(!RefreshPresenceSlot(32,&peer,atlas));
            }
            assert(!memcmp(sPresenceArt.palette[sex],original[sex],32));
            /* The shared mount decoder gets the untouched original palette. */
            RefreshPresencePixels(72,32,32,sPresenceArt.pixels[sex][0][0],sPresenceArt.palette[sex],false,false,0,atlas);
            assert(!memcmp(sSlots[72].palette,original[sex],32));
        }
    }
    return 0;
}
'''
    with tempfile.TemporaryDirectory(prefix='avatar-render-') as tmp:
        p=Path(tmp);(p/'test.c').write_text(source)
        command=[args.cc,'-std=c99','-Wall','-Wextra','-Werror','-I'+str(ROOT/'include'),'-I'+str(ROOT/'src/voxel'),str(p/'test.c'),str(ROOT/'src/3ds_avatar_palette.c'),str(ROOT/'src/voxel/voxel_sprite_slots.c'),'-lm','-o',str(p/'test')]
        if args.sanitize:command[1:1]=['-fsanitize=address,undefined','-fno-omit-frame-pointer','-g']
        subprocess.run(command,check=True);subprocess.run([str(p/'test')],check=True)
    print('PASS: actual local/remote palette refresh, player-only isolation, camera directions and unchanged-cache behavior')


if __name__=='__main__':main()
