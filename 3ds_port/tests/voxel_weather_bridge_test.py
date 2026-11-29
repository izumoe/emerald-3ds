"""Compile the real game-to-renderer weather bridge with controlled game state."""
from pathlib import Path
import subprocess
import tempfile

from voxel_runtime_test import function

ROOT = Path(__file__).resolve().parents[1]
repo = ROOT.parent
world = (ROOT / 'src/voxel/voxel_world.c').read_text()
prelude = r'''
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include "voxel_world.h"
#include "constants/weather.h"
#define PLATFORM_3DS 1
#define MAX_RAIN_SPRITES 24
typedef uint8_t u8;
static u8 current;
static u8 GetCurrentWeather(void) { return current; }
static struct {
    int colorMapIndex, curRainSpriteIndex, currBlendEVA;
    int ashSpritesCreated, sandstormSpritesCreated, fogHSpritesCreated, initStep;
    int droughtBrightnessStage, weatherGfxLoaded;
} state, *gWeatherPtr = &state;
'''
checks = r'''
static bool near(float a, float b) { return fabsf(a-b) < 0.0001f; }
int main(void) {
    current = WEATHER_RAIN_THUNDERSTORM; state.colorMapIndex = 19;
    assert(VoxelWorld_Weather() == VOXEL_WEATHER_RAIN);
    assert(near(VoxelWorld_Lightning(), 1.0f));
    current = WEATHER_DOWNPOUR;
    assert(VoxelWorld_Weather() == VOXEL_WEATHER_RAIN);
    assert(near(VoxelWorld_Lightning(), 1.0f));
    state.colorMapIndex = 11; assert(near(VoxelWorld_Lightning(), 0.5f));
    state.colorMapIndex = 3; assert(near(VoxelWorld_Lightning(), 0.0f));
    current = WEATHER_RAIN; state.colorMapIndex = 19;
    assert(near(VoxelWorld_Lightning(), 0.0f));
    state.curRainSpriteIndex = 10; assert(near(VoxelWorld_WeatherAmount(), 10.0f/24.0f));

    current = WEATHER_DROUGHT;
    assert(VoxelWorld_Weather() == VOXEL_WEATHER_SUN);
    state.initStep = 3; state.droughtBrightnessStage = 6; state.weatherGfxLoaded = 0;
    assert(near(VoxelWorld_DroughtAmount(), 0.0f));
    state.initStep = 4; state.droughtBrightnessStage = 0;
    assert(near(VoxelWorld_DroughtAmount(), 0.0f));
    state.droughtBrightnessStage = 3; assert(near(VoxelWorld_DroughtAmount(), 0.5f));
    state.droughtBrightnessStage = 6; assert(near(VoxelWorld_DroughtAmount(), 1.0f));
    state.droughtBrightnessStage = -1; assert(near(VoxelWorld_DroughtAmount(), 0.0f));
    state.weatherGfxLoaded = 1; assert(near(VoxelWorld_DroughtAmount(), 1.0f));
    current = WEATHER_SUNNY; assert(near(VoxelWorld_DroughtAmount(), 0.0f));

    current = WEATHER_VOLCANIC_ASH;
    assert(VoxelWorld_Weather() == VOXEL_WEATHER_ASH);
    state.ashSpritesCreated = 0; state.currBlendEVA = 16;
    assert(near(VoxelWorld_WeatherAmount(), 0.0f));
    state.ashSpritesCreated = 1; state.currBlendEVA = 8;
    assert(near(VoxelWorld_WeatherAmount(), 0.5f));
    state.currBlendEVA = 20; assert(near(VoxelWorld_WeatherAmount(), 1.0f));

    current = WEATHER_UNDERWATER_BUBBLES;
    assert(VoxelWorld_Weather() == VOXEL_WEATHER_UNDERWATER && VoxelWorld_UnderwaterBubbles());
    state.fogHSpritesCreated = 0; state.currBlendEVA = 4;
    assert(near(VoxelWorld_WeatherAmount(), 0.0f));
    state.fogHSpritesCreated = 1; state.currBlendEVA = 2;
    assert(near(VoxelWorld_WeatherAmount(), 0.5f));
    state.currBlendEVA = 4; assert(near(VoxelWorld_WeatherAmount(), 1.0f));
    state.currBlendEVA = 12; assert(near(VoxelWorld_WeatherAmount(), 1.0f));
    current = WEATHER_UNDERWATER;
    assert(VoxelWorld_Weather() == VOXEL_WEATHER_UNDERWATER && !VoxelWorld_UnderwaterBubbles());
    current = WEATHER_FOG_HORIZONTAL;
    assert(VoxelWorld_Weather() == VOXEL_WEATHER_FOG && !VoxelWorld_UnderwaterBubbles());
    puts("PASS weather bridge: storms, ash and underwater state and fades");
    return 0;
}
'''
source = prelude + ''.join(function(world, sig) for sig in (
    'VoxelWeatherClass VoxelWorld_Weather(void)',
    'float VoxelWorld_WeatherAmount(void)',
    'bool VoxelWorld_UnderwaterBubbles(void)',
    'float VoxelWorld_Lightning(void)',
    'float VoxelWorld_DroughtAmount(void)',
)) + checks
with tempfile.TemporaryDirectory() as tmp:
    path, binary = Path(tmp) / 'test.c', Path(tmp) / 'test'
    path.write_text(source)
    subprocess.run(['gcc', '-std=c11', '-Wall', '-Wextra', '-Werror',
                    '-I', str(ROOT / 'src/voxel'), '-I', str(repo / 'build/production/include'),
                    str(path), '-lm', '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
