"""Check whether world weather safely replaces or retains the game's sprites."""
from pathlib import Path
import re
import subprocess
import tempfile

from voxel_runtime_test import function

ROOT = Path(__file__).resolve().parents[1]
voxel = (ROOT / 'src/voxel/ctr_voxel.c').read_text()
assert 'sWeatherSeconds' in function(voxel, 'static void DappleFrame(void)\n{')
kind = re.search(r'static const WeatherKind sBubbleKind = \{.*?\n\};', voxel, re.DOTALL)
assert kind
prelude = r'''
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
typedef enum { VOXEL_WEATHER_CLEAR, VOXEL_WEATHER_RAIN, VOXEL_WEATHER_SAND,
               VOXEL_WEATHER_ASH, VOXEL_WEATHER_UNDERWATER } VoxelWeatherClass;
typedef struct { float velocity[3], width, length, alpha; } WeatherGroup;
typedef struct { float box[3], low; uint32_t colour; float alpha; WeatherGroup groups[3]; } WeatherKind;
@KIND@
static bool sHaveWeatherProgram = true, hasBubbles = true;
static char data;
static void *sStreaks = &data, *sFlakes = &data, *sBubbles = &data;
static bool VoxelWorld_UnderwaterBubbles(void) { return hasBubbles; }
'''.replace('@KIND@', kind.group())
checks = r'''
int main(void) {
    assert(OwnsWeather(VOXEL_WEATHER_RAIN));
    assert(OwnsWeather(VOXEL_WEATHER_SAND));
    assert(OwnsWeather(VOXEL_WEATHER_ASH));
    assert(OwnsWeather(VOXEL_WEATHER_UNDERWATER));
    assert(!OwnsWeather(VOXEL_WEATHER_CLEAR));
    hasBubbles = false; assert(!OwnsWeather(VOXEL_WEATHER_UNDERWATER));
    hasBubbles = true; sBubbles = NULL; assert(!OwnsWeather(VOXEL_WEATHER_UNDERWATER));
    assert(OwnsWeather(VOXEL_WEATHER_RAIN));
    sBubbles = &data; sHaveWeatherProgram = false;
    assert(!OwnsWeather(VOXEL_WEATHER_UNDERWATER) && !OwnsWeather(VOXEL_WEATHER_RAIN));
    sHaveWeatherProgram = true; sStreaks = NULL;
    assert(!OwnsWeather(VOXEL_WEATHER_RAIN) && !OwnsWeather(VOXEL_WEATHER_SAND));
    assert(OwnsWeather(VOXEL_WEATHER_UNDERWATER));
    sFlakes = NULL; assert(!OwnsWeather(VOXEL_WEATHER_ASH));
    assert(sBubbleKind.groups[0].velocity[1] > 0 && sBubbleKind.groups[1].velocity[1] > 0);
    assert(sBubbleKind.groups[2].velocity[1] < sBubbleKind.groups[0].velocity[1]);
    assert(sBubbleKind.groups[2].width < sBubbleKind.groups[0].width);
    puts("PASS underwater: rising bubbles, slow sediment and original-sprite fallback");
    return 0;
}
'''
source = prelude + function(voxel, 'static bool OwnsWeather(') + checks
with tempfile.TemporaryDirectory() as tmp:
    path, binary = Path(tmp) / 'test.c', Path(tmp) / 'test'
    path.write_text(source)
    subprocess.run(['gcc', '-std=c11', '-Wall', '-Wextra', '-Werror', str(path), '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
