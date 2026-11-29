#include <assert.h>
#include <math.h>
#include <stdio.h>
#include "voxel_weather_profiles.h"

static int near(float a, float b, float tolerance)
{
    return fabsf(a - b) < tolerance;
}

static VoxelFogHeightState climb_at_rate(unsigned fps)
{
    VoxelFogHeightState state = {0};
    const VoxelFogProfile *p = VoxelWeather_FogProfile(24, 22, false, true);
    VoxelWeather_UpdateFogHeight(&state, p, 24, 22, 0.0f, 10.0);
    for (unsigned frame = 1; frame <= fps; ++frame)
        VoxelWeather_UpdateFogHeight(&state, p, 24, 22, 1.0f, 10.0 + (double)frame / fps);
    return state;
}

int main(void)
{
    const VoxelFogProfile *pyre = VoxelWeather_FogProfile(24, 22, false, true);
    const VoxelFogProfile *cave = VoxelWeather_FogProfile(24, 4, true, true);
    VoxelFogHeightState state = {0};
    assert(pyre && cave);
    assert(pyre->banks[1].height - pyre->banks[0].height >= 1.5f);
    assert(pyre->followSeconds[1] > pyre->followSeconds[0]);

    VoxelWeather_UpdateFogHeight(&state, pyre, 24, 22, 3.0f, 1.0);
    assert(near(state.ground[0], 3.0f, 0.0001f));
    assert(near(state.ground[1], 3.0f, 0.0001f));
    VoxelFogHeightState fps30 = climb_at_rate(30), fps60 = climb_at_rate(60);
    assert(fps60.ground[0] > fps60.ground[1]);
    assert(fps60.ground[0] > 0.0f && fps60.ground[0] < 0.5f);
    assert(fps60.ground[1] > 0.0f && fps60.ground[1] < 0.25f);
    assert(near(fps30.ground[0], fps60.ground[0], 0.005f));
    assert(near(fps30.ground[1], fps60.ground[1], 0.005f));

    /* Even a long, fast ascent must leave room between the lower and upper
     * fog: the independent filters must never invert their order. */
    for (int frame = 1; frame <= 900; ++frame)
    {
        float before = state.ground[0];
        float target = 3.0f + frame / 60.0f;
        VoxelWeather_UpdateFogHeight(&state, pyre, 24, 22, target, 1.0 + frame / 60.0);
        assert(state.ground[0] >= before && state.ground[0] < target);
        float lowerTop = state.ground[0] + pyre->banks[0].height + VOXEL_FOG_FLOOR_SLICE_GAP;
        float upper = state.ground[1] + pyre->banks[1].height;
        assert(upper - lowerTop >= 0.4999f);
    }
    float before = state.ground[0];
    VoxelWeather_UpdateFogHeight(&state, pyre, 24, 22, 0.0f, 16.0 + 1.0 / 60.0);
    assert(state.ground[0] < before && state.ground[0] > 0.0f);

    /* Map changes and resumed sessions initialise at their actual elevation;
     * stopping the fog discards the old anchor, including for other caves. */
    VoxelWeather_UpdateFogHeight(&state, pyre, 24, 21, 7.0f, 16.1);
    assert(near(state.ground[0], 7.0f, 0.0001f) && near(state.ground[1], 7.0f, 0.0001f));
    VoxelWeather_UpdateFogHeight(&state, cave, 24, 4, 0.0f, 16.2);
    assert(state.profile == NULL);
    VoxelWeather_UpdateFogHeight(&state, pyre, 24, 22, 2.0f, 16.3);
    assert(near(state.ground[0], 2.0f, 0.0001f));
    VoxelWeather_UpdateFogHeight(&state, NULL, 24, 22, 0.0f, 16.4);
    assert(state.profile == NULL);
    VoxelWeather_UpdateFogHeight(&state, pyre, 24, 22, 6.0f, 16.5);
    assert(near(state.ground[0], 6.0f, 0.0001f));
    VoxelWeather_UpdateFogHeight(&state, pyre, 24, 22, 4.0f, 20.0);
    assert(near(state.ground[0], 4.0f, 0.0001f));
    VoxelWeather_UpdateFogHeight(&state, pyre, 24, 22, 5.0f, 19.0);
    assert(near(state.ground[0], 5.0f, 0.0001f));
    puts("PASS: Mt. Pyre fog follows climbs gradually, remains separated, and resets safely");
    return 0;
}
