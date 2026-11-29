/* Sunlit patches. Patterns are baked once; the breeze is shared by both eyes. */
#ifndef VOXEL_DAPPLE_H
#define VOXEL_DAPPLE_H

#include <stdbool.h>
#include <stdint.h>
#include <math.h>

static inline float VoxelDapple_Lattice(int x, int y, int period, uint32_t seed)
{
    uint32_t h = (uint32_t)(x % period) * 374761393u + (uint32_t)(y % period) * 668265263u
               + seed * 2246822519u;
    h = (h ^ (h >> 13)) * 1274126177u;
    h ^= h >> 16;
    return (float)(h & 0xFFFFu) / 65535.0f;
}

static inline float VoxelDapple_Quintic(float t)
{
    return t * t * t * (t * (t * 6.0f - 15.0f) + 10.0f);
}

/* Positive, tileable value noise. Fog uses this same original lattice too. */
static inline float VoxelDapple_Noise(float u, float v, int period, uint32_t seed)
{
    int x = (int)u, y = (int)v;
    float fx = VoxelDapple_Quintic(u - (float)x), fy = VoxelDapple_Quintic(v - (float)y);
    float a = VoxelDapple_Lattice(x, y, period, seed), b = VoxelDapple_Lattice(x + 1, y, period, seed);
    float c = VoxelDapple_Lattice(x, y + 1, period, seed), d = VoxelDapple_Lattice(x + 1, y + 1, period, seed);
    float top = a + (b - a) * fx, bottom = c + (d - c) * fx;
    return top + (bottom - top) * fy;
}

/* The route pattern favours broad, soft cloud shadows. The optional woods
 * pattern has smaller broken openings. Both tile cleanly and use the same
 * single texture read as the previous sunlight. */
static inline uint8_t VoxelDapple_Texel(unsigned x, unsigned y, unsigned dim, bool forest)
{
    static const unsigned periods[2][3] = {{3, 6, 12}, {3, 7, 14}};
    static const float weights[2][3] = {{1.0f, 0.40f, 0.15f}, {1.0f, 0.65f, 0.32f}};
    unsigned profile = forest ? 1u : 0u;
    float n = 0.0f, total = 0.0f;
    if (!dim)
        return 0;
    for (unsigned i = 0; i < 3; ++i)
    {
        float scale = (float)periods[profile][i] / dim;
        n += weights[profile][i] * VoxelDapple_Noise((float)x * scale, (float)y * scale,
                                                     (int)periods[profile][i], i + 1);
        total += weights[profile][i];
    }
    float t = (n / total - (forest ? 0.39f : 0.43f)) / (forest ? 0.25f : 0.21f);
    t = t < 0.0f ? 0.0f : t > 1.0f ? 1.0f : t;
    return (uint8_t)(t * t * (3.0f - 2.0f * t) * 255.0f + 0.5f);
}

typedef struct { float along, across; } VoxelDappleBreeze;

/* Sum periodic displacements, not a varying velocity times absolute time:
 * that keeps the breeze continuous, including at the 24-hour time wrap. */
static inline VoxelDappleBreeze VoxelDapple_Breeze(double seconds)
{
    const float tau = 6.28318530718f;
    /* 240 seconds divides the 24-hour clock wrap; deriving all three
     * harmonics from it avoids multiple double-precision remainders. */
    float phase = tau * (float)fmod(seconds, 240.0) / 240.0f;
    VoxelDappleBreeze breeze = {
        0.40f * sinf(phase * 5.0f) + 0.12f * sinf(phase * 2.0f),
        0.22f * sinf(phase * 3.0f),
    };
    return breeze;
}

/* The geometry's sun changes in 15-minute steps to bound mesh rebuilds. Ease
 * only the projected sunlight between those steps, preserving a fixed world
 * point during each transition instead of rotating around the player. */
typedef struct
{
    bool active;
    float dx, dz, targetDx, targetDz;
    float anchorX, anchorY, anchorZ;
    float offsetU, offsetV;
    double seconds;
} VoxelDappleSun;

static inline void VoxelDapple_SunStep(VoxelDappleSun *sun, float targetDx, float targetDz,
                                       float worldX, float worldY, float worldZ,
                                       double seconds, bool reset)
{
    if (!sun->active || reset || seconds < sun->seconds)
    {
        *sun = (VoxelDappleSun){true, targetDx, targetDz, targetDx, targetDz,
                               worldX, worldY, worldZ, 0.0f, 0.0f, seconds};
        return;
    }
    if (sun->targetDx != targetDx || sun->targetDz != targetDz)
    {
        sun->targetDx = targetDx;
        sun->targetDz = targetDz;
        sun->anchorX = worldX;
        sun->anchorY = worldY;
        sun->anchorZ = worldZ;
    }
    float dt = (float)(seconds - sun->seconds);
    if (dt > 0.25f) dt = 0.25f;
    sun->seconds = seconds;
    if (dt <= 0.0f || (sun->dx == targetDx && sun->dz == targetDz))
        return;

    float oldDx = sun->dx, oldDz = sun->dz;
    float amount = dt / (1.5f + dt);
    sun->dx += (targetDx - oldDx) * amount;
    sun->dz += (targetDz - oldDz) * amount;
    if (fabsf(targetDx - sun->dx) < 0.00002f && fabsf(targetDz - sun->dz) < 0.00002f)
    {
        sun->dx = targetDx;
        sun->dz = targetDz;
    }
    float oldLen = sqrtf(oldDx * oldDx + oldDz * oldDz);
    float newLen = sqrtf(sun->dx * sun->dx + sun->dz * sun->dz);
    if (oldLen < 0.0001f || newLen < 0.0001f)
        return;
    float oldC = oldDx / oldLen, oldS = oldDz / oldLen;
    float newC = sun->dx / newLen, newS = sun->dz / newLen;
    float oldX = sun->anchorX + oldDx * sun->anchorY;
    float oldZ = sun->anchorZ + oldDz * sun->anchorY;
    float newX = sun->anchorX + sun->dx * sun->anchorY;
    float newZ = sun->anchorZ + sun->dz * sun->anchorY;
    sun->offsetU += (newC * newX + newS * newZ) - (oldC * oldX + oldS * oldZ);
    sun->offsetV += (newC * newZ - newS * newX) - (oldC * oldZ - oldS * oldX);
    /* Common repeat lengths for the open and forest textures keep offsets
     * bounded without changing their appearance across connected maps. */
    if (fabsf(sun->offsetU) > 1024.0f) sun->offsetU = fmodf(sun->offsetU, 288.0f);
    if (fabsf(sun->offsetV) > 1024.0f) sun->offsetV = fmodf(sun->offsetV, 201.6f);
}

#endif
