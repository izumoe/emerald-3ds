/* Sample the exported climb with the same C loader used by the game. */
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
    sample(19.5f, 15.0f, 4.00f, 0.0f);
    sample(19.5f, 15.5f, 3.75f, 0.0f);
    sample(19.5f, 16.0f, 3.50f, 0.0f);
    sample(19.5f, 16.5f, 3.25f, 0.0f);
    sample(19.5f, 17.0f, 3.00f, 0.0f);
    sMap.width = 50; sMap.height = 37;
    sMap.layoutId = (unsigned short)atoi(argv[2]);
    sample(23.5f, 10.0f, 2.00f, 1.0f);
    sample(23.5f, 10.5f, 1.50f, 1.0f);
    sample(23.5f, 11.0f, 1.00f, 1.0f);
    sample(23.5f, 14.0f, 1.00f, 1.0f);
    sample(23.5f, 15.0f, 0.50f, 1.0f);
    sample(23.5f, 16.0f, 0.50f, 11.0f / 16.0f);
    sample(23.5f, 17.0f, 0.50f, 5.0f / 16.0f);
    sample(23.5f, 18.0f, 0.00f, 0.0f);
    VoxelRelief_Shutdown();
    puts("PASS: runtime actor heights and depths on Pyre's stairs");
    return 0;
}
