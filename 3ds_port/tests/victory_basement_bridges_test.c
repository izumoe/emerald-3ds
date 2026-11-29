/* Exercise all basement decks, approaches and shared paths with game code. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "voxel_building.h"
#include "voxel_relief.h"
#include "victory_basement_fixtures.h"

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
    sMap.originX = 10; sMap.originY = 20; sMap.width = 46; sMap.height = 31;
    assert(VoxelBuildings_Init()); assert(VoxelRelief_Init());
    for (unsigned i = 0; i < sizeof(kDeck) / sizeof(*kDeck); ++i)
    {
        sMap.layoutId = kDeck[i].layout;
        for (int x = 1; x <= 7; x += 3)
            for (int z = 1; z <= 7; z += 3)
            {
                float a, b, az, bz, px = kDeck[i].x + x / 8.0f, pz = kDeck[i].y + z / 8.0f;
                sample(px, pz, 4, &a, &az);
                assert(closef(a, kDeck[i].height / 16.0f));
                assert(closef(az, pz + sMap.originY));
                if (kDeck[i].gate)
                {
                    sample(px, pz, 3, &b, &bz);
                    assert(closef(b, 0.0f)); assert(closef(az, bz));
                }
            }
    }
    for (unsigned i = 0; i < sizeof(kUpper) / sizeof(*kUpper); ++i)
    {
        float h, depth; sMap.layoutId = kUpper[i].layout;
        sample(kUpper[i].x + .5f, kUpper[i].y + .5f, 4, &h, &depth);
        assert(closef(h, 1.0f)); assert(closef(depth, kUpper[i].y + .5f + sMap.originY));
    }
    sMap.layoutId = B1F_LAYOUT;
    for (int side = 0; side < 2; ++side)
        for (float dz = 0; dz < 2; dz += .0625f)
        {
            float h, depth, x = side ? 41.5f : 32.5f, z = (side ? 23.0f : 17.0f) + dz;
            sample(x, z, 4, &h, &depth);
            assert(closef(h, 1.0f - dz / 2.0f)); assert(closef(depth, z + sMap.originY));
        }
    sMap.layoutId = B2F_LAYOUT;
    for (int i = 1; i < 4; ++i)
    {
        float h, depth, f = i / 4.0f;
        sample(6.0f + f, 18.5f, 4, &h, &depth); assert(closef(h, f));
        sample(40.0f + f, 19.5f, 4, &h, &depth); assert(closef(h, 1.0f - f));
        sample(39.5f, 17.0f + f, 4, &h, &depth); assert(closef(h, f));
    }
    VoxelRelief_Shutdown(); VoxelBuildings_Shutdown();
    puts("PASS: basement decks, shared lower paths, stairs, ramps and map origins");
    return 0;
}
