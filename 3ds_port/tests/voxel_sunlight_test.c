#include <assert.h>
#include <math.h>
#include <stdio.h>
#include "voxel_sunlight.h"

static void apply(float daylight, float visibility, const float rgb[3],
                  float sun[3], float shade[3], float *low, float *high, float *bloom)
{
    for (unsigned i = 0; i < 3; ++i) sun[i] = shade[i] = 1.0f;
    *low = 0.9f; *high = 1.1f; *bloom = 0.1f;
    VoxelSunlight_Accent(sun, shade, low, high, bloom, rgb, daylight, visibility);
}

int main(void)
{
    const float noon[3] = {1, 1, 1}, morning[3] = {0.96f, 0.94f, 0.88f};
    const float sunset[3] = {1, 0.8f, 0.65f};
    float sun[3], shade[3], low, high, bloom;
    apply(1, 1, noon, sun, shade, &low, &high, &bloom);
    assert(sun[0] == 1 && shade[2] == 1 && fabsf(bloom - 0.175f) < 0.00001f);
    apply(0.35f, 1, sunset, sun, shade, &low, &high, &bloom);
    assert(sun[0] > 1.04f && sun[0] < 1.05f && sun[2] > 0.96f
           && sun[2] < 0.98f && shade[2] > 1.02f);
    assert(low < 0.9f && high > 1.1f && bloom > 0.1f && bloom < 0.15f);
    apply(0.35f, 0, sunset, sun, shade, &low, &high, &bloom);
    assert(sun[0] == 1 && shade[2] == 1 && fabsf(bloom - 0.1f) < 0.00001f);
    apply(0, 1, sunset, sun, shade, &low, &high, &bloom);
    assert(sun[0] == 1 && shade[2] == 1 && fabsf(bloom - 0.1f) < 0.00001f);
    bloom = 0;
    VoxelSunlight_Accent(sun, shade, &low, &high, &bloom, sunset, 1, 1);
    assert(bloom == 0); /* no new bloom pass where absent */

    float toned[3] = {sunset[0], sunset[1], sunset[2]};
    VoxelSunlight_SoftenEvening(toned, 0.35f, 1);
    assert(toned[0] == 1 && fabsf(toned[1] - 0.84f) < 0.00001f
           && fabsf(toned[2] - 0.755f) < 0.00001f);
    for (unsigned i = 0; i < 3; ++i) toned[i] = morning[i];
    VoxelSunlight_SoftenEvening(toned, 0.75f, 1);
    for (unsigned i = 0; i < 3; ++i) assert(toned[i] == morning[i]);
    for (unsigned i = 0; i < 3; ++i) toned[i] = sunset[i];
    VoxelSunlight_SoftenEvening(toned, 0.35f, 0);
    for (unsigned i = 0; i < 3; ++i) assert(toned[i] == sunset[i]);
    VoxelSunlight_SoftenEvening(toned, 0, 1);
    for (unsigned i = 0; i < 3; ++i) assert(toned[i] == sunset[i]);
    float previous = 0;
    for (unsigned i = 0; i <= 1000; ++i)
    {
        float rgb[3] = {1, 1, 1.0f - 0.35f * i / 1000.0f};
        float amount = VoxelSunlight_EveningWeight(rgb);
        assert(amount >= previous && amount - previous < 0.005f);
        previous = amount;
    }
    puts("PASS sunlight color: softer sunset, morning, weather, night and bloom fallback");
    return 0;
}
