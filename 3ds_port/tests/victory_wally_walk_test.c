/* Wally's scripted walk and the route under his bridge use the real loaders. */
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
                      const VoxelVertex *d) { (void)b; (void)a; (void)c; (void)d; }
void VoxelBuilder_Quad(VoxelBuilder *b, const VoxelVertex *a, const VoxelVertex *c,
                       const VoxelVertex *d, const VoxelVertex *e)
{ (void)b; (void)a; (void)c; (void)d; (void)e; }
float VoxelBuilder_StretchZ(const VoxelBuilder *b, float z) { (void)b; return z; }
int VoxelWorld_GetMetatileId(int x, int y) { (void)x; (void)y; return 0x201; }

static int closef(float a, float b) { return fabsf(a - b) < .003f; }
static void sample(float x, float z, unsigned elevation, float *height, float *depth)
{
    float lift = 0.0f, shift = 0.0f;
    x += sMap.originX; z += sMap.originY;
    VoxelBuildings_DeckTransformAt(&sMap, x, z, elevation, &lift, &shift);
    *height = VoxelRelief_LiftAt(x, z) + lift;
    *depth = z + VoxelRelief_ShiftAt(x, z) + shift;
}

int main(void)
{
    memset(&sMap, 0, sizeof(sMap));
    sMap.layoutId = VICTORY_LAYOUT;
    sMap.originX = 10; sMap.originY = 20; sMap.width = 46; sMap.height = 45;
    assert(VoxelBuildings_Init()); assert(VoxelRelief_Init());
    /* Wally starts at (12,25), walks left ten tiles, then up. */
    for (float x = 2.125f; x < 15.0f; x += .125f)
        for (float z = 25.125f; z < 27.0f; z += .25f)
        {
            float h, depth; sample(x, z, 4, &h, &depth);
            assert(closef(h, 1.0f)); assert(closef(depth, z + sMap.originY));
        }
    for (float x = 7.125f; x < 10.0f; x += .25f)
        for (float z = 25.125f; z < 27.0f; z += .125f)
        {
            float above, below, az, bz;
            sample(x, z, 4, &above, &az); sample(x, z, 3, &below, &bz);
            assert(closef(above, 1.0f)); assert(closef(below, 0.0f));
            assert(closef(az, bz));
        }
    for (float z = 27.0f; z < 29.0f; z += .0625f)
    {
        float h, depth; sample(13.5f, z, 4, &h, &depth);
        assert(closef(h, (29.0f - z) / 2.0f));
        assert(closef(depth, z + sMap.originY));
    }
    for (int x = 2; x <= 3; ++x)
        for (int z = 23; z <= 24; ++z)
        {
            float h, depth; sample(x + .5f, z + .5f, 4, &h, &depth);
            assert(closef(h, 1.0f)); assert(closef(depth, z + .5f + sMap.originY));
        }
    VoxelRelief_Shutdown(); VoxelBuildings_Shutdown();
    puts("PASS: Wally's approach, lower route, stairs, fractional movement and map origin");
    return 0;
}
