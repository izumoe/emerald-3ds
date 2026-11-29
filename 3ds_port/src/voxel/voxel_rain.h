/* Deterministic rain impacts shared by the renderer and host tests. */
#ifndef CTR_VOXEL_RAIN_H
#define CTR_VOXEL_RAIN_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <math.h>

typedef struct
{
    float x, z; /* offset inside the world tile */
    float phase; /* 0..0.22 falling; 0.22..0.70 splashing */
} VoxelRainImpact;

static inline uint32_t VoxelRain_Mix(uint32_t h)
{
    h ^= h >> 16;
    h *= 0x7feb352du;
    h ^= h >> 15;
    h *= 0x846ca68bu;
    h ^= h >> 16;
    return h;
}

/* One small, intermittent drop per selected tile. The hash is in persistent
 * world coordinates, so moving the camera does not make the impacts follow
 * the screen. Each new drop has a new position, selected while the previous
 * impact is already invisible. */
static inline bool VoxelRain_Impact(int worldX, int worldZ, double seconds, VoxelRainImpact *impact)
{
    uint32_t h = VoxelRain_Mix((uint32_t)worldX * 0x8da6b343u ^ (uint32_t)worldZ * 0xd8163841u);
    double t, whole;
    uint32_t drop;

    if ((h & 3u) != 0 || impact == NULL)
        return false;
    t = seconds + (double)((h >> 19) & 1023u) / 1024.0;
    whole = floor(t);
    t -= whole;
    if (t >= 0.70)
        return false;
    drop = VoxelRain_Mix(h ^ (uint32_t)(int64_t)whole * 0x9e3779b9u);
    /* The expanding ring remains inside this tile even at its widest. */
    impact->x = 0.26f + 0.48f * (float)(drop & 255u) / 255.0f;
    impact->z = 0.26f + 0.48f * (float)((drop >> 8) & 255u) / 255.0f;
    impact->phase = (float)t;
    return true;
}

/* The game's normal rain uses only 10 of its 24 sprites at full strength.
 * Keep that drizzle visible, but retain a continuous fade from zero. */
static inline float VoxelRain_Strength(float amount)
{
    float strength = amount * 2.0f;
    return strength < 0.0f ? 0.0f : strength > 1.0f ? 1.0f : strength;
}

#endif
