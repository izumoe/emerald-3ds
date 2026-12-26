"""Exercise the renderer's real texture selection, fallback and UV motion."""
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
#include <stdlib.h>
#include "voxel_dapple.h"
#include "voxel_shaft_profiles.h"
#define VOXEL_DAPPLE_DIM 128
#define VOXEL_DAPPLE_MIN_FREE (128u * 1024u + VOXEL_DAPPLE_DIM * VOXEL_DAPPLE_DIM)
#define VOXEL_DAPPLE_PERIOD 32.0f
#define VOXEL_DAPPLE_STRETCH 0.70f
#define VOXEL_DAPPLE_DRIFT 0.25f
#define VOXEL_SUN_DX 0.85f
#define VOXEL_SUN_DZ 0.55f
#define GPU_L8 0
#define GPU_LINEAR 0
#define GPU_REPEAT 0
#define CTR_LOG_ERROR 0
#define CTR_LOG_VIDEO 1
#define C3DI_CONTEXT_FLAGS 0x20u
#define C3DI_CONTEXT_TEX 0x118u
#define C3DI_FLAG_TEX(unit) (1u << (23 + (unit)))
typedef struct { void *data; } C3D_Tex;
typedef struct { int mapGroup, mapNum; } VoxelMapInstance;
typedef enum { VOXEL_WEATHER_CLEAR, VOXEL_WEATHER_SUN, VOXEL_WEATHER_SHADE,
               VOXEL_WEATHER_RAIN, VOXEL_WEATHER_UNDERWATER } VoxelWeatherClass;
