/* Art direction for 3D weather. The game still owns the weather state and its
 * fades; profiles only choose how a particular place draws that weather. */
#ifndef CTR_VOXEL_WEATHER_PROFILES_H
#define CTR_VOXEL_WEATHER_PROFILES_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <math.h>

#define VOXEL_FOG_BANKS_MAX 2
#define VOXEL_FOG_FLOOR_SLICE_GAP 0.22f

typedef struct
{
    float height;             /* tiles above the bank's ground anchor */
    float driftX, driftZ;     /* tiles per second */
    float strength;           /* maximum coverage at full weather */
} VoxelFogBank;

typedef struct
{
    int mapGroup, mapNum;
    float sun[3], shade[3];
    float hazeRgb[3], haze, hazeStart, hazeRamp;
    float gloom;              /* fraction of the usual screen vignette */
    uint32_t bankColour;      /* 0xAABBGGRR */
    unsigned bankCount;
    bool layeredFloor;        /* two separated slices in the low bank */
    VoxelFogBank banks[VOXEL_FOG_BANKS_MAX];
    float followSeconds[VOXEL_FOG_BANKS_MAX]; /* 0: follow ground immediately */
} VoxelFogProfile;

/* Rusturf's cave is dusty, with a little mist near the floor. Keep the
 * distance gentle enough that its shafts and the characters read clearly. */
static const VoxelFogProfile kRusturfFog = {
    24, 4,
    {0.86f, 0.88f, 0.90f}, {0.68f, 0.73f, 0.78f},
    {0.22f, 0.26f, 0.29f}, 0.44f, 1.00f, 0.90f,
    0.30f, 0xFFB9B2A0u, 2, true,
    {{0.10f, -0.10f, 0.03f, 0.38f},
     {0.70f, -0.19f, -0.04f, 0.30f}},
    {0.0f, 0.0f},
};

/* Cool, wind-blown mist above Mt. Pyre. The exterior uses this only after
 * its own fog trigger; the lower clear-weather ascent stays unchanged. */
static const VoxelFogProfile kPyreFog = {
    24, 22,
    {0.84f, 0.87f, 0.94f}, {0.73f, 0.77f, 0.86f},
    {0.58f, 0.64f, 0.72f}, 0.76f, 0.72f, 0.86f,
    0.0f, 0xFFE9E1D9u, 2, true,
    {{0.15f, -0.27f, 0.06f, 0.43f},
     {1.75f, -0.38f, -0.08f, 0.24f}},
    {2.0f, 4.5f},
};

/* Low, cold mist in the actual Emerald Cave of Origin chamber. */
static const VoxelFogProfile kOriginFog = {
    24, 42,
    {0.80f, 0.85f, 0.92f}, {0.62f, 0.69f, 0.79f},
    {0.17f, 0.22f, 0.29f}, 0.66f, 0.92f, 0.72f,
    0.45f, 0xFFC6B8A8u, 2, true,
    {{0.12f, -0.09f, 0.02f, 0.34f},
     {0.82f, 0.06f, -0.03f, 0.18f}},
    {0.0f, 0.0f},
};

/* Profiles only apply while the game's fog is active, with the expected map
 * type; other weather, rooms and caves retain their normal rendering. */
static inline const VoxelFogProfile *VoxelWeather_FogProfile(int group, int map, bool underground, bool fog)
{
    if (!fog)
        return NULL;
    if (underground && group == kRusturfFog.mapGroup && map == kRusturfFog.mapNum)
        return &kRusturfFog;
    if (!underground && group == kPyreFog.mapGroup && (map == 21 || map == kPyreFog.mapNum))
        return &kPyreFog;
    if (underground && group == kOriginFog.mapGroup && map == kOriginFog.mapNum)
        return &kOriginFog;
    return NULL;
}

/* Heights are updated once before either eye is drawn. On Mt. Pyre the
 * banks follow different, slow paths up the mountain instead of lifting
 * together with every step. Other profiles keep their original behaviour. */
typedef struct
{
    const VoxelFogProfile *profile;
    int mapGroup, mapNum;
    float ground[VOXEL_FOG_BANKS_MAX];
    double seconds;
} VoxelFogHeightState;

