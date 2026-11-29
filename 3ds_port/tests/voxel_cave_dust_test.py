"""Exercise real mote generation, anchoring and stereo buffer ownership."""
from pathlib import Path
import subprocess
import tempfile

from voxel_runtime_test import function

ROOT = Path(__file__).resolve().parents[1]
voxel = (ROOT / "src/voxel/ctr_voxel.c").read_text(encoding="utf-8-sig")
video = (ROOT / "src/3ds_video.c").read_text()
source = r'''
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define VOXEL_MOTES 32
#define VOXEL_MOTE_VERTICES 12
#define VOXEL_MOTE_HALF_X 11.0f
#define VOXEL_MOTE_HALF_Z 9.0f
#define VOXEL_MOTE_LOW 0.3f
#define VOXEL_MOTE_HIGH 2.6f
#define VOXEL_MOTE_SIZE 0.10f
#define VOXEL_MOTE_WIND 0.35f
#define VOXEL_MOTE_COLOUR 0xFFD8F4FFu
#define VOXEL_SHADE_SCALE 16384.0f
#define SYSCLOCK_ARM11 1000.0
#define GPU_CONSTANT 0
#define GPU_PRIMARY_COLOR 0
#define GPU_REPLACE 0
#define GPU_MODULATE 0
#define GPU_TEVOP_A_SRC_R 0
#define GPU_TEVOP_A_SRC_ALPHA 0
#define GPU_TEVSCALE_2 0
#define GPU_ALWAYS 0
#define GPU_GREATER 0
#define GPU_WRITE_COLOR 0
#define GPU_WRITE_ALL 0
#define GPU_BLEND_ADD 0
#define GPU_SRC_ALPHA 0
#define GPU_ONE 0
#define GPU_ZERO 0
#define GPU_ONE_MINUS_SRC_ALPHA 0
#define GPU_TRIANGLES 0
#define C3D_RGB 0
#define C3D_Alpha 0
typedef struct { float u, v; int16_t x, y, z, shade; } VoxelGpuVertex;
typedef struct { float x, y, z; } Vec;
typedef struct { Vec r[4]; } C3D_Mtx;
typedef struct { float motes; } VoxelLight;
typedef int C3D_TexEnv;
static VoxelGpuVertex buffer[VOXEL_MOTES * VOXEL_MOTE_VERTICES], *sMotes = buffer;
static struct { float targetX, targetY, targetZ; } sCamera;
static int sDappleAnchorX, sDappleAnchorZ;
static float sunX = 0.85f, sunZ = 0.55f;
#define VOXEL_SUN_DX sunX
#define VOXEL_SUN_DZ sunZ
static uint32_t sFrame = 1, sMotesBuiltFrame;
static bool sMotesBuilt;
static unsigned flushes, draws;
static uint64_t svcGetSystemTick(void) { return 123450; }
static void GSPGPU_FlushDataCache(void *v, unsigned n) {
    assert(v == buffer && n == sizeof(buffer)); ++flushes;
}
static void SetModelView(const C3D_Mtx *m, int x, int z) { (void)m; (void)x; (void)z; }
static void SetGrade(const VoxelLight *l) { (void)l; }
static C3D_TexEnv *C3D_GetTexEnv(int n) { static C3D_TexEnv e; (void)n; return &e; }
static void C3D_TexEnvInit(C3D_TexEnv *e) { (void)e; }
static void C3D_TexEnvSrc(C3D_TexEnv *e, int a, int b, int c, int d) { (void)e;(void)a;(void)b;(void)c;(void)d; }
static void C3D_TexEnvFunc(C3D_TexEnv *e, int a, int b) { (void)e;(void)a;(void)b; }
static void C3D_TexEnvOpAlpha(C3D_TexEnv *e, int a, int b, int c) { (void)e;(void)a;(void)b;(void)c; }
static void C3D_TexEnvScale(C3D_TexEnv *e, int a, int b) { (void)e;(void)a;(void)b; }
static void C3D_TexEnvColor(C3D_TexEnv *e, uint32_t c) { (void)e;(void)c; }
static void FadeFor(bool b) { (void)b; }
static void C3D_AlphaTest(bool b, int a, int c) { (void)b;(void)a;(void)c; }
static void C3D_DepthTest(bool b, int a, int c) { (void)b;(void)a;(void)c; }
static void C3D_AlphaBlend(int a,int b,int c,int d,int e,int f) { (void)a;(void)b;(void)c;(void)d;(void)e;(void)f; }
static void BindVertices(VoxelGpuVertex *v) { assert(v == buffer); }
static void C3D_DrawArrays(int a, int b, int n) {
    (void)a; (void)b; assert(n == VOXEL_MOTES * VOXEL_MOTE_VERTICES); ++draws;
}
'''
for signature in ("static float MoteRandom(", "static float Wrap(",
                  "static void MoteVertex(", "static void DrawMotes("):
    source += function(voxel, signature)
