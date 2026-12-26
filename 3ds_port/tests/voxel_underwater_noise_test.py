"""Check underwater grain's weather, fade, stereo and UI boundaries."""
from pathlib import Path
import subprocess
import tempfile

from voxel_runtime_test import function

ROOT = Path(__file__).resolve().parents[1]
voxel = (ROOT / 'src/voxel/ctr_voxel.c').read_text()
from video_text import read_video
video = read_video()
prelude = r'''
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include "voxel_underwater.h"
#define CTR_VOXEL_LIGHTING 1
typedef struct { int ready; } C3D_Tex;
typedef struct { bool indoor; } VoxelMapInstance;
enum { VOXEL_WEATHER_CLEAR, VOXEL_WEATHER_UNDERWATER };
static C3D_Tex sWaterNoiseTex;
static VoxelMapInstance map;
static bool sReady = true, sHaveWaterNoise = true, hasMap = true;
static struct { bool on; } sBattle;
static struct { float amount; } sWorldFade;
static double sWeatherSeconds = 10;
static int weather = VOXEL_WEATHER_UNDERWATER;
static float water = 1, neutral;
static const VoxelMapInstance *VoxelWorld_Instance(int n) { (void)n; return hasMap ? &map : NULL; }
static int VoxelWorld_Weather(void) { return weather; }
static float VoxelWorld_WeatherAmount(void) { return water; }
static float CtrVoxel_SwoopNeutral(void) { return neutral; }
'''
checks = r'''
int main(void) {
    assert(VoxelUnderwater_Noise(0, 0, 0) == 0);
    unsigned lo = 255, hi = 0;
    for (unsigned y = 0; y < 128; ++y) for (unsigned x = 0; x < 128; ++x) {
        unsigned c = VoxelUnderwater_Noise(x, y, 128);
        assert(c == VoxelUnderwater_Noise(x + 128, y, 128));
        assert(c == VoxelUnderwater_Noise(x, y + 128, 128));
        if (c < lo) lo = c;
        if (c > hi) hi = c;
    }
    assert(lo >= 32 && hi <= 224 && hi - lo > 150);
    float u = 0, v = 0, amount = 0;
    assert(CtrVoxel_WaterNoise(&u, &v, &amount) == &sWaterNoiseTex);
    assert(u >= 0 && u < 1 && v >= 0 && v < 1 && fabsf(amount - 0.10f) < 0.0001f);
    float firstU = u, firstV = v, firstAmount = amount;
    assert(CtrVoxel_WaterNoise(&u, &v, &amount) == &sWaterNoiseTex);
    assert(u == firstU && v == firstV && amount == firstAmount);
    sWeatherSeconds += 1; CtrVoxel_WaterNoise(&u, &v, &amount);
    assert(u != firstU || v != firstV);
    sWorldFade.amount = 1; assert(!CtrVoxel_WaterNoise(&u, &v, &amount));
    sWorldFade.amount = 0; neutral = 1; assert(!CtrVoxel_WaterNoise(&u, &v, &amount));
    neutral = 0; water = 0; assert(!CtrVoxel_WaterNoise(&u, &v, &amount));
    water = 1; weather = VOXEL_WEATHER_CLEAR; assert(!CtrVoxel_WaterNoise(&u, &v, &amount));
    weather = VOXEL_WEATHER_UNDERWATER; map.indoor = true; assert(!CtrVoxel_WaterNoise(&u, &v, &amount));
    map.indoor = false; sBattle.on = true; assert(!CtrVoxel_WaterNoise(&u, &v, &amount));
    sBattle.on = false; hasMap = false; assert(!CtrVoxel_WaterNoise(&u, &v, &amount));
    hasMap = true; sHaveWaterNoise = false; assert(!CtrVoxel_WaterNoise(&u, &v, &amount));
    sHaveWaterNoise = true; sReady = false; assert(!CtrVoxel_WaterNoise(&u, &v, &amount));
    puts("PASS underwater noise: tileable grain, shared stereo state, fades and fallback");
    return 0;
}
'''
render = function(video, 'static void RenderVoxelTo(C3D_RenderTarget *target, int eye, uint32_t clear, bool first)\n{')
assert render.index('VoxelBloomCompose(bloom)') < render.index('VoxelWaterNoise()') < render.index('ComposeVoxelOverlay()')
source = prelude + function(voxel, 'const C3D_Tex *CtrVoxel_WaterNoise(') + checks
with tempfile.TemporaryDirectory() as tmp:
    path, binary = Path(tmp) / 'test.c', Path(tmp) / 'test'
    path.write_text(source)
    subprocess.run(['gcc', '-std=c11', '-Wall', '-Wextra', '-Werror',
                    '-I', str(ROOT / 'src/voxel'), str(path), '-lm', '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
