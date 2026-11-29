/* Load the actual study pack and relief. Check paths, not just one deck cell. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "voxel_building.h"
#include "voxel_relief.h"

static VoxelMapInstance sMap;
const VoxelMapInstance *VoxelWorld_GetInstanceAt(int x, int y)
{ (void)x; (void)y; return &sMap; }
void VoxelBuilder_Tri(VoxelBuilder *b, const VoxelVertex *a, const VoxelVertex *c,
                      const VoxelVertex *d) { (void)b;(void)a;(void)c;(void)d; }
void VoxelBuilder_Quad(VoxelBuilder *b, const VoxelVertex *a, const VoxelVertex *c,
                       const VoxelVertex *d, const VoxelVertex *e)
{ (void)b;(void)a;(void)c;(void)d;(void)e; }
float VoxelBuilder_StretchZ(const VoxelBuilder *b, float z) { (void)b;return z; }
int VoxelWorld_GetMetatileId(int x, int y) { (void)x;(void)y;return 0x201; }
static int closef(float x, float y) { return fabsf(x-y) < 0.002f; }

static void position(float x,float z,unsigned elevation,float *height,float *depth)
{
    float lift=0.0f,shift=0.0f;
    x += sMap.originX; z += sMap.originY;
    VoxelBuildings_DeckTransformAt(&sMap,x,z,elevation,&lift,&shift);
    *height=VoxelRelief_LiftAt(x,z)+lift;
    *depth=z+VoxelRelief_ShiftAt(x,z)+shift;
}
int main(void)
{
    memset(&sMap,0,sizeof(sMap));
    sMap.layoutId=VICTORY_LAYOUT; sMap.originX=10;sMap.originY=20;
    sMap.width=46;sMap.height=31;
    assert(VoxelBuildings_Init());assert(VoxelRelief_Init());
    /* Every fractional step across the upper span meets the raised landings.
       15 means shared in the map; the game's update retains incoming 4/3. */
    for (float x=19.5f;x<=32.5f;x+=.125f)
        for (float z=8.125f;z<10.0f;z+=.25f)
        {
            float h,depth;position(x,z,4,&h,&depth);
            assert(closef(h,2.0f));assert(closef(depth,z+sMap.originY));
        }
    /* On both shared columns the lower actor is directly below the upper,
       including fractional steps on both sides of each tile boundary. */
    for (float x=25.125f;x<27.0f;x+=.25f)
        for (float z=8.125f;z<10.0f;z+=.125f)
        {
            float upper,under,zu,zl;
            position(x,z,4,&upper,&zu);position(x,z,3,&under,&zl);
            assert(closef(upper,2.0f));assert(closef(under,0.0f));
            assert(closef(zu,zl));
        }
    /* Stairs descend smoothly to the lower floor on both approaches. */
    for (int x=21;x<=32;x+=11)
        for (float z=10.0f;z<12.0f;z+=.0625f)
        {
            float h,depth;position(x+.5f,z,4,&h,&depth);
            assert(closef(h,12.0f-z));assert(closef(depth,z+sMap.originY));
        }
    VoxelRelief_Shutdown();VoxelBuildings_Shutdown();
    puts("PASS: upper crossing, shared underpass, both stairs, fractional steps and map origin");
    return 0;
}
