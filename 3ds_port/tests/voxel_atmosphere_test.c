#include <assert.h>
#include <math.h>
#include <stdio.h>
#include "voxel_atmosphere.h"

int main(void)
{
    assert(fabsf(VoxelAtmosphere_Grade(true, false, false, 0.0f) - 0.80f) < 0.0001f);
    assert(fabsf(VoxelAtmosphere_Grade(false, true, true, 0.0f) - 0.78f) < 0.0001f);
    assert(VoxelAtmosphere_Grade(false, true, false, 0.0f) == 1.0f);
    assert(VoxelAtmosphere_Grade(false, false, true, 0.0f) == 1.0f);
    assert(VoxelAtmosphere_Grade(true, false, true, 1.0f) == 1.0f);
    assert(VoxelAtmosphere_Grade(true, false, true, 4.0f) == 1.0f);
    puts("PASS atmosphere: cave, forest, settings and transition");
    return 0;
}
