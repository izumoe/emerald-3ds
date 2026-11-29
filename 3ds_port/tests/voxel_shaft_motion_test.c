#include <assert.h>
#include <math.h>
#include <stdio.h>
#include "voxel_shaft_motion.h"

static bool Near(float a, float b) { return fabsf(a - b) < 0.0001f; }

int main(void)
{
    assert(Near(VoxelShaft_WeatherTarget(VOXEL_WEATHER_SUN, 0, 0, 0, false), 1));
    assert(Near(VoxelShaft_WeatherTarget(VOXEL_WEATHER_SHADE, 0, 0, 0, true), 1));
    assert(Near(VoxelShaft_WeatherTarget(VOXEL_WEATHER_SHADE, 0, 0, 0, false), 0.65f));
    assert(Near(VoxelShaft_WeatherTarget(VOXEL_WEATHER_RAIN, 0.20f, 0, 0, false), 0.6f));
    assert(Near(VoxelShaft_WeatherTarget(VOXEL_WEATHER_RAIN, 0.50f, 0, 0, false), 0));
    assert(Near(VoxelShaft_WeatherTarget(VOXEL_WEATHER_FOG, 0, 0.40f, 0, false), 0.6f));
    assert(Near(VoxelShaft_WeatherTarget(VOXEL_WEATHER_ASH, 0.75f, 0, 0, false), 0.25f));
    assert(Near(VoxelShaft_WeatherTarget(VOXEL_WEATHER_SUN, 0, 0, 1, false), 0));
    assert(Near(VoxelShaft_WeatherTarget(VOXEL_WEATHER_UNDERWATER, 0, 0, 0, false), 0));

    /* A sudden change in weather class should neither flash off nor jump
     * back on. It is updated once per frame, before either eye draws. */
    VoxelShaftWeather state = {0};
    VoxelShaft_StepWeather(&state, 1, 10.0, false);
    assert(state.ready && Near(state.visible, 1));
    VoxelShaft_StepWeather(&state, 0, 10.0 + 1.0 / 60.0, false);
    assert(state.visible > 0.98f && state.visible < 1);
    for (unsigned i = 2; i <= 240; ++i)
        VoxelShaft_StepWeather(&state, 0, 10.0 + i / 60.0, false);
    assert(state.visible > 0 && state.visible < 0.02f);
    float before = state.visible;
    VoxelShaft_StepWeather(&state, 1, 14.0 + 1.0 / 60.0, false);
    assert(state.visible > before && state.visible - before < 0.02f);
    VoxelShaftWeather otherEye = state;
    assert(Near(otherEye.visible, state.visible));
    VoxelShaft_StepWeather(&state, 0.65f, 1.0, false); /* clock reset */
    assert(Near(state.visible, 0.65f));

    const VoxelShaft *shaft = &VoxelShaft_Profile(24, 11)->shafts[0];
    VoxelShaftLean reference = VoxelShaft_Lean(shaft, true, true, 0.85f, 0.55f);
    VoxelShaftLean morning = VoxelShaft_Lean(shaft, true, true, -1.2f, 0.4f);
    VoxelShaftLean noon = VoxelShaft_Lean(shaft, true, true, 0, 0.55f);
    VoxelShaftLean evening = VoxelShaft_Lean(shaft, true, true, 1.2f, 0.4f);
    assert(Near(reference.x, shaft->leanX) && Near(reference.z, shaft->leanZ));
    assert(morning.x > noon.x && noon.x > evening.x);
    VoxelShaftLean cave = VoxelShaft_Lean(shaft, false, true, -1.2f, 0.4f);
    VoxelShaftLean unavailable = VoxelShaft_Lean(shaft, true, false, -1.2f, 0.4f);
    assert(Near(cave.x, shaft->leanX) && Near(cave.z, shaft->leanZ));
    assert(Near(unavailable.x, shaft->leanX) && Near(unavailable.z, shaft->leanZ));
    float end = VoxelShaft_Phase(3599.999f);
    assert(fabsf(sinf(end * 103.0f) - sinf(VoxelShaft_Phase(0) * 103.0f)) < 0.001f);
    assert(fabsf(sinf(end * 200.0f) - sinf(VoxelShaft_Phase(0) * 200.0f)) < 0.001f);
    for (unsigned i = 0; i <= 100; ++i)
    {
        float start = 0.31f + VoxelShaft_DustTravel(0, i / 100.0f);
        float finish = 0.31f + VoxelShaft_DustTravel(3599.999f, i / 100.0f);
        start -= floorf(start); finish -= floorf(finish);
        float d = fabsf(start - finish);
        assert(fminf(d, 1.0f - d) < 0.001f);
    }
    puts("PASS shafts: smooth weather fades and clock-driven outdoor lean");
    return 0;
}
