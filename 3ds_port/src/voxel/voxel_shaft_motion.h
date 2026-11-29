/* Shared, bounded motion and weather fades for outdoor light shafts. */
#ifndef VOXEL_SHAFT_MOTION_H
#define VOXEL_SHAFT_MOTION_H

#include <stdbool.h>
#include "voxel_rain.h"
#include "voxel_shaft_profiles.h"
#include "voxel_world.h"

static inline float VoxelShaft_Unit(float value)
{
    return value < 0.0f ? 0.0f : value > 1.0f ? 1.0f : value;
}

/* Normal woods shade is their own canopy, not storm cloud: preserve it.
 * Rain and fog follow the game's existing fade, and sun/cloud class changes
 * are eased by VoxelShaft_StepWeather before either eye draws. */
static inline float VoxelShaft_WeatherTarget(VoxelWeatherClass weather, float amount,
                                              float fog, float drought, bool forest)
{
    float visible = 1.0f;
    switch (weather)
    {
    case VOXEL_WEATHER_RAIN: visible = 1.0f - VoxelRain_Strength(amount); break;
    case VOXEL_WEATHER_FOG: visible = 1.0f - VoxelShaft_Unit(fog); break;
    case VOXEL_WEATHER_SAND:
    case VOXEL_WEATHER_ASH: visible = 1.0f - VoxelShaft_Unit(amount); break;
    case VOXEL_WEATHER_SHADE: visible = forest ? 1.0f : 0.65f; break;
    case VOXEL_WEATHER_PARTICLES:
    case VOXEL_WEATHER_UNDERWATER: visible = 0.0f; break;
    default: break;
    }
    return visible * (1.0f - VoxelShaft_Unit(drought));
}

typedef struct { bool ready; float visible; double seconds; } VoxelShaftWeather;

static inline void VoxelShaft_StepWeather(VoxelShaftWeather *state, float target,
                                          double seconds, bool reset)
{
    target = VoxelShaft_Unit(target);
    if (!state->ready || reset || seconds < state->seconds)
    {
        *state = (VoxelShaftWeather){true, target, seconds};
        return;
    }
    float dt = (float)(seconds - state->seconds);
    state->seconds = seconds;
    if (dt > 0.25f) dt = 0.25f;
    if (dt > 0.0f)
        state->visible += (target - state->visible) * dt / (0.9f + dt);
}

typedef struct { float x, z; } VoxelShaftLean;

/* All oscillations and drifting glints repeat at the existing one-hour
 * clock wrap. Their rates remain close to the original hand-tuned motion. */
static inline float VoxelShaft_Phase(float seconds)
{
    return seconds * (6.28318530718f / 3600.0f);
}

static inline float VoxelShaft_DustTravel(float seconds, float speedSeed)
{
    unsigned cycles = 90u + (unsigned)(72.0f * VoxelShaft_Unit(speedSeed));
    return seconds * ((float)cycles / 3600.0f);
}

/* Move the upper end around the fixed ground end. The authored slope is
 * preserved at the legacy sun position and indoors; the eased outdoor sun
 * shares the dapple direction, without rebuilding the surrounding geometry. */
static inline VoxelShaftLean VoxelShaft_Lean(const VoxelShaft *shaft, bool outdoor,
                                             bool sunReady, float sunDx, float sunDz)
{
    VoxelShaftLean lean = {shaft->leanX, shaft->leanZ};
    if (outdoor && sunReady)
    {
        lean.x -= 0.20f * shaft->height * (sunDx - 0.85f);
        lean.z -= 0.20f * shaft->height * (sunDz - 0.55f);
    }
    return lean;
}

#endif
