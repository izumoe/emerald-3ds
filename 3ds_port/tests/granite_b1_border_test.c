/* Exercise the actual B1F border profile at a translated map origin. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "../src/voxel/voxel_mesh_builder.c"

static VoxelMapInstance sMap;
const VoxelMapInstance *VoxelWorld_GetInstanceAt(int x, int y)
{ (void)x; (void)y; return &sMap; }
static void near(float a, float b) { assert(fabsf(a - b) < .001f); }
static float expected(float y)
{ return 1.0f + fminf(2.0f, fmaxf(0.0f, 11.0f - y)); }
int main(void)
{
    assert(VoxelRelief_Init());
    memset(&sMap, 0, sizeof(sMap));
    sMap.layoutId = 133; sMap.width = 32; sMap.height = 26;
    sMap.originX = 3; sMap.originY = 4;
    for (int row = -2; row <= 27; ++row)
        for (int side = 0; side < 2; ++side)
        {
            float ha, hb, da, db;
            int x = sMap.originX + (side ? sMap.width : -1);
            int y = sMap.originY + row;
            assert(GraniteB1BorderProfile(&sMap, x, y, &ha, &hb, &da, &db));
            near(ha, expected(row)); near(hb, expected(row + 1));
            near(da, ha * .5f); near(db, hb * .5f);
        }
    for (int x = 0; x < sMap.width; ++x)
    {
        float ha, hb, da, db;
        assert(GraniteB1BorderProfile(&sMap, sMap.originX + x, sMap.originY - 1,
                                      &ha, &hb, &da, &db));
        near(ha, 3.0f); near(hb, 3.0f); near(da, 1.5f); near(db, 1.5f);
        assert(GraniteB1BorderProfile(&sMap, sMap.originX + x, sMap.originY + sMap.height,
                                      &ha, &hb, &da, &db));
        near(ha, 1.0f); near(hb, 1.0f); near(da, .5f); near(db, .5f);
    }
    sMap.layoutId = 129;
    float a, b, c, d;
    assert(!GraniteB1BorderProfile(&sMap, 0, 0, &a, &b, &c, &d));
    VoxelRelief_Shutdown();
    puts("PASS: the real B1F border profile follows both heights and depth without gaps");
    return 0;
}
