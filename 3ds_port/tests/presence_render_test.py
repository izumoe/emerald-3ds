"""Exercise actual presence capture/emission and packed atlas CPU functions."""
import argparse
import re
import subprocess
import tempfile
from pathlib import Path
from voxel_runtime_test import ROOT, function


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--cc', default='gcc')
    parser.add_argument('--sanitize', action='store_true')
    args = parser.parse_args()
    entities = (ROOT / 'src/voxel/voxel_entities.c').read_text()
    voxel = (ROOT / 'src/voxel/ctr_voxel.c').read_text()
    source = r'''
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "voxel_entities.h"
#include "voxel_sprite_slots.h"
#include "3ds_presence.h"
typedef uint8_t u8; typedef uint16_t u16; typedef uint32_t u32;
#define CTR_VOXEL_LIGHTING 1
#define VOXEL_PIXELS_PER_TILE 16.0f
#define VOXEL_SPRITE_MAX_BYTES 4096
#define TILE_SIZE_4BPP 32
#define VOXEL_ENTITY_SOUTH_OFFSET 0.25f
#define VOXEL_SURF_SEAT 0.04f
#define VOXEL_SURF_BODY 0.12f
#define OBJECT_EVENTS_COUNT 16
#define MAX_SPRITES 64
#define MAP_OFFSET 7
#define FEMALE 1
#define DIR_SOUTH 1
#define DIR_EAST 4
#define PLAYER_AVATAR_FLAG_DASH 128
#define PLAYER_AVATAR_FLAG_MACH_BIKE 2
#define PLAYER_AVATAR_FLAG_ACRO_BIKE 4
#define PLAYER_AVATAR_FLAG_SURFING 8
struct Sprite { bool coordOffsetEnabled; } gSprites[MAX_SPRITES];
struct ObjectEvent {
    struct { int x,y; } previousCoords,currentCoords;
    unsigned spriteId,currentElevation,facingDirection;
    bool active,invisible;
} gObjectEvents[OBJECT_EVENTS_COUNT];
static struct { unsigned objectEventId,flags; } gPlayerAvatar;
static struct { struct { u8 mapGroup,mapNum; } location; } save1, *gSaveBlock1Ptr=&save1;
static struct { u8 playerGender; } save2, *gSaveBlock2Ptr=&save2;
static void CB2_Overworld(void) {}
static struct { void (*callback2)(void); bool inBattle; } gMain;
static struct { bool active; } gPaletteFade;
static bool script,locked,cameraPlaying,active=true;
static bool ScriptContext_IsEnabled(void) { return script; }
static bool ArePlayerFieldControlsLocked(void) { return locked; }
static bool CtrVoxel_CameraPlaying(void) { return cameraPlaying; }
static bool CtrPresence_Active(void) { return active; }
static float progress=1;
static float GetMovementProgress(const struct ObjectEvent *obj,const struct Sprite *sp)
{ (void)obj; (void)sp; return progress; }
static unsigned CtrVideo_Texel(unsigned x,unsigned y,unsigned width) {
    unsigned m=0;
    for(unsigned bit=0;bit<3;++bit) m|=((x>>bit)&1)<<(bit*2),m|=((y>>bit)&1)<<(bit*2+1);
    return ((y/8)*(width/8)+x/8)*64+m;
}
static u16 VoxelGrade_RGBA5551(u16 c) { return c; }
'''
    # Use production atlas metadata and writes, including shrink clearing.
    start = entities.index('typedef struct\n{')
    end = entities.index('} VoxelSpriteSlot;', start) + len('} VoxelSpriteSlot;')
    source += entities[start:end] + '\nstatic VoxelSpriteSlot sSlots[VOXEL_SPRITE_SLOTS];\n'
    for sig in ('static unsigned AtlasX(', 'static unsigned AtlasY(',
                'static uint16_t *AtlasBlock(', 'static void DecodeSlot(',
                'static bool GetObjectWorldPos(', 'bool VoxelEntities_CapturePresence(',
                'static bool RefreshPresencePixels('):
        source += function(entities, sig)
    for macro in ('VOXEL_SPRITE_RESERVE', 'VOXEL_SHADOW_RESERVE', 'VOXEL_REFLECTION_RESERVE'):
        source += re.search(r'^#define '+macro+r' .*$', voxel, re.M).group(0) + '\n'
    source += r'''
static struct { bool prepared; u8 surf[3][512]; u16 palette[2][16]; } sPresenceArt;
static CtrPresencePeer peers[40]; static int peerCount;
static bool mountSeen[8]; static unsigned riderCount,mountCount,shadowCount;
static float firstX,firstZ;
static bool VoxelEntities_CapturePresence_unused(void) { return false; }
static int CtrPresence_GetPeers(CtrPresencePeer *out,int max) {
    int n=peerCount<max?peerCount:max; memcpy(out,peers,n*sizeof(*out)); return n;
}
static unsigned VoxelWorld_InstanceCount(void) { return 1; }
static VoxelMapInstance instance={.originX=100,.originY=200};
static const VoxelMapInstance *VoxelWorld_Instance(unsigned i) { (void)i; return &instance; }
static const VoxelMapInstance *VoxelWorld_GetInstanceAt(int x,int y) { (void)x;(void)y; return &instance; }
static float ObjectDeck(const struct ObjectEvent *obj,float x,float z,float *shift) {
    (void)x;(void)z; *shift=.5f; return obj->currentElevation==5 ? 2.0f : 0.0f;
}
static float VoxelRelief_LiftAt(float x,float z) { (void)x;(void)z;return 1; }
static float VoxelRelief_ShiftAt(float x,float z) { (void)x;(void)z;return .75f; }
static float VoxelLighting_SampleAlone(float x,float y,float z) { (void)x;(void)y;(void)z;return 1; }
static bool RefreshPresenceSlot(unsigned index,const CtrPresencePeer *peer,u16 *atlas) {
    unsigned width=peer->state.motion==3||peer->state.motion==4?32:16;
    return RefreshPresencePixels(index,width,32,sPresenceArt.surf[0],sPresenceArt.palette[peer->state.avatar],false,false,0,atlas);
}
static void Add(VoxelBuilder *b) { if(b->count+6>b->capacity) b->dropped++; else b->count+=6; }
static void EmitCastShadow(VoxelBuilder *b,const VoxelSpriteSlot *s,unsigned idx,float x,float z,
                          float rx,float rz,float stretch,float shade,float rise,float deck,float shift) {
    (void)s;(void)idx;(void)x;(void)z;(void)rx;(void)rz;(void)stretch;(void)shade;(void)rise;(void)deck;(void)shift;
    shadowCount++;Add(b);
}
static void EmitDecalShadow(VoxelBuilder *b,const VoxelSpriteSlot *s,unsigned idx,float x,float z,float lift,float shade) {
    (void)s;(void)idx;(void)x;(void)z;(void)lift;(void)shade; shadowCount++;Add(b);
}
static void EmitDecal(VoxelBuilder *b,const VoxelSpriteSlot *s,unsigned idx,float x,float z,float lift,float shade) {
    (void)s;(void)x;(void)z;(void)lift;(void)shade;
    assert(idx>=VOXEL_PRESENCE_SURF_FIRST_SLOT && idx<VOXEL_SPRITE_SLOTS);
    mountSeen[idx-VOXEL_PRESENCE_SURF_FIRST_SLOT]=true; mountCount++; Add(b);
}
static void EmitBillboard(VoxelBuilder *b,const VoxelSpriteSlot *s,unsigned idx,float x,float z,
                         float ox,float oz,float rise,float deck,float shift,float rx,float rz,float stretch,float shade,float scale) {
    (void)s;(void)ox;(void)oz;(void)rx;(void)rz;(void)stretch;(void)shade;(void)scale;
    assert(idx>=32 && idx<72); assert(rise==VOXEL_SURF_SEAT); assert(deck==2 && shift==.5f);
    if(!riderCount) firstX=x,firstZ=z;
    riderCount++;Add(b);
}
'''
    # External declarations in real public headers must match harness stubs.
    source = source.replace('static bool CtrPresence_Active(', 'bool CtrPresence_Active(')
    source = source.replace('static int CtrPresence_GetPeers(', 'int CtrPresence_GetPeers(')
    source = source.replace('static unsigned VoxelWorld_InstanceCount(', 'unsigned VoxelWorld_InstanceCount(')
    source = source.replace('static const VoxelMapInstance *VoxelWorld_Instance(', 'const VoxelMapInstance *VoxelWorld_Instance(')
    source = source.replace('static const VoxelMapInstance *VoxelWorld_GetInstanceAt(', 'const VoxelMapInstance *VoxelWorld_GetInstanceAt(')
    source += function(entities, 'static unsigned EmitPresence(')
    source += r'''
int main(void) {
    static u16 atlas[VOXEL_SPRITE_PIXELS]; static bool occupied[VOXEL_SPRITE_PIXELS];
    u8 pixels[512]; u16 pal[16]={0}; memset(pixels,0x11,sizeof(pixels)); pal[1]=0xffff;
    assert(VOXEL_SPRITE_PIXELS*sizeof(u16)==512*1024);
    assert(VOXEL_DOOR_SLOT==31 && VOXEL_PRESENCE_SLOTS==40);
    for(unsigned slot=0;slot<VOXEL_SPRITE_SLOTS;slot++) {
        unsigned size=slot<32?64:32, bx=AtlasX(slot),by=AtlasY(slot);
        assert(bx+size<=512 && by+size<=512);
        if(slot<32) assert(bx==(slot%8)*64 && by==(slot/8)*64);
        for(unsigned y=0;y<size;y++) for(unsigned x=0;x<size;x++) {
            unsigned t=CtrVideo_Texel(bx+x,by+y,512); assert(!occupied[t]);occupied[t]=true;
        }
    }
    for(unsigned slot=32;slot<VOXEL_SPRITE_SLOTS;slot++) {
        assert(RefreshPresencePixels(slot,32,32,pixels,pal,false,false,0,atlas));
        for(unsigned y=0;y<32;y++)for(unsigned x=0;x<32;x++)
            assert(atlas[CtrVideo_Texel(AtlasX(slot)+x,AtlasY(slot)+y,512)]==0xffff);
        assert(!RefreshPresencePixels(slot,32,32,pixels,pal,false,false,0,atlas));
    }
    /* A bike card shrinking to a narrow walker clears its old right half,
       without touching a neighboring remote cell or any local sprite. */
    assert(RefreshPresencePixels(32,16,32,pixels,pal,true,false,0,atlas));
    for(unsigned y=0;y<32;y++)for(unsigned x=16;x<32;x++)assert(!atlas[CtrVideo_Texel(x,256+y,512)]);
    assert(atlas[CtrVideo_Texel(32,256,512)]==0xffff);
    for(unsigned y=0;y<256;y++)for(unsigned x=0;x<512;x++)assert(!atlas[CtrVideo_Texel(x,y,512)]);
    gMain.callback2=CB2_Overworld;gSprites[0].coordOffsetEnabled=true;
    gObjectEvents[0]=(struct ObjectEvent){.active=true,.facingDirection=3,.currentElevation=5,
        .previousCoords={MAP_OFFSET+3,MAP_OFFSET+8},.currentCoords={MAP_OFFSET+4,MAP_OFFSET+8}};
    progress=.5f;save1.location.mapGroup=2;save1.location.mapNum=3;save2.playerGender=1;
    CtrPresenceState state;
    assert(VoxelEntities_CapturePresence(&state) && state.visible);
    assert(state.xQ8==896 && state.yQ8==2048 && state.avatar==1 && state.facing==3 && state.elevation==5);
    assert(state.motion==1);gPlayerAvatar.flags=PLAYER_AVATAR_FLAG_DASH;
    VoxelEntities_CapturePresence(&state);assert(state.motion==2);
    gPlayerAvatar.flags=PLAYER_AVATAR_FLAG_MACH_BIKE;VoxelEntities_CapturePresence(&state);assert(state.motion==3);
    gPlayerAvatar.flags=PLAYER_AVATAR_FLAG_SURFING;VoxelEntities_CapturePresence(&state);assert(state.motion==4);
    bool *hide[]={&script,&locked,&cameraPlaying,&gPaletteFade.active,&gMain.inBattle,&gObjectEvents[0].invisible};
    for(unsigned i=0;i<sizeof(hide)/sizeof(hide[0]);i++) {
        *hide[i]=true;VoxelEntities_CapturePresence(&state);assert(!state.visible);*hide[i]=false;
    }
    sPresenceArt.prepared=true;sPresenceArt.palette[0][1]=sPresenceArt.palette[1][1]=0xffff;
    memset(sPresenceArt.surf,0x11,sizeof(sPresenceArt.surf));peerCount=40;
    for(unsigned i=0;i<40;i++) peers[i]=(CtrPresencePeer){.id=i+1,.x=3.5f,.y=8,
        .state={.visible=1,.mapGroup=2,.mapNum=3,.avatar=i%2,.facing=1+i%4,.motion=4,.elevation=5}};
    VoxelCamera camera={.targetX=104,.targetZ=208};
    VoxelBuilder sprites={.capacity=VOXEL_SPRITE_RESERVE},shadows={.capacity=VOXEL_SHADOW_RESERVE};
    /* Spend the full local reserve before forty mounted remote peers. */
    sprites.count=VOXEL_SPRITE_LOCAL_SLOTS*36;
    shadows.count=VOXEL_SPRITE_LOCAL_SLOTS*VOXEL_CAST_SHADOW_VERTICES;
    EmitPresence(&sprites,atlas,&camera,&shadows,1,0,1);
    assert(riderCount==40 && mountCount==40 && shadowCount==80);
    assert(firstX==104 && firstZ==208.75f); /* quarter-tile visual foot offset applied once */
    assert(!sprites.dropped && !shadows.dropped);
    assert(sprites.count==32*36+40*12 && shadows.count==32*6+40*12);
    unsigned before=sprites.count;
    peers[0].state.mapNum=99;peers[1].state.visible=0;peers[2].x=NAN;peers[3].x=10000;
    riderCount=mountCount=shadowCount=0;sprites.count=shadows.count=0;
    EmitPresence(&sprites,atlas,&camera,&shadows,1,0,1);assert(riderCount==36 && mountCount==36);
    locked=true;before=sprites.count;EmitPresence(&sprites,atlas,&camera,&shadows,1,0,1);assert(sprites.count==before);
    locked=false;active=false;EmitPresence(&sprites,atlas,&camera,&shadows,1,0,1);assert(sprites.count==before);
    return 0;
}
'''
    with tempfile.TemporaryDirectory(prefix='presence-render-') as tmp:
        path = Path(tmp)
        (path / 'test.c').write_text(source)
        command = [args.cc, '-std=c99', '-Wall', '-Wextra', '-Wno-unused-function', '-I'+str(ROOT/'src/voxel'),
                   '-I'+str(ROOT/'include'), str(path/'test.c'), str(ROOT/'src/voxel/voxel_sprite_slots.c'), '-lm', '-o', str(path/'test')]
        if args.sanitize: command[1:1] = ['-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-g']
        subprocess.run(command, check=True)
        subprocess.run([str(path/'test')], check=True)
    print('PASS: packed presence atlas, canonical capture, visibility and forty mounted avatar geometry capacity')


if __name__ == '__main__': main()
