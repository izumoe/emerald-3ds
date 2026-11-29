/* Geometry and GBA blend weights for a field orb flash over the voxel view. */
#ifndef VOXEL_ORB_H
#define VOXEL_ORB_H
#include <stdbool.h>

typedef struct { float x, y, width, height; } VoxelOrbBand;

static inline unsigned VoxelOrbWeight(unsigned value)
{
    return (value < 16 ? value : 16) * 255 / 16;
}

/* WIN0H is left in the high byte, right in the low byte, in GBA pixels. */
static inline bool VoxelOrbWindowBand(unsigned across, unsigned first, unsigned last,
                                      unsigned width, unsigned height, VoxelOrbBand *band)
{
    unsigned left = (across >> 8) & 255, right = across & 255;
    if (right > 240) right = 240;
    if (left >= right || first >= last || first >= 160) return false;
    if (last > 160) last = 160;
    band->x = left * (width / 240.0f);
    band->y = first * (height / 160.0f);
    band->width = (right - left) * (width / 240.0f);
    band->height = (last - first) * (height / 160.0f);
    return true;
}
#endif
