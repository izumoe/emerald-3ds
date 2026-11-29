#include "voxel_orb.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>
static void near(float a, float b) { assert(fabsf(a - b) < 0.001f); }
int main(void)
{
    VoxelOrbBand b;
    /* The original 12/7 mix must let the underlying world remain visible. */
    assert(VoxelOrbWeight(12) == 191 && VoxelOrbWeight(7) == 111);
    assert(VoxelOrbWeight(0) == 0 && VoxelOrbWeight(16) == 255 && VoxelOrbWeight(31) == 255);
    /* A growing window reveals only its interior, then spans the entire view. */
    assert(!VoxelOrbWindowBand(0, 0, 1, 400, 240, &b));
    assert(VoxelOrbWindowBand((94u << 8) | 114u, 70, 90, 400, 240, &b));
    near(b.x, 156.66667f); near(b.y, 105); near(b.width, 33.33333f); near(b.height, 30);
    assert(VoxelOrbWindowBand(240, 0, 160, 400, 240, &b));
    near(b.x, 0); near(b.y, 0); near(b.width, 400); near(b.height, 240);
    assert(!VoxelOrbWindowBand((250u << 8) | 255u, 0, 1, 400, 240, &b));
    puts("PASS orb blending and expanding viewport coverage");
}
