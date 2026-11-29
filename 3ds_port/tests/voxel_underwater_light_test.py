"""Exercise the actual underwater shafts and seamless caustic texture."""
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
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "voxel_underwater.h"
#include "voxel_rain.h"
#define VOXEL_SHAFT_MAX 14
#define VOXEL_SHAFT_VERTICES 36
#define VOXEL_SHAFT_DUST_VERTICES 12
#define VOXEL_SHAFT_BUDGET 132
#define VOXEL_SHADE_SCALE 16384.0f
typedef struct { float u, v; int16_t x, y, z, shade; } VoxelGpuVertex;
typedef struct { int mapGroup, mapNum; bool indoor; } VoxelMapInstance;
static VoxelGpuVertex storage[VOXEL_SHAFT_MAX * VOXEL_SHAFT_BUDGET + 1], *sShafts = storage;
static unsigned sShaftCount;
static int sShaftOriginX, sShaftOriginZ, sDappleAnchorX, sDappleAnchorZ;
static float sShaftBrightness;
static bool sShaftUnderwater, missing;
static double sWeatherSeconds = 5;
static struct { float x, z, targetX, targetZ; } sCamera = {0, 12, 0, 0};
static VoxelMapInstance map = {0, 50, false};
static struct { float daylight; } day = {0.8f};
static float amount = 1;
static unsigned flushes;
static float VoxelWorld_WeatherAmount(void) { return amount; }
static const void *CtrDayNight_Unused(void) { return NULL; }
static const typeof(day) *CtrDayNight_Get(void) { (void)CtrDayNight_Unused; return &day; }
static const VoxelMapInstance *VoxelWorld_GetInstanceAt(int x, int z) { (void)x; (void)z; return missing ? NULL : &map; }
static float VoxelRelief_LiftAt(float x, float z) { (void)x; (void)z; return 2.0f; }
static float VoxelRelief_ShiftAt(float x, float z) { (void)x; (void)z; return 0.5f; }
static void GSPGPU_FlushDataCache(const void *p, unsigned n) { assert(p == storage && n <= sizeof(storage)); ++flushes; }
'''
checks = r'''
int main(void) {
    assert(VoxelUnderwater_OpenSea(0, 50) && VoxelUnderwater_OpenSea(0, 56));
    assert(VoxelUnderwater_OpenSea(24, 69));
    assert(!VoxelUnderwater_OpenSea(0, 49) && !VoxelUnderwater_OpenSea(0, 57));
    assert(!VoxelUnderwater_OpenSea(24, 60) && !VoxelUnderwater_OpenSea(24, 70));
    assert(VoxelUnderwater_Caustic(0, 0, 0) == 0);
    unsigned lo = 255, hi = 0, total = 0;
    static uint8_t image[128 * 128], scratch[128 * 128];
    for (unsigned y = 0; y < 128; ++y) for (unsigned x = 0; x < 128; ++x) {
        unsigned c = VoxelUnderwater_Caustic(x, y, 128);
        assert(c == VoxelUnderwater_Caustic(x + 128, y, 128));
        assert(c == VoxelUnderwater_Caustic(x, y + 128, 128));
        if (c < lo) lo = c;
        if (c > hi) hi = c;
        total += c;
        image[y * 128 + x] = c;
    }
    assert(hi - lo > 100 && total / (128 * 128) > 30 && total / (128 * 128) < 180);
    unsigned long before = 0, after = 0;
    for (unsigned y = 0; y < 128; ++y) for (unsigned x = 0; x < 128; ++x)
        before += abs((int)image[y * 128 + x] - (int)image[y * 128 + ((x + 1) % 128)]);
    VoxelUnderwater_Soften(image, scratch, 128);
    VoxelUnderwater_RestoreContrast(image, 128);
    unsigned softenedLo = 255, softenedHi = 0, softenedTotal = 0;
    for (unsigned y = 0; y < 128; ++y) for (unsigned x = 0; x < 128; ++x) {
        after += abs((int)image[y * 128 + x] - (int)image[y * 128 + ((x + 1) % 128)]);
        unsigned c = image[y * 128 + x];
        if (c < softenedLo) softenedLo = c;
        if (c > softenedHi) softenedHi = c;
        softenedTotal += c;
    }
    assert(after * 2 < before); /* edges really soften; brightness is not merely reduced */
    assert(softenedHi - softenedLo > 60); /* still visible as moving light */
    assert(abs((int)(softenedTotal / (128 * 128)) - (int)(total / (128 * 128))) < 2);
    memset(image, 77, sizeof(image)); VoxelUnderwater_Soften(image, scratch, 128);
    VoxelUnderwater_RestoreContrast(image, 128);
    for (unsigned i = 0; i < sizeof(image); ++i) assert(image[i] == 77);
    memset(image, 0, sizeof(image));
    for (unsigned y = 0; y < 128; ++y) image[y * 128] = 255;
    VoxelUnderwater_Soften(image, scratch, 128);
    assert(image[1] > 0 && image[127] > 0 && image[1] == image[127]);
    storage[VOXEL_SHAFT_MAX * VOXEL_SHAFT_BUDGET].shade = 1234;
    PrepareWaterShafts(&map);
    assert(sShaftCount > 0 && sShaftCount <= VOXEL_SHAFT_MAX * (36 + 4 * 12));
    assert(sShaftCount % 84 == 0 && flushes == 1 && sShaftUnderwater);
    assert(fabsf(sShaftBrightness - 0.8f) < 0.0001f);
    assert(storage[VOXEL_SHAFT_MAX * VOXEL_SHAFT_BUDGET].shade == 1234);
    for (unsigned i = 0; i < sShaftCount; ++i) {
        assert(storage[i].y >= (int)(2.04f * 512) && storage[i].y < (int)(8.2f * 512));
        assert(storage[i].shade >= 0 && storage[i].shade <= (int)VOXEL_SHADE_SCALE);
    }
    unsigned count = sShaftCount;
    VoxelGpuVertex copy[VOXEL_SHAFT_MAX * VOXEL_SHAFT_BUDGET];
    memcpy(copy, storage, count * sizeof(*storage));
    sShaftCount = 0; PrepareWaterShafts(&map);
    assert(count == sShaftCount && !memcmp(copy, storage, count * sizeof(*storage)));
    /* Coordinates shift on a connected-map crossing; the world pattern stays put. */
    sShaftCount = 0; sCamera.x += 16; sCamera.targetX += 16; sDappleAnchorX -= 16;
    PrepareWaterShafts(&map);
    assert(count == sShaftCount && !memcmp(copy, storage, count * sizeof(*storage)));
    sShaftCount = 0; amount = 0; PrepareWaterShafts(&map); assert(!sShaftCount);
    amount = 1; day.daylight = 0; PrepareWaterShafts(&map); assert(!sShaftCount);
    day.daylight = 0.8f; map.mapGroup = 24; map.mapNum = 60;
    PrepareWaterShafts(&map); assert(!sShaftCount);
    map.mapGroup = 0; map.mapNum = 50; map.indoor = true;
    PrepareWaterShafts(&map); assert(!sShaftCount);
    map.indoor = false; missing = true; PrepareWaterShafts(&map); assert(!sShaftCount);
    puts("PASS underwater light: looping texture, safe maps, bounded shared shafts and crossings");
    return 0;
}
'''
source = prelude + ''.join(function(voxel, sig) for sig in (
    'static float MoteRandom(', 'static float Wrap(', 'static void MoteVertex(',
    'static void PrepareWaterShafts(',
)) + checks
with tempfile.TemporaryDirectory() as tmp:
    path, binary = Path(tmp) / 'test.c', Path(tmp) / 'test'
    path.write_text(source)
    subprocess.run(['gcc', '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
                    '-I', str(ROOT / 'src/voxel'), str(path), '-lm', '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
