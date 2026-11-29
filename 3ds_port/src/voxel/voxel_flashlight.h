/* Soft cave light profiles and a shared, gently turning flashlight direction. */
#ifndef VOXEL_FLASHLIGHT_H
#define VOXEL_FLASHLIGHT_H

#include <stdbool.h>
#include <stdint.h>
#include <math.h>

/* Radii are relative to the game's Flash circle. The midpoint stays close to
 * that circle while the dark fades in over a much wider distance. */
#define VOXEL_FLASH_QUAD 2.0f
#define VOXEL_FLASH_INNER 0.04f
#define VOXEL_FLASH_OUTER 1.92f
#define VOXEL_FLASH_POOL 1.35f

static inline float VoxelFlash_Unit(float value)
{
    return value < 0.0f ? 0.0f : value > 1.0f ? 1.0f : value;
}

static inline float VoxelFlash_Smooth(float t)
{
    t = VoxelFlash_Unit(t);
    return t * t * (3.0f - 2.0f * t);
}

typedef struct { float dark, amber, pool; } VoxelFlashSample;

static inline VoxelFlashSample VoxelFlash_Sample(float distance)
{
    float edge = VoxelFlash_Smooth((distance - VOXEL_FLASH_INNER)
                                 / (VOXEL_FLASH_OUTER - VOXEL_FLASH_INNER));
    float pool = VoxelFlash_Smooth(1.0f - distance / VOXEL_FLASH_POOL);
    VoxelFlashSample sample = {edge, 0.20f * (1.0f - edge), pool};
    return sample;
}

/* The unlit cave uses a narrow flashlight ahead of the player. Its soft
 * sides and rounded far end fade together, instead of ending in a flat
 * bright wedge. A little light around the player keeps them readable.
 * Coordinates are in Flash radii. */
static inline VoxelFlashSample VoxelFlash_Beam(float along, float across)
{
    float side = fabsf(across), light = 0.0f;
    if (along > -0.65f && along < 1.90f && side < 1.05f)
    {
        float width = 0.14f + 0.42f * (along > 0.0f ? along : 0.0f);
        float start = VoxelFlash_Smooth((along + 0.35f) / 0.60f);
        /* Off-axis light falls away sooner, giving the beam a rounded end. */
        float reach = 1.0f - VoxelFlash_Smooth((along + 0.40f * side - 0.65f) / 1.25f);
        float feather = 1.0f - VoxelFlash_Smooth(side / (width * 1.55f + 0.10f));
        float heel = 0.86f * (1.0f - VoxelFlash_Smooth((along * along + side * side - 0.156f * 0.156f)
                                                      / (0.65f * 0.65f - 0.156f * 0.156f)));
        float beam = start * reach * feather;
        light = beam + heel * (1.0f - beam);
        /* No light can reach the square texture's edges, even when rotated. */
        light *= 1.0f - VoxelFlash_Smooth((along * along + side * side - 1.70f * 1.70f)
                                          / (1.90f * 1.90f - 1.70f * 1.70f));
    }
    VoxelFlashSample sample = {1.0f - light, 0.10f * light, 0.75f * light};
    return sample;
}

/* The original cave starts at radius 24; using Flash opens it to 72. Follow
 * the displayed radius so the flashlight becomes a lantern during the game's
 * own animation rather than snapping on the frame its flag is set. */
static inline float VoxelFlash_LanternMix(float radius)
{
    return VoxelFlash_Smooth((radius - 24.0f) / 48.0f);
}

/* Enlarge the entire flashlight mask to 1.5 times its former size without
 * enlarging the lantern. Fade the extra radius as the original Flash circle
 * opens: unlike multiplying by an interpolated scale, this never expands
 * past the lantern and then contracts. A closed circle remains closed. */
static inline float VoxelFlash_VisualRadius(float radius)
{
    if (radius <= 0.0f) return 0.0f;
    if (radius <= 24.0f) return radius * 2.25f;
    return radius + 30.0f * (1.0f - VoxelFlash_LanternMix(radius));
}

typedef struct
{
    bool ready;
    uint32_t frame;
    float angle, x, z;
} VoxelFlashFacing;

/* Directions are the game's S, N, W, E values (1..4). Update only once per
 * game frame, not once per eye, and snap on return from an unrelated scene. */
static inline void VoxelFlash_StepFacing(VoxelFlashFacing *state, unsigned direction, uint32_t frame)
{
    const float pi = 3.14159265359f, tau = 6.28318530718f;
    float target;
    switch (direction)
    {
    case 1: target = 0.0f; break;
    case 2: target = pi; break;
    case 3: target = -0.5f * pi; break;
    case 4: target = 0.5f * pi; break;
    default: return;
    }
    if (state->ready && frame == state->frame)
        return;
    if (!state->ready || frame - state->frame > 2u)
    {
        state->angle = target;
        state->ready = true;
    }
    else if (frame != state->frame)
    {
        float delta = target - state->angle;
        while (delta > pi) delta -= tau;
        while (delta <= -pi) delta += tau;
        state->angle += delta * 0.18f;
        if (fabsf(delta) < 0.001f) state->angle = target;
    }
    state->frame = frame;
    state->x = sinf(state->angle);
    state->z = cosf(state->angle);
}

#endif
