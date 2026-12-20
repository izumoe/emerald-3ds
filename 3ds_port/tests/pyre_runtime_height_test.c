/* Sample the exported climb with the same C loader used by the game.
 * VoxelRelief_ShiftAt is the drawn shift: the cell's depth less the lean
 * (VOXEL_RELIEF_LEAN_DEFAULT 0.75) times its lift. The climb's cells carry a
 * zero depth; the summit's carry none (the loader reads the heights). */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "voxel_relief.h"

static VoxelMapInstance sMap;
const VoxelMapInstance *VoxelWorld_GetInstanceAt(int x, int y)
{
    return x >= sMap.originX && x < sMap.originX + sMap.width
        && y >= sMap.originY && y < sMap.originY + sMap.height ? &sMap : NULL;
}

static void sample(float x, float y, float height, float depth)
{
    assert(fabsf(VoxelRelief_LiftAt(x + sMap.originX, y + sMap.originY) - height) < .01f);
    assert(fabsf(VoxelRelief_ShiftAt(x + sMap.originX, y + sMap.originY) - depth) < .01f);
}

int main(int argc, char **argv)
{
    assert(argc == 3);
    memset(&sMap, 0, sizeof(sMap));
    sMap.originX = 10; sMap.originY = 20;
    sMap.width = 38; sMap.height = 51;
    sMap.layoutId = (unsigned short)atoi(argv[1]);
    assert(VoxelRelief_Init());
    sample(19.5f, 15.0f, 4.00f, -3.0f);
    sample(19.5f, 15.5f, 3.9375f, -2.8125f);
    sample(19.5f, 16.0f, 3.6875f, -2.625f);
    sample(19.5f, 16.5f, 3.4375f, -2.4375f);
    sample(19.5f, 17.0f, 3.00f, -2.25f);
    sMap.width = 50; sMap.height = 37;
    sMap.layoutId = (unsigned short)atoi(argv[2]);
    sample(23.5f, 10.0f, 3.00f, 0.75f);
    sample(23.5f, 10.5f, 2.875f, 0.625f);
    sample(23.5f, 11.0f, 2.00f, 0.50f);
    sample(23.5f, 14.0f, 2.00f, 0.50f);
    sample(23.5f, 15.0f, 1.00f, 0.25f);
    sample(23.5f, 16.0f, 1.00f, 0.25f);
    sample(23.5f, 17.0f, 1.00f, 0.25f);
    sample(23.5f, 18.0f, 0.00f, 0.0f);
    VoxelRelief_Shutdown();
    puts("PASS: runtime actor heights and depths on Pyre's stairs");
    return 0;
}
