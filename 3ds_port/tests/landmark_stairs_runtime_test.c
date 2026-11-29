/* Exercise the actual runtime height and depth lookups on the walkable paths. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "voxel_relief.h"

static VoxelMapInstance sMap;
const VoxelMapInstance *VoxelWorld_GetInstanceAt(int x, int y)
{ (void)x; (void)y; return &sMap; }

static int close_enough(float a, float b) { return fabsf(a - b) < 0.003f; }
static void check(float x, float z, float height, float shift)
{
    x += sMap.originX;
    z += sMap.originY;
    assert(close_enough(VoxelRelief_LiftAt(x, z), height));
    assert(close_enough(VoxelRelief_ShiftAt(x, z), shift));
}

static void stairs(int x, int y)
{
    float foot;
    int ground, wall;
    unsigned sides = 0;
    assert(VoxelRelief_Cut(&sMap, x+sMap.originX, y+sMap.originY,
                           &foot, &ground, &wall, &sides) != -1);
    assert((sides & VOXEL_RELIEF_STEPS) != 0);
}

int main(void)
{
    assert(VoxelRelief_Init());
    memset(&sMap, 0, sizeof(sMap));
    sMap.originX = 3; sMap.originY = 4;

    sMap.layoutId = LILY_LAYOUT; sMap.width = 80; sMap.height = 40;
    for (int y = 7; y <= 8; ++y)
        for (int x = 11; x <= 12; ++x)
            stairs(x, y);
    for (int i = 0; i < 16; ++i)
    {
        float z = 7.0f + i / 8.0f;
        check(11.5f, z, 10.0f - (z - 7.0f) * .5f, 9.5f);
    }

    sMap.layoutId = MOSS_LAYOUT; sMap.width = 80; sMap.height = 40;
    for (int x = 63; x <= 65; ++x)
        for (int y = 18; y <= 22; ++y)
            if (y != 20) stairs(x, y);
    for (int i = 0; i < 16; ++i)
    {
        float t = i / 8.0f;
        check(64.5f, 18.0f+t, 8.0f-t, 6.0f);
        check(64.5f, 21.0f+t, 6.0f-t, 6.0f);
    }
    check(64.5f, 20.5f, 6.0f, 6.0f);

    sMap.layoutId = SLATE_LAYOUT; sMap.width = 40; sMap.height = 50;
    for (int x = 30; x <= 31; ++x)
    {
        check(x+.5f, 26.75f, .25f, 0.f);
        for (int i = 0; i <= 8; ++i)
        {
            float t = i / 16.0f;
            check(x+.5f, 27.f+t, .25f - .5f*t, 0.f);
        }
    }
    VoxelRelief_Shutdown();
    puts("PASS: three landmark flights, continuous actor heights and independent depth offsets");
    return 0;
}
