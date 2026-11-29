"""Check actual flake contacts against the weather shader and safe terrain."""
from pathlib import Path
import re
import subprocess
import tempfile

from voxel_runtime_test import function

ROOT = Path(__file__).resolve().parents[1]
voxel = (ROOT / 'src/voxel/ctr_voxel.c').read_text()
names = ('VOXEL_FLAKES', 'VOXEL_FLAKE_VERTICES', 'VOXEL_WEATHER_GROUPS',
         'VOXEL_WEATHER_SOUTH', 'VOXEL_WEATHER_EDGE', 'VOXEL_WEATHER_EDGE_ALONG',
         'VOXEL_WEATHER_TOP', 'VOXEL_ASH_LENS', 'VOXEL_ASH_LENS_RAMP',
         'VOXEL_RAIN_IMPACTS_MAX', 'VOXEL_RAIN_IMPACT_VERTICES')
defines = []
for name in names:
    match = re.search(r'^#define ' + name + r'\s+\S+', voxel, re.MULTILINE)
    assert match, name
    defines.append(match.group())
kind = re.search(r'static const WeatherKind sAshKind = \{.*?\n\};', voxel, re.DOTALL)
assert kind
prelude = r'''
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "voxel_weather_profiles.h"
@DEFINES@
#define VOXEL_SHADE_SCALE 16384.0f
#define VOXEL_TREE_GRASS 5
typedef struct { float u, v; int16_t x, y, z, shade; } VoxelGpuVertex;
typedef struct { int8_t across, along, pad[2]; int16_t x, y, z, alpha; } WeatherVertex;
typedef struct { float velocity[3], width, length, alpha; } WeatherGroup;
typedef struct { float box[3], low; uint32_t colour; float alpha; WeatherGroup groups[VOXEL_WEATHER_GROUPS]; } WeatherKind;
typedef struct { bool indoor; const void *secondaryTileset; } VoxelMapInstance;
typedef enum { VOXEL_SHAPE_FLAT, VOXEL_SHAPE_DECAL, VOXEL_SHAPE_WATER } VoxelVisualShape;
enum { VOXEL_WEATHER_CLEAR, VOXEL_WEATHER_ASH };
@KIND@
static WeatherVertex flakes[VOXEL_FLAKES * VOXEL_FLAKE_VERTICES], *sFlakes = flakes;
static VoxelGpuVertex storage[VOXEL_RAIN_IMPACTS_MAX * VOXEL_RAIN_IMPACT_VERTICES + 1];
static VoxelGpuVertex *sGroundWeather = storage;
static unsigned sGroundWeatherVertices;
static int sGroundWeatherOriginX, sGroundWeatherOriginZ;
static double sWeatherSeconds;
static struct { float x, y, z, targetX, targetY, targetZ, ground; } sCamera = {0, 8, 20, 0, 0, 0, 0};
static struct { bool on; } sBattle;
static bool sHaveWeatherProgram = true;
static VoxelMapInstance map;
static bool missing, blocked, slope, structure, trees;
static VoxelVisualShape shape = VOXEL_SHAPE_FLAT;
static int weather = VOXEL_WEATHER_ASH, flushes;
static float amount = 1, ground, shift = 0.5f;
static int16_t slopeCell[25];
static const VoxelMapInstance *VoxelWorld_Instance(int n) { (void)n; return missing ? NULL : &map; }
static const VoxelMapInstance *VoxelWorld_GetInstanceAt(int x, int z) { (void)x; (void)z; return missing ? NULL : &map; }
static int VoxelWorld_Weather(void) { return weather; }
static float VoxelWorld_WeatherAmount(void) { return amount; }
static const int16_t *VoxelRelief_Cell(const VoxelMapInstance *i, int x, int z) { (void)i; (void)x; (void)z; return slope ? slopeCell : NULL; }
static bool VoxelRelief_IsSlope(const int16_t *p) { return p != NULL; }
static float VoxelRelief_LiftAt(float x, float z) { (void)x; (void)z; return ground; }
static float VoxelRelief_ShiftAt(float x, float z) { (void)x; (void)z; return shift; }
static int VoxelWorld_GetCollision(int x, int z) { (void)x; (void)z; return blocked; }
static VoxelVisualShape VoxelWorld_ClassifyTile(int x, int z) { (void)x; (void)z; return shape; }
static bool VoxelBuildings_CellAt(const VoxelMapInstance *i, int x, int z, int *g, float *t) { (void)i; (void)x; (void)z; (void)g; (void)t; return structure; }
static int VoxelWorld_GetMetatileId(int x, int z) { (void)x; (void)z; return 1; }
static bool VoxelWorld_UsesTreeSprites(const VoxelMapInstance *i) { (void)i; return trees; }
static int VoxelTree_Part(const void *s, int m) { (void)s; (void)m; return 1; }
static void GSPGPU_FlushDataCache(const void *p, unsigned n) { assert(p == storage && n <= sizeof(storage)); ++flushes; }
'''.replace('@DEFINES@', '\n'.join(defines)).replace('@KIND@', kind.group())
checks = r'''
int main(void) {
    for (unsigned i = 0; i < VOXEL_FLAKES; ++i) {
        flakes[i * VOXEL_FLAKE_VERTICES].x = 0;
        flakes[i * VOXEL_FLAKE_VERTICES].y = 32358; /* 0.1 below the ground now */
        flakes[i * VOXEL_FLAKE_VERTICES].z = 5833;
        flakes[i * VOXEL_FLAKE_VERTICES].alpha = 16384;
    }
    storage[VOXEL_RAIN_IMPACTS_MAX * VOXEL_RAIN_IMPACT_VERTICES].shade = 1234;
    PrepareAshContacts();
    assert(sGroundWeatherVertices > 0 && sGroundWeatherVertices <= VOXEL_RAIN_IMPACTS_MAX * 6);
    assert(sGroundWeatherVertices % 6 == 0 && flushes == 1);
    assert(storage[VOXEL_RAIN_IMPACTS_MAX * VOXEL_RAIN_IMPACT_VERTICES].shade == 1234);
    for (unsigned i = 0; i < sGroundWeatherVertices; ++i) {
        assert(storage[i].y == (int)(0.04f * 512));
        assert(storage[i].shade >= 0 && storage[i].shade <= (int)VOXEL_SHADE_SCALE);
    }
    /* The first mark is centred where the very same flake crossed the floor. */
    float corner[3] = {sCamera.targetX - sAshKind.box[0] * 0.5f, sCamera.ground + sAshKind.low,
                       sCamera.z - VOXEL_WEATHER_SOUTH - sAshKind.box[2]};
    float offset[3], pos[3], contact[3];
    AshOffsets(&sAshKind.groups[0], 0, corner, sWeatherSeconds, offset);
    AshPosition(&flakes[0], corner, offset, pos);
    float age = (ground - pos[1]) / -sAshKind.groups[0].velocity[1];
    AshOffsets(&sAshKind.groups[0], 0, corner, sWeatherSeconds - age, offset);
    AshPosition(&flakes[0], corner, offset, contact);
    float cx = 0, cz = 0;
    for (unsigned i = 0; i < 6; ++i) { cx += storage[i].x / 512.0f; cz += storage[i].z / 512.0f; }
    assert(fabsf(cx / 6 - contact[0]) < 0.01f);
    assert(fabsf(cz / 6 - contact[2]) < 0.01f);
    assert(fabsf(contact[1] - ground) < 0.01f);
    unsigned count = sGroundWeatherVertices;
    VoxelGpuVertex copy[VOXEL_RAIN_IMPACTS_MAX * 6];
    memcpy(copy, storage, count * sizeof(*storage));
    PrepareAshContacts();
    assert(count == sGroundWeatherVertices && !memcmp(copy, storage, count * sizeof(*storage)));
    weather = VOXEL_WEATHER_CLEAR; PrepareAshContacts(); assert(sGroundWeatherVertices == 0);
    weather = VOXEL_WEATHER_ASH; amount = 0; PrepareAshContacts(); assert(sGroundWeatherVertices == 0);
    amount = 1; map.indoor = true; PrepareAshContacts(); assert(sGroundWeatherVertices == 0);
    map.indoor = false; sBattle.on = true; PrepareAshContacts(); assert(sGroundWeatherVertices == 0);
    sBattle.on = false; sHaveWeatherProgram = false; PrepareAshContacts(); assert(sGroundWeatherVertices == 0);
    sHaveWeatherProgram = true; sFlakes = NULL; PrepareAshContacts(); assert(sGroundWeatherVertices == 0);
    sFlakes = flakes; missing = true; PrepareAshContacts(); assert(sGroundWeatherVertices == 0);
    missing = false; blocked = true; PrepareAshContacts(); assert(sGroundWeatherVertices == 0);
    blocked = false; slope = true; PrepareAshContacts(); assert(sGroundWeatherVertices == 0);
    slope = false; structure = true; PrepareAshContacts(); assert(sGroundWeatherVertices == 0);
    structure = false; trees = true; PrepareAshContacts(); assert(sGroundWeatherVertices == 0);
    trees = false; shape = VOXEL_SHAPE_WATER; PrepareAshContacts(); assert(sGroundWeatherVertices == 0);
    shape = VOXEL_SHAPE_FLAT; ground = 5; PrepareAshContacts(); assert(sGroundWeatherVertices == 0);
    ground = 0; sGroundWeather = NULL; PrepareAshContacts(); assert(sGroundWeatherVertices == 0);
    puts("PASS ash contacts: same flakes, ground height, boundaries, stereo timing and fallback");
    return 0;
}
'''
source = prelude + ''.join(function(voxel, sig) for sig in (
    'static void MoteVertex(', 'static void GroundWeatherQuad(', 'static float Normalise3(',
    'static float WeatherOffset(', 'static void AshOffsets(', 'static float AshPosition(',
    'static bool AshSurface(', 'static void PrepareAshContacts(void)\n{',
)) + checks
draw = function(voxel, 'static void DrawWeather(')
assert 'double seconds = sWeatherSeconds;' in draw
with tempfile.TemporaryDirectory() as tmp:
    path, binary = Path(tmp) / 'test.c', Path(tmp) / 'test'
    path.write_text(source)
    subprocess.run(['gcc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
                    '-I', str(ROOT / 'src/voxel'), str(path), '-lm', '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
