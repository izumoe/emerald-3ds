/* Sample both summit variants with the terrain loader used in-game. */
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

static void sample(float x, float y, float height)
{
    assert(fabsf(VoxelRelief_LiftAt(x + sMap.originX, y + sMap.originY) - height) < .01f);
    assert(fabsf(VoxelRelief_ShiftAt(x + sMap.originX, y + sMap.originY)) < .01f);
}

int main(int argc, char **argv)
{
    assert(argc == 3);
    memset(&sMap, 0, sizeof(sMap));
    sMap.originX = 10; sMap.originY = 20;
    sMap.width = 27; sMap.height = 24;
    assert(VoxelRelief_Init());
    for (int i = 1; i < argc; i++) {
        sMap.layoutId = (unsigned short)atoi(argv[i]);
        sample(14.5f, 7.5f, 1.0f);   /* Rayquaza */
        sample(14.5f, 9.5f, 1.0f);   /* trigger and player */
        sample(11.5f, 13.0f, 1.0f);
        sample(11.5f, 13.5f, .75f);
        sample(11.5f, 14.0f, .5f);
        sample(11.5f, 14.5f, .25f);
        sample(11.5f, 15.0f, 0.0f);
        sample(16.5f, 14.5f, .25f);  /* warp threshold */
    }
    VoxelRelief_Shutdown();
    puts("PASS: Sky Pillar summit actor heights and stair depth in both states");
    return 0;
}
