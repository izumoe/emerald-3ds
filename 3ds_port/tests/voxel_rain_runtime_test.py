"""Exercise the actual splash preparation against fake world and terrain data."""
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
#include "voxel_rain.h"
#define VOXEL_RAIN_IMPACTS_MAX 40u
#define VOXEL_RAIN_IMPACT_VERTICES 36u
#define VOXEL_SHADE_SCALE 16384.0f
#define VOXEL_TREE_GRASS 5
#define SYSCLOCK_ARM11 1000.0
typedef struct { float u, v; int16_t x, y, z, shade; } VoxelGpuVertex;
typedef struct { bool indoor; const void *secondaryTileset; } VoxelMapInstance;
typedef enum { VOXEL_SHAPE_FLAT, VOXEL_SHAPE_DECAL, VOXEL_SHAPE_WATER, VOXEL_SHAPE_SIGN } VoxelVisualShape;
enum { VOXEL_WEATHER_CLEAR, VOXEL_WEATHER_RAIN };
static VoxelGpuVertex storage[VOXEL_RAIN_IMPACTS_MAX * VOXEL_RAIN_IMPACT_VERTICES + 1];
static VoxelGpuVertex *sGroundWeather = storage;
static unsigned sGroundWeatherVertices;
static int sGroundWeatherOriginX, sGroundWeatherOriginZ, sDappleAnchorX, sDappleAnchorZ;
static struct { float x, z, targetX, targetZ; } sCamera = {2, 4, 0, 0};
static struct { bool on; } sBattle;
static bool sHaveWeatherProgram = true;
static char streak;
static void *sStreaks = &streak;
static VoxelMapInstance map;
static bool missing, blocked, slope, structure, reflective = true, trees;
static VoxelVisualShape shape = VOXEL_SHAPE_FLAT;
static int weather = VOXEL_WEATHER_RAIN, flushes;
static float amount = 0.5f;
static int16_t slopeCell[25];
static const VoxelMapInstance *VoxelWorld_Instance(int n) { (void)n; return missing ? NULL : &map; }
static const VoxelMapInstance *VoxelWorld_GetInstanceAt(int x, int z) { (void)x; (void)z; return missing ? NULL : &map; }
static int VoxelWorld_Weather(void) { return weather; }
static float VoxelWorld_WeatherAmount(void) { return amount; }
static const int16_t *VoxelRelief_Cell(const VoxelMapInstance *i, int x, int z) { (void)i;(void)x;(void)z;return slope ? slopeCell : NULL; }
static bool VoxelRelief_IsSlope(const int16_t *p) { return p != NULL; }
static VoxelVisualShape VoxelWorld_ClassifyTile(int x, int z) { (void)x;(void)z;return shape; }
static bool VoxelWorld_IsVisibleReflectiveSurface(int x, int z) { (void)x;(void)z;return reflective; }
static unsigned VoxelWorld_GetCollision(int x, int z) { (void)x;(void)z;return blocked; }
static bool VoxelBuildings_CellAt(const VoxelMapInstance *i, int x, int z, int *g, float *t) { (void)i;(void)x;(void)z;(void)g;(void)t;return structure; }
static int VoxelWorld_GetMetatileId(int x, int z) { (void)x;(void)z;return 1; }
static bool VoxelWorld_UsesTreeSprites(const VoxelMapInstance *i) { (void)i;return trees; }
static int VoxelTree_Part(const void *s, int m) { (void)s;(void)m;return 1; }
static float VoxelRelief_LiftAt(float x, float z) { (void)x;(void)z;return 2.0f; }
static float VoxelRelief_ShiftAt(float x, float z) { (void)x;(void)z;return 0.5f; }
static uint64_t svcGetSystemTick(void) { return 125; }
static void GSPGPU_FlushDataCache(const void *p, unsigned n) { assert(p == storage && n <= sizeof(storage)); ++flushes; }
'''
checks = r'''
int main(void) {
    storage[VOXEL_RAIN_IMPACTS_MAX * VOXEL_RAIN_IMPACT_VERTICES].shade = 1234;
    PrepareRainImpacts();
    assert(sGroundWeatherVertices > 0 && sGroundWeatherVertices <= VOXEL_RAIN_IMPACTS_MAX * VOXEL_RAIN_IMPACT_VERTICES);
    assert(sGroundWeatherVertices % 6 == 0 && flushes == 1);
    assert(storage[VOXEL_RAIN_IMPACTS_MAX * VOXEL_RAIN_IMPACT_VERTICES].shade == 1234);
    for (unsigned i = 0; i < sGroundWeatherVertices; ++i) {
        assert(storage[i].y >= (int)(2.03f * 512) && storage[i].y < (int)(2.9f * 512));
        assert(storage[i].shade >= 0 && storage[i].shade <= (int)VOXEL_SHADE_SCALE);
    }
    unsigned count = sGroundWeatherVertices;
    VoxelGpuVertex copy[VOXEL_RAIN_IMPACTS_MAX * VOXEL_RAIN_IMPACT_VERTICES];
    memcpy(copy, storage, count * sizeof(*storage));
    PrepareRainImpacts();
    assert(count == sGroundWeatherVertices && !memcmp(copy, storage, count * sizeof(*storage)));
    weather = VOXEL_WEATHER_CLEAR; PrepareRainImpacts(); assert(sGroundWeatherVertices == 0);
    weather = VOXEL_WEATHER_RAIN; amount = 0; PrepareRainImpacts(); assert(sGroundWeatherVertices == 0);
    amount = 0.5f; map.indoor = true; PrepareRainImpacts(); assert(sGroundWeatherVertices == 0);
    map.indoor = false; sBattle.on = true; PrepareRainImpacts(); assert(sGroundWeatherVertices == 0);
    sBattle.on = false; sHaveWeatherProgram = false; PrepareRainImpacts(); assert(sGroundWeatherVertices == 0);
    sHaveWeatherProgram = true; sStreaks = NULL; PrepareRainImpacts(); assert(sGroundWeatherVertices == 0);
    sStreaks = &streak; missing = true; PrepareRainImpacts(); assert(sGroundWeatherVertices == 0);
    missing = false; blocked = true; PrepareRainImpacts(); assert(sGroundWeatherVertices == 0);
    blocked = false; slope = true; PrepareRainImpacts(); assert(sGroundWeatherVertices == 0);
    slope = false; structure = true; PrepareRainImpacts(); assert(sGroundWeatherVertices == 0);
    structure = false; trees = true; PrepareRainImpacts(); assert(sGroundWeatherVertices == 0);
    trees = false; shape = VOXEL_SHAPE_WATER; reflective = false; PrepareRainImpacts(); assert(sGroundWeatherVertices == 0);
    reflective = true; blocked = true; PrepareRainImpacts(); assert(sGroundWeatherVertices > 0);
    puts("PASS rain impacts: bounded shared geometry, terrain, weather and fallback");
    return 0;
}
'''
source = prelude + function(voxel, 'static void MoteVertex(') \
                 + function(voxel, 'static void GroundWeatherQuad(') \
                 + function(voxel, 'static void PrepareRainImpacts(void)\n{') + checks
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / 'test.c'
    path.write_text(source)
    binary = Path(tmp) / 'test'
    subprocess.run(['gcc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
                    '-I', str(ROOT / 'src/voxel'), str(path), '-lm', '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