source += r'''
static struct { bool on; } sFieldLight;
static bool sTransitionCompose, sStage, sBattle, sCentred;
'''
source += function(video, "static bool FieldLightShown(void)\n{")
source += function(video, "bool CtrVideo_FieldLightVisible(void)\n{")
source += r'''
int main(void) {
    C3D_Mtx view = {0}; VoxelLight light = {.motes = 0.28f}, unlit = {0};
    view.r[0].x = 1.0f; view.r[1].y = 1.0f;
    sCamera.targetX = 100.2f; sCamera.targetY = 2.0f; sCamera.targetZ = 75.3f;
    DrawMotes(&view, &light, &unlit, true);
    assert(flushes == 1 && draws == 1);
    VoxelGpuVertex first[VOXEL_MOTES * VOXEL_MOTE_VERTICES];
    memcpy(first, buffer, sizeof(first));
    for (unsigned i = 0; i < VOXEL_MOTES; ++i) {
        VoxelGpuVertex *v = &buffer[i * VOXEL_MOTE_VERTICES];
        assert(v->x >= -6 * 512 && v->x <= 6 * 512);
        assert(v->z >= -5 * 512 && v->z <= 5 * 512);
        assert(v->y > 2 * 512 && v->y < 4 * 512);
        assert(v->shade >= 0 && v->shade <= (int)VOXEL_SHADE_SCALE);
        assert(v[2].x - v[0].x >= 29 && v[2].x - v[0].x <= 31);
    }
    DrawMotes(&view, &light, &unlit, true); /* second stereo eye */
    assert(flushes == 1 && draws == 2 && memcmp(first, buffer, sizeof(first)) == 0);
    ++sFrame; sCamera.targetX += 1.0f;
    DrawMotes(&view, &light, &unlit, true);
    assert(flushes == 2);
    for (unsigned i = 0; i < VOXEL_MOTES; ++i) {
        int dx = buffer[i * VOXEL_MOTE_VERTICES].x + 512 - first[i * VOXEL_MOTE_VERTICES].x;
        /* Conversion to signed 1/512-tile coordinates can round by a unit
         * when the origin moves across zero. */
        assert(abs(dx) <= 1 || abs(dx - 12 * 512) <= 1 || abs(dx + 12 * 512) <= 1);
    }
    ++sFrame; sunX = sunZ = 0; /* no invalid coordinates when there is no sun vector */
    DrawMotes(&view, &light, &unlit, true);
    for (unsigned i = 0; i < VOXEL_MOTES; ++i)
        assert(buffer[i * VOXEL_MOTE_VERTICES].x >= -6 * 512 && buffer[i * VOXEL_MOTE_VERTICES].x <= 6 * 512);
    assert(!CtrVideo_FieldLightVisible());
    sFieldLight.on = true; assert(CtrVideo_FieldLightVisible());
    sTransitionCompose = true; assert(!CtrVideo_FieldLightVisible()); sTransitionCompose = false;
    sStage = true; assert(!CtrVideo_FieldLightVisible()); sStage = false;
    sBattle = true; assert(!CtrVideo_FieldLightVisible()); sBattle = false;
    sCentred = true; assert(!CtrVideo_FieldLightVisible());
    puts("PASS cave dust: bounded world motes, stereo reuse, zero sun and field visibility");
    return 0;
}
'''
with tempfile.TemporaryDirectory() as tmp:
    src, binary = Path(tmp) / "test.c", Path(tmp) / "test"
    src.write_text(source)
    subprocess.run(["gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                    str(src), "-lm", "-o", str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
