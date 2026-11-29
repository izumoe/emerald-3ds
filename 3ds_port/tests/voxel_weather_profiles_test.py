"""Exercise weather selection and the renderer's real fog light blending."""
from pathlib import Path
import subprocess
import tempfile

from voxel_runtime_test import function

ROOT = Path(__file__).resolve().parents[1]
voxel = (ROOT / 'src/voxel/ctr_voxel.c').read_text()
prelude = r'''
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stdio.h>
#include "voxel_weather_profiles.h"
#include "voxel_shaft_profiles.h"
#include "voxel_rain.h"
#define CTR_VOXEL_LIGHTING 1
#define VOXEL_HAZE_MAX 0.14f
#define VOXEL_HAZE_COLOUR 0xFFFAE6D2u
#define VOXEL_HAZE_START 1.05f
#define VOXEL_HAZE_RAMP 0.60f
typedef enum { VOXEL_WEATHER_CLEAR, VOXEL_WEATHER_SUN, VOXEL_WEATHER_RAIN, VOXEL_WEATHER_FOG,
               VOXEL_WEATHER_PARTICLES, VOXEL_WEATHER_SHADE, VOXEL_WEATHER_SAND, VOXEL_WEATHER_ASH,
               VOXEL_WEATHER_UNDERWATER } VoxelWeatherClass;
typedef struct {
    float sun[3], shade[3], haze, dappleLow, dappleHigh, rays, bloom, motes;
    float hazeRgb[3], hazeStart, hazeRamp;
} VoxelLight;
typedef struct { int mapGroup, mapNum; } VoxelMapInstance;
static VoxelMapInstance map = {24, 4};
static bool hasMap = true;
static float density, amount, bolt, sDroughtBlend;
static VoxelWeatherClass weather = VOXEL_WEATHER_CLEAR;
static const VoxelMapInstance *VoxelWorld_Instance(int n) {
    (void)n; return hasMap ? &map : NULL;
}
static float VoxelWorld_FogDensity(void) { return density; }
static float VoxelWorld_WeatherAmount(void) { return amount; }
static float VoxelWorld_Lightning(void) { return bolt; }
static bool VoxelWorld_Underground(void) { return true; }
static VoxelWeatherClass VoxelWorld_Weather(void) { return weather; }
'''
checks = r'''
static bool near(float a, float b) { return fabsf(a-b) < 0.0001f; }
int main(void) {
    const VoxelFogProfile *p = VoxelWeather_FogProfile(24, 4, true, true);
    assert(p && p->bankCount == 2 && p->layeredFloor);
    assert(p->banks[0].height < p->banks[1].height);
    assert(p->banks[0].driftX != p->banks[1].driftX);
    assert(p->gloom > 0.0f && p->gloom < 1.0f);
    assert(!VoxelWeather_FogProfile(24, 4, false, true));
    assert(!VoxelWeather_FogProfile(24, 4, true, false));
    assert(!VoxelWeather_FogProfile(24, 10, true, true));
    assert(!VoxelWeather_FogProfile(1, 4, true, true));
    const VoxelFogProfile *pyre = VoxelWeather_FogProfile(24, 22, false, true);
    const VoxelFogProfile *origin = VoxelWeather_FogProfile(24, 42, true, true);
    assert(pyre && origin && pyre->layeredFloor && origin->layeredFloor);
    assert(VoxelWeather_FogProfile(24, 21, false, true) == pyre);
    assert(!VoxelWeather_FogProfile(24, 21, false, false));
    assert(!VoxelWeather_FogProfile(24, 22, true, true));
    assert(!VoxelWeather_FogProfile(24, 42, false, true));

    VoxelLight clear = {{1, 1, 1}, {1, 1, 1}, 0.14f, 1, 1, 0.1f,
                        0.1f, 0.5f, {0.8f, 0.8f, 0.8f}, 1.05f, 0.6f};
    density = 0.0f;
    VoxelLight a = FogLight(&clear, true);
    assert(near(a.haze, clear.haze) && near(a.sun[0], clear.sun[0]));
    density = 0.5f;
    VoxelLight b = FogLight(&clear, true);
    assert(near(b.haze, (clear.haze + p->haze) * 0.5f));
    assert(near(b.sun[1], (clear.sun[1] + p->sun[1]) * 0.5f));
    density = 1.0f;
    VoxelLight c = FogLight(&clear, true);
    assert(near(c.haze, p->haze) && near(c.hazeRgb[2], p->hazeRgb[2]));
    map.mapNum = 10;
    c = FogLight(&clear, true);
    assert(near(c.haze, 0.86f) && near(c.sun[0], 0.76f));
    map.mapNum = 4; hasMap = false;
    c = FogLight(&clear, true);
    assert(near(c.haze, 0.86f));
    hasMap = true;
    c = FogLight(&clear, false);
    assert(near(c.haze, 0.70f));
    map.mapNum = 22;
    c = FogLight(&clear, false);
    assert(near(c.haze, pyre->haze) && near(c.hazeRgb[2], pyre->hazeRgb[2]));
    map.mapNum = 42;
    c = FogLight(&clear, true);
    assert(near(c.haze, origin->haze) && near(c.sun[0], origin->sun[0]));
    map.mapNum = 4;

    weather = VOXEL_WEATHER_CLEAR;
    VoxelLight sunny = BaseLightFor(false);
    weather = VOXEL_WEATHER_RAIN; amount = 0.0f;
    VoxelLight beginning = BaseLightFor(false);
    assert(near(beginning.sun[0], sunny.sun[0]) && near(beginning.haze, sunny.haze));
    amount = 0.20f;
    VoxelLight drizzle = BaseLightFor(false);
    amount = 0.42f;
    VoxelLight rainy = BaseLightFor(false);
    assert(rainy.sun[0] < drizzle.sun[0] && drizzle.sun[0] < sunny.sun[0]);
    assert(rainy.haze > drizzle.haze && rainy.hazeRgb[0] < sunny.hazeRgb[0]);
    assert(rainy.sun[2] - rainy.sun[0] < 0.10f);
    amount = 1.0f;
    VoxelLight downpour = BaseLightFor(false);
    assert(downpour.sun[0] < rainy.sun[0] && downpour.haze > rainy.haze);
    bolt = 1.0f;
    VoxelLight flash = BaseLightFor(false);
    assert(flash.sun[0] > rainy.sun[0] && flash.bloom > rainy.bloom);
    sDroughtBlend = 0.6f;
    flash = BaseLightFor(false);
    assert(near(flash.sun[0], 1.55f) && near(flash.hazeRgb[0], 0.92f));
    bolt = 0.0f;

    weather = VOXEL_WEATHER_SUN; sDroughtBlend = 0.0f;
    VoxelLight normalSun = BaseLightFor(false);
    sDroughtBlend = 1.0f;
    VoxelLight dry = BaseLightFor(false);
    assert(dry.sun[0] > normalSun.sun[0] && dry.sun[2] < normalSun.sun[2]);
    assert(dry.haze > normalSun.haze && dry.hazeRgb[0] > dry.hazeRgb[2]);
    sDroughtBlend = 0.5f;
    VoxelLight warming = BaseLightFor(false);
    assert(near(warming.sun[0], (normalSun.sun[0] + dry.sun[0]) * 0.5f));
    sDroughtBlend = 0.0f;
    weather = VOXEL_WEATHER_ASH; amount = 0.0f;
    VoxelLight ashClear = BaseLightFor(false);
    assert(near(ashClear.haze, sunny.haze));
    amount = 1.0f;
    VoxelLight ashLight = BaseLightFor(false);
    assert(ashLight.haze > ashClear.haze && ashLight.sun[0] < ashClear.sun[0]);
    weather = VOXEL_WEATHER_UNDERWATER; amount = 0.0f;
    VoxelLight waterClear = BaseLightFor(false);
    assert(near(waterClear.sun[0], sunny.sun[0]));
    amount = 0.5f;
    VoxelLight waterHalf = BaseLightFor(false);
    amount = 1.0f;
    VoxelLight water = BaseLightFor(false);
    assert(near(waterHalf.sun[0], (waterClear.sun[0] + water.sun[0]) * 0.5f));
    assert(water.hazeRgb[2] > water.hazeRgb[0] && water.haze > waterClear.haze);
    assert(water.dappleHigh > water.dappleLow && water.motes == 0.0f);
    weather = VOXEL_WEATHER_SAND; amount = 1.0f;
    VoxelLight sandLight = BaseLightFor(false);
    assert(sandLight.haze > sunny.haze && sandLight.hazeRgb[0] > sandLight.hazeRgb[2]);
    map.mapNum = 11; weather = VOXEL_WEATHER_SHADE;
    VoxelLight forest = BaseLightFor(false);
    assert(forest.dappleHigh > 1.1f && forest.dappleLow < 0.9f && forest.motes >= 0.6f);
    weather = VOXEL_WEATHER_RAIN; amount = 1.0f;
    VoxelLight forestRain = BaseLightFor(false);
    assert(near(forestRain.dappleLow, forestRain.dappleHigh) && forestRain.motes == 0.0f);
    map.mapNum = 4;
    float blend = 0.0f;
    for (int i = 0; i < 36; ++i) {
        float next = VoxelWeather_Approach(blend, 1.0f, 1.0f / 36.0f);
        assert(next >= blend && next <= 1.0f);
        blend = next;
    }
    assert(near(blend, 1.0f));
    for (int i = 0; i < 36; ++i) {
        float next = VoxelWeather_Approach(blend, 0.0f, 1.0f / 36.0f);
        assert(next <= blend && next >= 0.0f);
        blend = next;
    }
    assert(near(blend, 0.0f));

    unsigned selected = 0, falling = 0, splashing = 0, changed = 0;
    for (int z = -20; z <= 20; ++z)
        for (int x = -20; x <= 20; ++x) {
            VoxelRainImpact impact, other;
            bool on = VoxelRain_Impact(x, z, 0.125, &impact);
            assert(on == VoxelRain_Impact(x, z, 1.125, &other));
            if (!on) continue;
            ++selected;
            assert(near(impact.phase, other.phase));
            if (!near(impact.x, other.x) || !near(impact.z, other.z)) ++changed;
            if (impact.phase < 0.64f) {
                assert(VoxelRain_Impact(x, z, 0.175, &other));
                assert(near(impact.x, other.x) && near(impact.z, other.z));
                assert(near(impact.phase + 0.05f, other.phase));
            }
            assert(impact.x >= 0.26f && impact.x <= 0.74f);
            assert(impact.z >= 0.26f && impact.z <= 0.74f);
            assert(impact.phase >= 0.0f && impact.phase < 0.70f);
            if (impact.phase < 0.22f) ++falling; else ++splashing;
        }
    assert(selected > 200 && selected < 400 && falling && splashing && changed > 200);
    assert(VoxelRain_Strength(-1.0f) == 0.0f);
    assert(VoxelRain_Strength(0.0f) == 0.0f);
    assert(near(VoxelRain_Strength(0.25f), 0.5f));
    assert(VoxelRain_Strength(1.0f) == 1.0f);
    assert(VoxelWeather_DownpourStrength(10.0f / 24.0f) == 0.0f);
    assert(VoxelWeather_DownpourStrength(16.0f / 24.0f) == 0.0f);
    assert(near(VoxelWeather_DownpourStrength(5.0f / 6.0f), 0.5f));
    assert(near(VoxelWeather_DownpourStrength(1.0f), 1.0f));
    assert(near(VoxelWeather_DownpourStrength(2.0f), 1.0f));
    assert(VoxelWeather_StreaksShown(512, 256, 1.0f, true) == 512);
    assert(VoxelWeather_StreaksShown(512, 256, 1.0f, false) == 256);
    assert(VoxelWeather_StreaksShown(256, 256, 1.0f, true) == 256);
    assert(VoxelWeather_StreaksShown(512, 256, 0.0f, true) == 0);
    assert(VoxelWeather_StreaksShown(512, 256, 2.0f / 3.0f, true) == 171);
    assert(VoxelWeather_StreaksShown(512, 256, 5.0f / 6.0f, true) == 320);
    assert(VoxelWeather_SandStreaksShown(512, 256, 1.0f) == 384);
    assert(VoxelWeather_SandStreaksShown(256, 256, 1.0f) == 256);
    assert(VoxelWeather_SandStreaksShown(512, 256, 0.5f) == 192);
    assert(VoxelWeather_SandStreaksShown(512, 256, -1.0f) == 0);
    assert(near(VoxelWeather_FilmBurnStrength(1.0f, 0.0f, 0.0f), 0.38f));
    assert(VoxelWeather_FilmBurnStrength(0.0f, 0.0f, 0.0f) == 0.0f);
    assert(VoxelWeather_FilmBurnStrength(1.0f, 1.0f, 0.0f) == 0.0f);
    assert(VoxelWeather_FilmBurnStrength(1.0f, 0.0f, 1.0f) == 0.0f);
    assert(VoxelWeather_FilmBurnStrength(0.5f, 0.0f, 0.0f) < VoxelWeather_FilmBurnStrength(1.0f, 0.0f, 0.0f));

    VoxelWeatherMotion rain = VoxelWeather_Motion(VOXEL_PARTICLE_RAIN);
    VoxelWeatherMotion sand = VoxelWeather_Motion(VOXEL_PARTICLE_SAND);
    VoxelWeatherMotion ash = VoxelWeather_Motion(VOXEL_PARTICLE_ASH);
    assert(sand.x > rain.x && ash.z > rain.z);
    for (int i = -1000; i <= 1000; ++i) {
        float phase = i * 0.01f;
        assert(fabsf(VoxelWeather_Gust(phase, sand.x)) <= sand.x + 0.00001f);
        assert(fabsf(VoxelWeather_Gust(phase + 0.0001f, sand.x)
                     - VoxelWeather_Gust(phase, sand.x)) < 0.0001f);
    }
    puts("PASS weather profiles: selection, fog fades, fallback and smooth gusts");
    return 0;
}
'''
source = prelude + function(voxel, 'static VoxelLight LightMix(') \
                 + function(voxel, 'static VoxelLight FogLight(') \
                 + function(voxel, 'static VoxelLight BaseLightFor(') + checks
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / 'test.c'
    path.write_text(source)
    binary = Path(tmp) / 'test'
    subprocess.run(['gcc', '-std=c11', '-Wall', '-Wextra', '-Werror',
                    '-I', str(ROOT / 'src/voxel'), str(path), '-lm', '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
