/* Runtime checks for every 1F bridge, shared lower cell, and stair flight. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "voxel_building.h"
#include "voxel_relief.h"
#include "victory_1f_fixtures.h"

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
    sMap.layoutId = VICTORY_LAYOUT; sMap.originX = 10; sMap.originY = 20;
    sMap.width = 46; sMap.height = 45;
    assert(VoxelBuildings_Init()); assert(VoxelRelief_Init());
    for (unsigned i = 0; i < sizeof(kDeck) / sizeof(*kDeck); ++i)
        for (int x = 1; x <= 7; x += 3)
            for (int z = 1; z <= 7; z += 3)
            {
                float a, b, az, bz, px = kDeck[i].x + x / 8.0f, pz = kDeck[i].y + z / 8.0f;
                sample(px, pz, 4, &a, &az);
                assert(closef(a, 1.0f)); assert(closef(az, pz + sMap.originY));
                if (kDeck[i].gate)
                {
                    sample(px, pz, 3, &b, &bz);
                    assert(closef(b, 0.0f)); assert(closef(az, bz));
                }
            }
    for (unsigned i = 0; i < sizeof(kUpper) / sizeof(*kUpper); ++i)
    {
        float h, depth; sample(kUpper[i].x + .5f, kUpper[i].y + .5f, 4, &h, &depth);
        assert(closef(h, 1.0f)); assert(closef(depth, kUpper[i].y + .5f + sMap.originY));
    }
    for (unsigned i = 0; i < sizeof(kStairs) / sizeof(*kStairs); ++i)
        for (int j = 0; j < 4; ++j)
        {
            float h, depth, z = kStairs[i].y + j / 4.0f;
            sample(kStairs[i].x + .5f, z, 4, &h, &depth);
            assert(closef(h, kStairs[i].height[j] / 16.0f));
            assert(closef(depth, z + sMap.originY));
        }
    VoxelRelief_Shutdown(); VoxelBuildings_Shutdown();
    puts("PASS: every 1F bridge, shared lower route, landing, stair and map origin");
    return 0;
}