static inline void VoxelWeather_UpdateFogHeight(VoxelFogHeightState *state,
                                                const VoxelFogProfile *profile,
                                                int group, int map, float ground, double seconds)
{
    if (!profile || (profile->followSeconds[0] <= 0.0f && profile->followSeconds[1] <= 0.0f))
    {
        state->profile = NULL;
        return;
    }
    double elapsed = seconds - state->seconds;
    if (state->profile != profile || state->mapGroup != group || state->mapNum != map
        || elapsed < 0.0 || elapsed > 1.0)
    {
        for (unsigned i = 0; i < VOXEL_FOG_BANKS_MAX; ++i)
            state->ground[i] = ground;
    }
    else
    {
        for (unsigned i = 0; i < VOXEL_FOG_BANKS_MAX; ++i)
        {
            float tau = profile->followSeconds[i];
            float dt = (float)elapsed;
            float amount = tau > 0.0f ? dt / (tau + dt) : 1.0f;
            state->ground[i] += (ground - state->ground[i]) * amount;
        }
        /* On a sustained steep climb, don't let the slower upper bank sink
         * into the lower pair; the constraint moves continuously with them. */
        if (profile->bankCount > 1)
        {
            float floorTop = state->ground[0] + profile->banks[0].height
                           + (profile->layeredFloor ? VOXEL_FOG_FLOOR_SLICE_GAP : 0.0f);
            float minimumUpper = floorTop + 0.5f - profile->banks[1].height;
            if (state->ground[1] < minimumUpper)
                state->ground[1] = minimumUpper;
        }
    }
    state->profile = profile;
    state->mapGroup = group;
    state->mapNum = map;
    state->seconds = seconds;
}

/* Reproducible gentle side-to-side drift for particles in the world, in
 * tiles. Position is a continuous function of time rather than a changing
 * velocity multiplied by absolute time, so changing gusts cannot jump. */
typedef enum
{
    VOXEL_PARTICLE_RAIN,
    VOXEL_PARTICLE_SAND,
    VOXEL_PARTICLE_ASH,
    VOXEL_PARTICLE_UNDERWATER,
} VoxelParticleStyle;

typedef struct
{
    float x, z, frequency, phaseStep;
} VoxelWeatherMotion;

static inline VoxelWeatherMotion VoxelWeather_Motion(VoxelParticleStyle style)
{
    switch (style)
    {
    case VOXEL_PARTICLE_RAIN: return (VoxelWeatherMotion){0.08f, 0.03f, 0.28f, 0.7f};
    case VOXEL_PARTICLE_SAND: return (VoxelWeatherMotion){0.75f, 0.28f, 0.48f, 0.8f};
    case VOXEL_PARTICLE_ASH:  return (VoxelWeatherMotion){0.85f, 0.42f, 0.30f, 1.1f};
    case VOXEL_PARTICLE_UNDERWATER: return (VoxelWeatherMotion){0.22f, 0.12f, 0.55f, 1.1f};
    }
    return (VoxelWeatherMotion){0};
}

static inline float VoxelWeather_Gust(float phase, float amplitude)
{
    return sinf(phase) * amplitude;
}

/* Normal rain peaks at 10/24 drops and thunderstorms at 16/24; reserve the
 * stronger look for the final third as a real downpour builds. */
static inline float VoxelWeather_DownpourStrength(float amount)
{
    float strength = (amount - 2.0f / 3.0f) * 3.0f;
    return strength < 0.0f ? 0.0f : strength > 1.0f ? 1.0f : strength;
}

/* Groups have a larger optional buffer for downpour, while ordinary rain and
 * sand use their previous count. The fallback buffer is also bounded here. */
static inline unsigned VoxelWeather_StreaksShown(unsigned capacity, unsigned base, float amount, bool rain)
{
    float intensity = amount < 0.0f ? 0.0f : amount > 1.0f ? 1.0f : amount;
    if (base > capacity)
        base = capacity;
    float extra = rain ? VoxelWeather_DownpourStrength(intensity) * (float)(capacity - base) : 0.0f;
    return (unsigned)(((float)base + extra) * intensity + 0.5f);
}

/* The desert has 50% more windblown grains if the expanded weather buffer
 * fits. On low memory the previous sand density remains available. */
static inline unsigned VoxelWeather_SandStreaksShown(unsigned capacity, unsigned base, float amount)
{
    float intensity = amount < 0.0f ? 0.0f : amount > 1.0f ? 1.0f : amount;
    unsigned target = base + base / 2;
    if (target > capacity)
        target = capacity;
    return (unsigned)(target * intensity + 0.5f);
}

/* The leak is an edge effect, never brighter during a game fade or a camera
 * transition that is neutralising the world's other effects. */
static inline float VoxelWeather_FilmBurnStrength(float drought, float fade, float neutral)
{
    drought = drought < 0.0f ? 0.0f : drought > 1.0f ? 1.0f : drought;
    fade = fade < 0.0f ? 0.0f : fade > 1.0f ? 1.0f : fade;
    neutral = neutral < 0.0f ? 0.0f : neutral > 1.0f ? 1.0f : neutral;
    return 0.38f * drought * (1.0f - fade) * (1.0f - neutral);
}

/* A bounded, monotonic transition used once per frame rather than once per
 * eye. It also lets the previous drought tint leave as a downpour comes in. */
static inline float VoxelWeather_Approach(float current, float target, float step)
{
    if (target > current)
        return current + step < target ? current + step : target;
    return current - step > target ? current - step : target;
}

#endif
