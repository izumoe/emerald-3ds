/* Small adjustments to the existing outdoor light and bloom, with no new pass. */
#ifndef VOXEL_SUNLIGHT_H
#define VOXEL_SUNLIGHT_H

static inline float VoxelSunlight_Unit(float value)
{
    return value < 0.0f ? 0.0f : value > 1.0f ? 1.0f : value;
}

/* The existing morning key is only mildly warm. Fade in this correction
 * once the much warmer late-day key takes over, with no hard color step. */
static inline float VoxelSunlight_EveningWeight(const float rgb[3])
{
    float warmth = VoxelSunlight_Unit((rgb[0] - rgb[2]) / 0.35f);
    float t = VoxelSunlight_Unit((warmth - 0.35f) / 0.65f);
    return t * t * (3.0f - 2.0f * t);
}

/* Pull the orange cast back gently toward neutral while retaining a warm
 * sunset. The game clock itself is unchanged; only clear outdoor voxel light
 * is adjusted, fading away with weather and as daylight reaches zero. */
static inline void VoxelSunlight_SoftenEvening(float rgb[3], float daylight, float visibility)
{
    float t = VoxelSunlight_EveningWeight(rgb) * VoxelSunlight_Unit(daylight * 4.0f)
            * VoxelSunlight_Unit(visibility);
    rgb[1] += (rgb[0] - rgb[1]) * 0.20f * t;
    rgb[2] += (rgb[0] - rgb[2]) * 0.30f * t;
}

/* The clock already grades the whole scene. Warm its lit surfaces a little
 * more than its shadows at golden hour, and let the existing bright-pass glow
 * in proportion to visible daylight. Visibility fades out under weather and
 * the weather-crisis drought; zero daylight leaves night untouched. */
static inline void VoxelSunlight_Accent(float sun[3], float shade[3],
                                        float *dappleLow, float *dappleHigh, float *bloom,
                                        const float clockRgb[3], float daylight, float visibility)
{
    daylight = VoxelSunlight_Unit(daylight);
    visibility = VoxelSunlight_Unit(visibility);
    float warmth = VoxelSunlight_Unit((clockRgb[0] - clockRgb[2]) / 0.35f);
    float golden = warmth * daylight * (2.0f - daylight) * visibility;
    float litWarmth = golden * (1.0f - 0.50f * VoxelSunlight_EveningWeight(clockRgb));
    sun[0] *= 1.0f + 0.16f * litWarmth;
    sun[1] *= 1.0f + 0.045f * litWarmth;
    sun[2] *= 1.0f - 0.12f * litWarmth;
    shade[0] *= 1.0f - 0.03f * golden;
    shade[2] *= 1.0f + 0.06f * golden;
    *dappleLow = 1.0f + (*dappleLow - 1.0f) * (1.0f + 0.25f * golden);
    *dappleHigh = 1.0f + (*dappleHigh - 1.0f) * (1.0f + 0.25f * golden);
    /* Do not start a bloom pass where the base profile disabled one. */
    if (*bloom > 0.005f)
        *bloom += 0.075f * daylight * visibility * (1.0f + 0.20f * warmth);
}

#endif
