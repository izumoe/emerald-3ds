#ifndef VOXEL_ATMOSPHERE_H
#define VOXEL_ATMOSPHERE_H

#include <stdbool.h>

/* Neutral is the crossfade to the original 2D field. Caves stay dim even
 * when the optional authored shafts are disabled. */
static inline float VoxelAtmosphere_Grade(bool underground, bool forest, bool shafts, float neutral)
{
    float reduction = underground ? 0.20f : (forest && shafts ? 0.22f : 0.0f);
    if (neutral < 0.0f) neutral = 0.0f;
    if (neutral > 1.0f) neutral = 1.0f;
    return 1.0f - reduction * (1.0f - neutral);
}

#endif
