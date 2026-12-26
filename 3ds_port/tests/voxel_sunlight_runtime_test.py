"""Exercise the renderer's actual outdoor light selection and weather fades."""
from pathlib import Path
import subprocess
import tempfile

from voxel_runtime_test import function

ROOT = Path(__file__).resolve().parents[1]
voxel = (ROOT / 'src/voxel/ctr_voxel.c').read_text()
source = r'''
#include <assert.h>
#include <stdbool.h>
#include <math.h>
#include <stdio.h>
#include "voxel_sunlight.h"
#include "voxel_rain.h"
#define CTR_VOXEL_LIGHTING 1
typedef enum { VOXEL_WEATHER_CLEAR, VOXEL_WEATHER_SUN, VOXEL_WEATHER_RAIN,
               VOXEL_WEATHER_FOG, VOXEL_WEATHER_PARTICLES, VOXEL_WEATHER_SHADE,
               VOXEL_WEATHER_SAND, VOXEL_WEATHER_ASH, VOXEL_WEATHER_UNDERWATER } VoxelWeatherClass;
typedef struct { float sun[3], shade[3], haze, dappleLow, dappleHigh, rays, bloom, motes;
                 float hazeRgb[3], hazeStart, hazeRamp, glitter, fireflies; } VoxelLight;
typedef struct { float rgb[3], daylight, glow;
                 float sun[3], shade[3], haze[3];
                 float hazeAmount, bloom, rays, moonRays; } CtrDayNightLight;
typedef struct { float rgb[3], amount; } CtrDayNightBlend;
static CtrDayNightLight cycle = {
    {1, 0.8f, 0.65f}, 0.35f, 0,
    {1, 0.8f, 0.65f}, {1, 0.8f, 0.65f}, {1, 0.8f, 0.65f},
    1.0f, 1.0f, 0.35f, 0.0f
};
static bool outdoors = true, sOutdoorLit = false, sMeasureFireflies = false;
static VoxelWeatherClass weather = VOXEL_WEATHER_CLEAR;
static float amount, fog, sDroughtBlend;
static const CtrDayNightLight *CtrDayNight_Get(void) { return &cycle; }
static CtrDayNightBlend CtrDayNight_Moonlight(const CtrDayNightLight *c, float f, const float rgb[3]) {
    (void)c; (void)f; (void)rgb; return (CtrDayNightBlend){{0, 0, 0}, 0};
}
static bool CtrGame_IsOutdoor(void) { return outdoors; }
static bool VoxelWorld_Underground(void) { return false; }
static VoxelWeatherClass VoxelWorld_Weather(void) { return weather; }
static float VoxelWorld_WeatherAmount(void) { return amount; }
static float VoxelWorld_FogDensity(void) { return fog; }
static float Clamp(float v, float lo, float hi) { return v < lo ? lo : v > hi ? hi : v; }
static float GlitterHour(const CtrDayNightLight *c, bool *moon) { (void)c; *moon = false; return 0.0f; }
static void EdgeFadeLight(VoxelLight *l, const CtrDayNightBlend *m) { (void)l; (void)m; }
static VoxelLight BaseLightFor(bool indoor) {
    (void)indoor;
    return (VoxelLight){{1, 1, 1}, {1, 1, 1}, 0.2f, 0.9f, 1.1f, 0.1f, 0.1f, 0.2f,
                        {1, 1, 1}, 1, 1, 0, 0};
}
'''
source += function(voxel, 'static VoxelLight LightFor(bool indoor)\n{')
source += r'''
static int near(float a, float b) { return fabsf(a-b) < 0.00001f; }
static VoxelLight FreshLight(bool indoor) { sOutdoorLit = false; return LightFor(indoor); }
int main(void) {
    VoxelLight clear = FreshLight(false);
    assert(clear.sun[0] > 1 && clear.bloom > 0.1f);
    assert(near(clear.bloom, 0.1315f));
    assert(near(clear.rays, 0.1f * cycle.daylight));
    VoxelLight indoor = FreshLight(true);
    assert(near(indoor.sun[0], 1) && near(indoor.bloom, 0.1f));
    outdoors = false;
    VoxelLight cave = FreshLight(false);
    assert(near(cave.sun[0], 1) && near(cave.sun[2], cycle.rgb[2]) && near(cave.bloom, 0.1f));
    outdoors = true;
    const VoxelWeatherClass blends[] = {VOXEL_WEATHER_RAIN, VOXEL_WEATHER_FOG,
                                        VOXEL_WEATHER_SAND, VOXEL_WEATHER_ASH};
    for (unsigned i = 0; i < sizeof(blends)/sizeof(blends[0]); ++i) {
        weather = blends[i]; amount = fog = 0;
        VoxelLight dry = FreshLight(false);
        assert(near(dry.sun[0], clear.sun[0]) && near(dry.bloom, clear.bloom));
        amount = fog = 0.25f;
        VoxelLight partial = FreshLight(false);
        assert(partial.sun[0] < dry.sun[0] && partial.sun[0] > 1);
        amount = fog = 1;
        VoxelLight full = FreshLight(false);
        assert(near(full.sun[0], 1) && near(full.sun[2], cycle.rgb[2]) && near(full.bloom, 0.1f));
    }
    weather = VOXEL_WEATHER_UNDERWATER;
    assert(near(FreshLight(false).bloom, 0.1f));
    weather = VOXEL_WEATHER_PARTICLES;
    assert(near(FreshLight(false).bloom, 0.1f));
    weather = VOXEL_WEATHER_SUN; sDroughtBlend = 1;
    assert(near(FreshLight(false).bloom, 0.1f));
    sDroughtBlend = 0; cycle.daylight = 0;
    assert(near(FreshLight(false).bloom, 0.1f));
    puts("PASS sunlight runtime: indoor, cave, weather fades, drought and night");
    return 0;
}
'''
with tempfile.TemporaryDirectory() as tmp:
    src, binary = Path(tmp) / 'test.c', Path(tmp) / 'test'
    src.write_text(source)
    subprocess.run(['gcc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                    '-I', str(ROOT / 'src/voxel'), str(src), '-lm', '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