static VoxelMapInstance world = {24, 11};
static VoxelWeatherClass weather;
static const VoxelMapInstance *VoxelWorld_Instance(int i) { (void)i; return &world; }
static VoxelWeatherClass VoxelWorld_Weather(void) { return weather; }
static C3D_Tex sDappleTex, sForestDappleTex, sCausticTex, sGlitNoiseTex;
static bool sHaveDapple, sHaveForestDapple, sHaveCaustic;
static uint8_t openData[128 * 128], forestData[128 * 128];
static unsigned allocations;
static unsigned freeLinear = VOXEL_DAPPLE_MIN_FREE;
static unsigned linearSpaceFree(void) { return freeLinear; }
static bool failAllocation;
static bool C3D_TexInit(C3D_Tex *t, int w, int h, int fmt) {
    assert(w == 128 && h == 128 && fmt == GPU_L8);
    if (failAllocation) return false;
    t->data = allocations++ == 0 ? openData : forestData;
    return true;
}
static unsigned CtrVideo_Texel(unsigned x, unsigned y, unsigned dim) { return y * dim + x; }
static void C3D_TexSetFilter(C3D_Tex *t, int a, int b) { (void)t; (void)a; (void)b; }
static void C3D_TexSetWrap(C3D_Tex *t, int a, int b) { (void)t; (void)a; (void)b; }
static void C3D_TexFlush(C3D_Tex *t) { (void)t; }
static void CtrLog_Write(int level, const char *text) { (void)level; (void)text; }
static uint8_t __C3D_Context[512] __attribute__((aligned(16)));
static float sDappleDrift, sDappleDriftV, sDappleC, sDappleS, sDappleSu, sDappleSv;
static float sDappleU[3], sDappleV[3];
static double sWeatherSeconds;
static VoxelDappleBreeze sDappleBreeze;
static VoxelDappleSun sDappleSun;
static int sDappleAnchorX, sDappleAnchorZ, sUniDappleU, sUniDappleV = 1;
static float uploaded[2][4];
#define GPU_VERTEX_SHADER 0
#define DRAW_SET_DAPPLE_U 0
#define DRAW_SET_DAPPLE_V 1
static struct { unsigned dapples; } sSetupAsked, sSetupKept;
static unsigned SetUniform(int slot, int id, float x, float y, float z, float w) {
    (void)slot; uploaded[id][0] = x; uploaded[id][1] = y;
    uploaded[id][2] = z; uploaded[id][3] = w;
    return 0;
}
'''
for signature in ('static bool MakeDappleTexture(', 'static void MakeDapple(void)\n{',
                  'static void MakeForestDapple(void)\n{', 'static void DappleFrame(void)\n{',
                  'static C3D_Tex *DappleTexture(', 'static void ReleaseDappleUnit(void)\n{',
                  'static void DappleUniforms('):
    source += function(voxel, signature)
source += r'''
static float wrapDistance(float a, float b, float period) {
    float delta = fmodf(fabsf(a - b), period);
    return fminf(delta, period - delta);
}
static void frame(double time) {
    sWeatherSeconds = time;
    sDappleBreeze = VoxelDapple_Breeze(time);
    DappleFrame();
}
int main(void) {
    MakeForestDapple();
    assert(allocations == 0 && !sHaveForestDapple);
    MakeDapple();
    assert(sHaveDapple && allocations == 1);
    freeLinear = VOXEL_DAPPLE_MIN_FREE - 1;
    MakeForestDapple();
    assert(!sHaveForestDapple && allocations == 1);
    freeLinear = VOXEL_DAPPLE_MIN_FREE;
    failAllocation = true;
    MakeForestDapple();
    assert(!sHaveForestDapple && DappleTexture(&world, VOXEL_WEATHER_SHADE) == &sDappleTex);
    failAllocation = false;
    MakeForestDapple();
    assert(sHaveForestDapple && allocations == 2);
    assert(DappleTexture(&world, VOXEL_WEATHER_SHADE) == &sForestDappleTex);
    assert(DappleTexture(&world, VOXEL_WEATHER_RAIN) == &sForestDappleTex);
    world.mapNum = 4;
    assert(DappleTexture(&world, VOXEL_WEATHER_SUN) == &sDappleTex);
    assert(DappleTexture(NULL, VOXEL_WEATHER_SUN) == &sDappleTex);
    sHaveCaustic = true;
    assert(DappleTexture(&world, VOXEL_WEATHER_UNDERWATER) == &sCausticTex);
    sHaveCaustic = false;
    assert(DappleTexture(&world, VOXEL_WEATHER_UNDERWATER) == &sDappleTex);

    world.mapNum = 11; weather = VOXEL_WEATHER_SHADE; frame(1234.5);
    float u = sDappleDrift, v = sDappleDriftV, scale = sDappleSu;
    weather = VOXEL_WEATHER_RAIN; frame(1234.5);
    assert(u == sDappleDrift && v == sDappleDriftV && scale == sDappleSu);
    frame(1234.5); /* both eyes use the same frame time and UVs */
    assert(u == sDappleDrift && v == sDappleDriftV);
    frame(86399.999); u = sDappleDrift; v = sDappleDriftV;
    frame(0.0);
    assert(wrapDistance(u, sDappleDrift, 18.0f) < 0.002f);
    assert(wrapDistance(v, sDappleDriftV, 18.0f * VOXEL_DAPPLE_STRETCH) < 0.002f);
    world.mapNum = 4; weather = VOXEL_WEATHER_SUN;
    frame(86399.999); u = sDappleDrift; v = sDappleDriftV;
    frame(0.0);
    assert(wrapDistance(u, sDappleDrift, 32.0f) < 0.002f);
    assert(wrapDistance(v, sDappleDriftV, 32.0f * VOXEL_DAPPLE_STRETCH) < 0.002f);
    frame(1234.5); u = sDappleDrift; v = sDappleDriftV;
    weather = VOXEL_WEATHER_RAIN; frame(1234.5);
    assert(u == sDappleDrift && v == sDappleDriftV);

    /* Check the actual texture coordinates over every repeat, not merely
     * the numeric drift: the across axis has a shorter stretched period. */
    for (unsigned profile = 0; profile < 2; ++profile) {
        world.mapNum = profile ? 11 : 4;
        weather = VOXEL_WEATHER_SUN;
        float period = profile ? 18.0f : 32.0f;
        frame(0.0); u = sDappleDrift; v = sDappleDriftV;
        for (unsigned step = 1; step <= 2000; ++step) {
            frame(step * 0.25);
            assert(wrapDistance(u, sDappleDrift, period) < 0.12f);
            assert(wrapDistance(v, sDappleDriftV, period * VOXEL_DAPPLE_STRETCH) < 0.04f);
            u = sDappleDrift; v = sDappleDriftV;
        }
    }

    weather = VOXEL_WEATHER_UNDERWATER; sHaveCaustic = true; frame(1234.5);
    assert(fabs(sDappleDrift - fmod(1234.5 * 0.35, 9.0)) < 0.0001);
    assert(fabs(sDappleDriftV - fmod(1234.5 * 0.10, 9.0)) < 0.0001);
    sHaveCaustic = false; frame(1234.5);
    assert(fabs(sDappleDrift - fmod(1234.5 * 0.25, 24.0)) < 0.0001);
    assert(sDappleDriftV == 0.0f);

    /* Exercise the actual projection and uploaded UVs through a clock step.
     * Freezing drift isolates the sun change from the normal moving breeze. */
    weather = VOXEL_WEATHER_SUN; world.mapNum = 4;
    VoxelDapple_SunStep(&sDappleSun, -0.7f, 0.45f, 11, 2, 17, 0, false);
    frame(1234.5); DappleUniforms(11, 17, 2);
    u = uploaded[0][3]; v = uploaded[1][3];
    for (unsigned i = 1; i < 600; ++i) {
        VoxelDapple_SunStep(&sDappleSun, 0.7f, 0.5f, 11, 2, 17, i / 60.0, false);
        frame(1234.5); DappleUniforms(11, 17, 2);
        assert(wrapDistance(u, uploaded[0][3], 1.0f) < 0.0001f);
        assert(wrapDistance(v, uploaded[1][3], 1.0f) < 0.0001f);
    }
    sDappleSun.active = false;

    C3D_Tex **bound = (C3D_Tex **)(void *)(__C3D_Context + C3DI_CONTEXT_TEX);
    uint32_t *flags = (uint32_t *)(void *)(__C3D_Context + C3DI_CONTEXT_FLAGS);
    C3D_Tex *textures[] = {&sDappleTex, &sForestDappleTex, &sCausticTex};
    for (unsigned i = 0; i < 3; ++i) {
        *flags = 0; bound[1] = textures[i];
        ReleaseDappleUnit();
        assert(bound[1] == NULL && (*flags & C3DI_FLAG_TEX(1)));
    }
    puts("PASS sunlight runtime: optional-memory fallback, weather, stereo, wrapping and texture release");
    return 0;
}
'''
with tempfile.TemporaryDirectory() as tmp:
    src = Path(tmp) / 'test.c'
    binary = Path(tmp) / 'test'
    src.write_text(source)
    subprocess.run(['gcc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                    '-I', str(ROOT / 'src/voxel'), str(src), '-lm', '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
