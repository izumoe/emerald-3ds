/* The model front and the actor can use different terrain-depth lattices. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "voxel_building.h"
#include "voxel_relief.h"
#include "voxel_sprite_slots.h"

static VoxelMapInstance sMap;
const VoxelMapInstance *VoxelWorld_GetInstanceAt(int x, int y)
{ (void)x; (void)y; return &sMap; }
void VoxelBuilder_Tri(VoxelBuilder *b, const VoxelVertex *a, const VoxelVertex *c, const VoxelVertex *d)
{ (void)b; (void)a; (void)c; (void)d; }
void VoxelBuilder_Quad(VoxelBuilder *b, const VoxelVertex *a, const VoxelVertex *c,
                       const VoxelVertex *d, const VoxelVertex *e)
{ (void)b; (void)a; (void)c; (void)d; (void)e; }
float VoxelBuilder_StretchZ(const VoxelBuilder *b, float z) { (void)b; return z; }
int VoxelWorld_GetMetatileId(int x, int y) { (void)x; (void)y; return 0x201; }
static int close_enough(float a, float b) { return fabsf(a-b) < .003f; }

int main(void)
{
    float front = 0, modelDepth = 0, rawPush = 0;
    memset(&sMap, 0, sizeof(sMap));
    sMap.layoutId = LILY_LAYOUT; sMap.width = 80; sMap.height = 40;
    sMap.originX = 3; sMap.originY = 4; sMap.lift = 16;
    assert(VoxelBuildings_Init() && VoxelRelief_Init());

    /* After exiting the museum, the sprite is in the doorway tile. Its
     * depth is blended independently of the building's anchored depth. */
    float x = 11.5f + sMap.originX, z = 6.75f + sMap.originY;
    assert(VoxelBuildings_FrontDepthAt(&sMap, 11+sMap.originX, 6+sMap.originY,
                                       x-.4f, x+.4f, .25f, &front, &modelDepth));
    assert(close_enough(front, 7.f+sMap.originY));
    assert(close_enough(modelDepth, 4.f));
    assert(VoxelSlots_ModelFacePush(front, z, 1.f/16.f, .5f, &rawPush));
    float drawnFront = VoxelRelief_StretchZ(&sMap, front+modelDepth) + VoxelRelief_Base(&sMap);
    float drawnFeet = z + VoxelRelief_ShiftAt(x, z);
    float needed = fmaxf(0.f, drawnFront-drawnFeet+1.f/16.f);
    assert(close_enough(rawPush, .3125f));
    assert(close_enough(needed, .75f));
    assert(drawnFeet+rawPush < drawnFront);
    assert(drawnFeet+needed > drawnFront);

    VoxelRelief_Shutdown(); VoxelBuildings_Shutdown();
    puts("PASS: independent terrain depth keeps the exiting player in front of the museum");
    return 0;
}
