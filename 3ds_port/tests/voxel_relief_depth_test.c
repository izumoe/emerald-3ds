/* Exercise independent terrain depth through the actual runtime loader. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "voxel_relief.h"

static VoxelMapInstance sMap;
const VoxelMapInstance *VoxelWorld_GetInstanceAt(int x, int y)
{
    (void)x; (void)y;
    return &sMap;
}

int main(int argc, char **argv)
{
    const int16_t *height, *depth;
    assert(argc == 2);
    memset(&sMap, 0, sizeof(sMap));
    sMap.layoutId = 1;
    sMap.originX = 10; sMap.originY = 20;
    sMap.width = 4; sMap.height = 4;
    if (!strcmp(argv[1], "invalid"))
    {
        assert(!VoxelRelief_Init());
        puts("PASS: malformed depth table rejected");
        return 0;
    }
    assert(VoxelRelief_Init());
    height = VoxelRelief_Cell(&sMap, 11, 21);
    depth = VoxelRelief_Depth(&sMap, 11, 21);
    assert(height && depth && height[12] == 32);
    if (!strcmp(argv[1], "physical"))
    {
        assert(depth[12] == 0);
        assert(fabsf(VoxelRelief_LiftAt(11.5f, 21.5f) - 2.0f) < .001f);
        assert(fabsf(VoxelRelief_ShiftAt(11.5f, 21.5f)) < .001f);
    }
    else
    {
        assert(depth[12] == 32);
        assert(fabsf(VoxelRelief_ShiftAt(11.5f, 21.5f) - 2.0f) < .001f);
    }
    /* An unrelated cell keeps the old height-as-depth behavior. */
    height = VoxelRelief_Cell(&sMap, 12, 21);
    depth = VoxelRelief_Depth(&sMap, 12, 21);
    assert(height && depth && height[12] == 16 && depth[12] == 16);
    VoxelRelief_Shutdown();
    puts("PASS: terrain height and depth, map origin, and legacy fallback");
    return 0;
}
