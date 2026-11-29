"""Exercise the actual expanded weather buffer and its low-memory fallback."""
from pathlib import Path
import subprocess
import tempfile

from voxel_runtime_test import function

ROOT = Path(__file__).resolve().parents[1]
voxel = (ROOT / 'src/voxel/ctr_voxel.c').read_text()
prelude = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#define VOXEL_STREAKS_BASE 768
#define VOXEL_STREAKS 1536
#define VOXEL_FLAKES 512
#define VOXEL_BUBBLES 108
#define VOXEL_WEATHER_GROUPS 3
#define VOXEL_STREAK_VERTICES 6
#define VOXEL_FLAKE_VERTICES 12
#define VOXEL_BUBBLE_VERTICES 36
#define VOXEL_FLAKE_RIM 0.35f
#define VOXEL_SHADE_SCALE 16384.0f
#define CTR_LOG_ERROR 1
#define CTR_LOG_VIDEO 2
typedef struct { int8_t across, along, pad[2]; int16_t x, y, z, alpha; } WeatherVertex;
static WeatherVertex *sStreaks, *sFlakes, *sBubbles;
static unsigned sStreakCapacity;
static size_t budget, used;
static unsigned flushes;
static void *linearAlloc(size_t n) {
    if (n > budget - used) return NULL;
    size_t *p = malloc(n + sizeof(*p)); assert(p); *p = n; used += n; return p + 1;
}
static void linearFree(void *v) {
    if (v) { size_t *p = (size_t *)v - 1; assert(used >= *p); used -= *p; free(p); }
}
static void GSPGPU_FlushDataCache(const void *p, size_t n) { assert(p && n); ++flushes; }
static void CtrLog_Write(int level, const char *s) { (void)level; (void)s; }
'''
checks = r'''
static void cleanup(void) {
    linearFree(sStreaks); linearFree(sFlakes); linearFree(sBubbles);
    sStreaks = sFlakes = sBubbles = NULL; sStreakCapacity = 0; flushes = 0;
    assert(used == 0);
}
int main(void) {
    budget = 1024 * 1024; MakeWeather();
    assert(sStreaks && sFlakes && sBubbles && sStreakCapacity == VOXEL_STREAKS && flushes == 3);
    /* Each bubble is a hollow ring sharing one centre; sediment is filled. */
    for (unsigned v = 0; v < VOXEL_BUBBLE_VERTICES; ++v) {
        assert(sBubbles[v].x == sBubbles[0].x && sBubbles[v].y == sBubbles[0].y && sBubbles[v].z == sBubbles[0].z);
        assert(sBubbles[v].across || sBubbles[v].along);
    }
    assert(sBubbles[(VOXEL_BUBBLES * 2 / 3) * VOXEL_BUBBLE_VERTICES].across == 0);
    assert(sBubbles[(VOXEL_BUBBLES * 2 / 3) * VOXEL_BUBBLE_VERTICES].along == 0);
    cleanup();
    /* The large buffer fits alone, but not alongside flakes. */
    budget = 140000; MakeWeather();
    assert(sStreaks && sFlakes && !sBubbles && sStreakCapacity == VOXEL_STREAKS_BASE && flushes == 2);
    cleanup();
    /* Neither complete configuration fits: leave the original fallback on. */
    budget = 60000; MakeWeather();
    assert(!sStreaks && !sFlakes && !sBubbles && sStreakCapacity == 0 && flushes == 0 && used == 0);
    puts("PASS weather memory: bubble geometry and optional low-memory fallback");
    return 0;
}
'''
source = prelude + ''.join(function(voxel, sig) for sig in (
    'static float MoteRandom(',
    'static int16_t WeatherFraction(',
    'static void WeatherCorner(',
    'static void MakeWeather(void)\n{',
)) + checks
with tempfile.TemporaryDirectory() as tmp:
    path, binary = Path(tmp) / 'test.c', Path(tmp) / 'test'
    path.write_text(source)
    subprocess.run(['gcc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
                    str(path), '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
