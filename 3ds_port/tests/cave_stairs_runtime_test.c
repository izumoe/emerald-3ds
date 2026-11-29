/* Exercise the packed cave stairs with the same height/depth lookups as actors. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "voxel_relief.h"

static VoxelMapInstance sMap;
const VoxelMapInstance *VoxelWorld_GetInstanceAt(int x, int y)
{ (void)x; (void)y; return &sMap; }
static void close_to(float value, float want)
{ assert(fabsf(value - want) < 0.003f); }
static void flight(int x, int y, float top)
{
    float foot;
    int ground, wall;
    unsigned sides = 0;
    assert(VoxelRelief_Cut(&sMap, x + sMap.originX, y + sMap.originY,
                           &foot, &ground, &wall, &sides) != -1);
    assert((sides & VOXEL_RELIEF_STEPS) != 0);
    for (int i = 0; i < 8; ++i)
    {
        float t = i / 8.0f;
        float wx = sMap.originX + x + .5f;
        float wz = sMap.originY + y + t;
        close_to(VoxelRelief_LiftAt(wx, wz), top - t);
        /* A half-tile run opens the treads: previously drawn depth equalled
         * height, collapsing the whole flight to one world-z position. */
        close_to(VoxelRelief_ShiftAt(wx, wz), .5f * (top - t));
    }
}
int main(void)
{
    assert(VoxelRelief_Init());
    memset(&sMap, 0, sizeof(sMap));
    sMap.originX = 3; sMap.originY = 4;
    sMap.layoutId = RUSTURF_LAYOUT; sMap.width = 36; sMap.height = 24;
    close_to(VoxelRelief_DepthFactor(&sMap, sMap.originY), .5f);
    close_to(VoxelRelief_DepthFactor(&sMap, sMap.originY + sMap.height), .5f);
    flight(8, 3, 2.0f);
    flight(4, 6, 1.0f);
    flight(29, 10, 1.0f);
    sMap.layoutId = GRANITE_B1_LAYOUT; sMap.width = 32; sMap.height = 26;
    close_to(VoxelRelief_DepthFactor(&sMap, sMap.originY), .5f);
    close_to(VoxelRelief_DepthFactor(&sMap, sMap.originY + sMap.height), .5f);
    close_to(VoxelRelief_LiftAt(sMap.originX + 25.5f, sMap.originY + 1.5f), 3.0f);
    close_to(VoxelRelief_ShiftAt(sMap.originX + 25.5f, sMap.originY + 1.5f), 1.5f);
    close_to(VoxelRelief_LiftAt(sMap.originX + 9.5f, sMap.originY + 8.5f), 2.0f);
    close_to(VoxelRelief_ShiftAt(sMap.originX + 9.5f, sMap.originY + 8.5f), 1.0f);
    for (int i = 0; i < 16; ++i)
    {
        float t = i / 8.0f;
        float wx = sMap.originX + 9.5f;
        float wz = sMap.originY + 9.0f + t;
        close_to(VoxelRelief_LiftAt(wx, wz), 2.0f - t);
        close_to(VoxelRelief_ShiftAt(wx, wz), .5f * (2.0f - t));
    }
    sMap.layoutId = GRANITE_LAYOUT; sMap.width = 32; sMap.height = 26;
    close_to(VoxelRelief_DepthFactor(&sMap, sMap.originY), 1.0f);
    for (int i = 0; i < 8; ++i)
    {
        float t = i / 8.0f;
        float wx = sMap.originX + 15.5f;
        float wz = sMap.originY + 13.0f + t;
        close_to(VoxelRelief_LiftAt(wx, wz), 1.0f - t);
        close_to(VoxelRelief_ShiftAt(wx, wz), 0.0f);
    }
    VoxelRelief_Shutdown();
    puts("PASS: Granite and all three Rusturf stair heights and depth offsets");
    return 0;
}
