/* Sample both summit variants with the terrain loader used in-game.
 * (The closed summit's layout has no relief in the upstream terraces; only
 * the open one is sampled.) */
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
    /* the summit carries no depth records: the loader reads its heights as
     * its depth, so the drawn shift stays a quarter of the lift */
    assert(fabsf(VoxelRelief_ShiftAt(x + sMap.originX, y + sMap.originY) - height * .25f) < .01f);
}

int main(int argc, char **argv)
{
    assert(argc == 2);
    memset(&sMap, 0, sizeof(sMap));
    sMap.originX = 10; sMap.originY = 20;
    sMap.width = 27; sMap.height = 24;
    assert(VoxelRelief_Init());
    sMap.layoutId = (unsigned short)atoi(argv[1]);
    sample(14.5f, 7.5f, 8.0f);   /* Rayquaza */
    sample(14.5f, 9.5f, 8.0f);   /* trigger and player */
    sample(11.5f, 13.0f, 8.0f);
    sample(11.5f, 13.5f, 7.5f);
    sample(11.5f, 14.0f, 7.0f);
    sample(11.5f, 14.5f, 6.5f);
    sample(11.5f, 15.0f, 6.0f);
    sample(16.5f, 14.5f, 6.5f);  /* warp threshold */
    VoxelRelief_Shutdown();
    puts("PASS: Sky Pillar summit actor heights and stair depth");
    return 0;
}
