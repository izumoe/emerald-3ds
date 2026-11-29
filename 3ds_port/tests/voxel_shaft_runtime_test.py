"""Exercise the renderer's actual shaft preparation with a bounded host buffer."""
from pathlib import Path
import subprocess
import tempfile

from voxel_runtime_test import function

ROOT = Path(__file__).resolve().parents[1]
voxel = (ROOT / 'src/voxel/ctr_voxel.c').read_text()
source = r'''
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include "voxel_dapple.h"
#include "voxel_shaft_motion.h"
#define VOXEL_SHAFT_MAX 14
#define VOXEL_SHAFT_DUST 8
#define VOXEL_SHAFT_DUST_VERTICES 12
#define VOXEL_SHAFT_BUDGET (36 + VOXEL_SHAFT_DUST * VOXEL_SHAFT_DUST_VERTICES)
#define SYSCLOCK_ARM11 1000
#define CTR_LOG_VIDEO 0
typedef struct { float x, y, z, strength; } VoxelGpuVertex;
static VoxelGpuVertex buffer[VOXEL_SHAFT_MAX * VOXEL_SHAFT_BUDGET + 1], *sShafts = buffer;
static unsigned sShaftCount;
static int sShaftOriginX, sShaftOriginZ;
static float sShaftBrightness, sSwoop, sDroughtBlend;
static bool sShaftUnderwater;
static VoxelShaftWeather sShaftWeather;
static VoxelDappleSun sDappleSun = {.active = true, .dx = 0.85f, .dz = 0.55f};
static struct { bool on; } sBattle;
static struct { float x, z, targetX, targetZ; } sCamera = {8, 76, 8, 66};
static VoxelMapInstance world = {.mapGroup = 0, .mapNum = 34};
static VoxelWeatherClass weather = VOXEL_WEATHER_SUN;
static float weatherAmount, fog, reliefShift;
static bool outdoor = true, enabled = true, waterPrepared;
static uint64_t tick = 10000;
static struct { float daylight; } light = {1};
const VoxelMapInstance *VoxelWorld_Instance(unsigned i) { return i ? NULL : &world; }
VoxelWeatherClass VoxelWorld_Weather(void) { return weather; }
float VoxelWorld_WeatherAmount(void) { return weatherAmount; }
float VoxelWorld_FogDensity(void) { return fog; }
static bool CtrGame_IsOutdoor(void) { return outdoor; }
static const void *unused;
static const typeof(light) *CtrDayNight_Get(void) { (void)unused; return &light; }
static uint64_t svcGetSystemTick(void) { return tick; }
static int CtrSettings_GetInt(const char *s, int d) { (void)s; (void)d; return enabled; }
static void PrepareWaterShafts(const VoxelMapInstance *i) { (void)i; waterPrepared = true; }
static float VoxelRelief_LiftAt(float x, float z) { (void)x; (void)z; return 0; }
static float VoxelRelief_ShiftAt(float x, float z) { (void)x; (void)z; return reliefShift; }
static float MoteRandom(unsigned seed, unsigned field) { (void)seed; (void)field; return 0.5f; }
static float Wrap(float v, float p) { return fmodf(v, p); }
static void MoteVertex(VoxelGpuVertex *v, float x, float y, float z, float strength) {
    assert(v >= buffer && v < buffer + VOXEL_SHAFT_MAX * VOXEL_SHAFT_BUDGET);
    assert(fabsf(x) < 64 && fabsf(z) < 64); /* 16-bit 1/512-tile vertex format */
    *v = (VoxelGpuVertex){x, y, z, strength};
}
static void GSPGPU_FlushDataCache(void *data, size_t bytes) {
    assert(data == buffer && bytes <= VOXEL_SHAFT_MAX * VOXEL_SHAFT_BUDGET * sizeof(*buffer));
}
static void CtrLog_Write(int level, const char *msg, ...) { (void)level; (void)msg; }
'''
source += function(voxel, 'static void PrepareShafts(void)\n{')
source += r'''
int main(void) {
    PrepareShafts();
    assert(sShaftCount > 0 && sShaftCount <= VOXEL_SHAFT_MAX * VOXEL_SHAFT_BUDGET);
    assert(fabsf(sShaftBrightness - 1.9f) < 0.0001f);
    sDappleSun.dx = -1.2f; PrepareShafts();
    float foot = buffer[0].x, morningTop = buffer[26].x;
    sDappleSun.dx = 1.2f; PrepareShafts();
    assert(fabsf(foot - buffer[0].x) < 0.0001f && morningTop > buffer[26].x + 2.0f);
    float worldFootX = buffer[0].x + sShaftOriginX;
    float worldFootZ = buffer[0].z + sShaftOriginZ;
    sCamera.targetX += 1; sCamera.x += 1; sCamera.targetZ += 1; sCamera.z += 1;
    PrepareShafts();
    assert(fabsf(worldFootX - (buffer[0].x + sShaftOriginX)) < 0.0001f);
    assert(fabsf(worldFootZ - (buffer[0].z + sShaftOriginZ)) < 0.0001f);

    /* A long map and a rebased connected-map origin must remain representable
     * in the packed GPU vertex format, even near Route 119's south end. */
    world.originX = 200; world.originY = -200;
    sCamera.targetX = 223; sCamera.targetZ = -81; sCamera.x = 223; sCamera.z = -71;
    PrepareShafts();
    assert(sShaftCount > 0 && sShaftOriginX == 223 && sShaftOriginZ == -81);
    reliefShift = 90; PrepareShafts();
    assert(sShaftCount == 0); /* never wrap an unusually stretched map */
    reliefShift = 0;
    world.originX = world.originY = 0;
    sCamera.targetX = 8; sCamera.targetZ = 66; sCamera.x = 8; sCamera.z = 76;

    weather = VOXEL_WEATHER_RAIN; weatherAmount = 0.5f; tick += 16;
    PrepareShafts();
    assert(sShaftBrightness < 1.9f && sShaftBrightness > 1.8f);
    for (unsigned i = 0; i < 240; ++i) { tick += 16; PrepareShafts(); }
    assert(sShaftBrightness < 0.04f);
    weather = VOXEL_WEATHER_SUN; tick += 16; PrepareShafts();
    assert(sShaftBrightness > 0 && sShaftBrightness < 0.1f);

    world.mapNum = 0; PrepareShafts();
    assert(sShaftCount == 0 && !sShaftWeather.ready);
    world.mapGroup = 24; world.mapNum = 11; weather = VOXEL_WEATHER_SHADE;
    sCamera.targetX = 18; sCamera.targetZ = 27; sCamera.x = 18; sCamera.z = 37;
    PrepareShafts();
    assert(sShaftCount > 0 && fabsf(sShaftBrightness - 2.5f) < 0.0001f);
    light.daylight = 0; PrepareShafts();
    assert(sShaftCount == 0); /* no outdoor rays at night */
    light.daylight = 1;
    world.mapNum = 4; outdoor = false; weather = VOXEL_WEATHER_RAIN; weatherAmount = 1;
    sCamera.targetX = 10; sCamera.targetZ = 6; sCamera.x = 10; sCamera.z = 16;
    PrepareShafts();
    assert(sShaftCount > 0 && fabsf(sShaftBrightness - 1.0f) < 0.0001f);
    weather = VOXEL_WEATHER_UNDERWATER; PrepareShafts();
    assert(waterPrepared && !sShaftWeather.ready);
    enabled = false; waterPrepared = false; PrepareShafts();
    assert(!waterPrepared && sShaftCount == 0);
    puts("PASS shaft runtime: bounded buffers, sun direction, weather fade, caves and water");
    return 0;
}
'''
with tempfile.TemporaryDirectory() as tmp:
    src, binary = Path(tmp) / 'test.c', Path(tmp) / 'test'
    src.write_text(source)
    subprocess.run(['gcc', '-std=gnu11', '-O2', '-Wall', '-Wextra', '-Werror',
                    '-I', str(ROOT / 'src/voxel'), str(src), '-lm', '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
