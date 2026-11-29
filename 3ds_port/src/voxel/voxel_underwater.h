/* Small, renderer-independent helpers for open-water light. */
#ifndef CTR_VOXEL_UNDERWATER_H
#define CTR_VOXEL_UNDERWATER_H

#include <stdbool.h>
#include <stdint.h>
#include <math.h>

/* Emerald's connected dive routes are group 0, maps 50..56; Route 134's
 * separate dive map is group 24, map 69. Enclosed submerged rooms and caves
 * keep the general underwater grade without invented openings to the sky. */
static inline bool VoxelUnderwater_OpenSea(int group, int map)
{
    return (group == 0 && map >= 50 && map <= 56) || (group == 24 && map == 69);
}

/* A seamless L8 pattern of bent, intersecting bands. It is generated once;
 * the renderer scrolls it over the geometry to suggest refracted sunlight. */
static inline uint8_t VoxelUnderwater_Caustic(unsigned x, unsigned y, unsigned dim)
{
    if (!dim)
        return 0;
    float u = 6.28318530718f * ((float)(x % dim) + 0.5f) / (float)dim;
    float v = 6.28318530718f * ((float)(y % dim) + 0.5f) / (float)dim;
    float a = fabsf(sinf(3.0f * u + 1.20f * sinf(2.0f * v)));
    float b = fabsf(sinf(3.0f * v + 1.10f * sinf(2.0f * u + 0.8f)));
    float lines = fmaxf(0.0f, 1.0f - a / 0.30f) + fmaxf(0.0f, 1.0f - b / 0.30f);
    float value = 0.14f + 0.64f * lines;
    return (uint8_t)(fminf(value, 1.0f) * 255.0f + 0.5f);
}

/* Two wrapped box blurs approximate a broad Gaussian, with no per-frame GPU
 * cost. Both arrays are dim*dim row-major bytes; the result is in pixels. */
static inline void VoxelUnderwater_Soften(uint8_t *pixels, uint8_t *scratch, unsigned dim)
{
    const unsigned radius = 5, width = 2 * radius + 1;
    if (!pixels || !scratch || !dim)
        return;
    for (unsigned pass = 0; pass < 2; ++pass)
    {
        for (unsigned y = 0; y < dim; ++y)
        {
            unsigned sum = 0;
            for (int k = -(int)radius; k <= (int)radius; ++k)
                sum += pixels[y * dim + (unsigned)(((int)dim + k % (int)dim) % (int)dim)];
            for (unsigned x = 0; x < dim; ++x)
            {
                scratch[y * dim + x] = (uint8_t)((sum + width / 2) / width);
                sum -= pixels[y * dim + (x + dim - radius % dim) % dim];
                sum += pixels[y * dim + (x + radius + 1) % dim];
            }
        }
        for (unsigned x = 0; x < dim; ++x)
        {
            unsigned sum = 0;
            for (int k = -(int)radius; k <= (int)radius; ++k)
                sum += scratch[(unsigned)(((int)dim + k % (int)dim) % (int)dim) * dim + x];
            for (unsigned y = 0; y < dim; ++y)
            {
                pixels[y * dim + x] = (uint8_t)((sum + width / 2) / width);
                sum -= scratch[((y + dim - radius % dim) % dim) * dim + x];
                sum += scratch[((y + radius + 1) % dim) * dim + x];
            }
        }
    }
}

/* Blurring the narrow lines leaves a very small range. Restore some contrast
 * around the blurred image's own mean, without bringing sharp edges back. */
static inline void VoxelUnderwater_RestoreContrast(uint8_t *pixels, unsigned dim)
{
    if (!pixels || !dim)
        return;
    unsigned count = dim * dim;
    uint64_t sum = 0;
    for (unsigned i = 0; i < count; ++i)
        sum += pixels[i];
    int mean = (int)((sum + count / 2) / count);
    for (unsigned i = 0; i < count; ++i)
    {
        int value = mean + ((int)pixels[i] - mean) * 5 / 2;
        pixels[i] = (uint8_t)(value < 0 ? 0 : value > 255 ? 255 : value);
    }
}

/* A fixed, tileable fine grain, slowly scrolled at draw time. */
static inline uint8_t VoxelUnderwater_Noise(unsigned x, unsigned y, unsigned dim)
{
    if (!dim)
        return 0;
    uint32_t h = (x % dim) * 0x8da6b343u ^ (y % dim) * 0xd8163841u;
    h ^= h >> 16;
    h *= 0x7feb352du;
    h ^= h >> 15;
    h *= 0x846ca68bu;
    h ^= h >> 16;
    return (uint8_t)(32u + ((h >> 24) * 192u) / 255u);
}

static inline float VoxelUnderwater_NoiseStrength(float water, float fade, float neutral)
{
    water = water < 0.0f ? 0.0f : water > 1.0f ? 1.0f : water;
    fade = fade < 0.0f ? 0.0f : fade > 1.0f ? 1.0f : fade;
    neutral = neutral < 0.0f ? 0.0f : neutral > 1.0f ? 1.0f : neutral;
    return 0.10f * water * (1.0f - fade) * (1.0f - neutral);
}

#endif
