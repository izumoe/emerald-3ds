"""Check the real texture generator, including allocation failure paths."""
from pathlib import Path
import subprocess
import tempfile

from voxel_runtime_test import function

ROOT = Path(__file__).resolve().parents[1]
from video_text import read_video
video = read_video()
source = r'''
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include "voxel_flashlight.h"
#define FLASH_LIGHT_DIM 64
#define FLASH_LIGHT_QUAD VOXEL_FLASH_QUAD
#define GPU_RGBA8 0
#define GPU_A8 1
#define GPU_LINEAR 0
#define GPU_CLAMP_TO_EDGE 0
#define CTR_LOG_VIDEO 0
typedef struct { void *data; } C3D_Tex;
static C3D_Tex sFlashDarkTex, sFlashPoolTex;
static bool sFlashTexTried, sFlashTexReady;
static uint8_t sFlashLanternDark[64 * 64], sFlashLanternPool[64 * 64];
static int sFlashMaskDirection = -1, sFlashMaskMix = -1;
static uint32_t sFlashMaskFrame;
static bool sFlashMaskFrameValid;
static struct { uint32_t frames; } sStats;
static unsigned allocations, deleteCalls, failAt, flushCalls;
static uint32_t darkData[64 * 64];
static uint8_t poolData[64 * 64];
static bool C3D_TexInit(C3D_Tex *t, int w, int h, int format) {
    assert(w == 64 && h == 64);
    if (++allocations == failAt) return false;
    t->data = format == GPU_RGBA8 ? (void *)darkData : (void *)poolData;
    return true;
}
static void C3D_TexDelete(C3D_Tex *t) { ++deleteCalls; t->data = NULL; }
static void C3D_TexSetFilter(C3D_Tex *t, int a, int b) { (void)t; (void)a; (void)b; }
static void C3D_TexSetWrap(C3D_Tex *t, int a, int b) { (void)t; (void)a; (void)b; }
static void C3D_TexFlush(C3D_Tex *t) { (void)t; ++flushCalls; }
static void TexFilled(C3D_Tex *t) { C3D_TexFlush(t); }
static unsigned CtrVideo_Texel(unsigned x, unsigned y, unsigned dim) { return y * dim + x; }
static unsigned long linearSpaceFree(void) { return 100000; }
static void CtrLog_Write(int level, const char *message, ...) { (void)level; (void)message; }
'''
source += function(video, 'static void MakeFlashLight(void)\n{')
source += function(video, 'static void UpdateFlashMask(')
source += r'''
int main(void) {
    MakeFlashLight();
    assert(sFlashTexTried && sFlashTexReady && allocations == 2);
    unsigned center = 32 * 64 + 32, edge = 32 * 64;
    assert((darkData[center] & 255u) == 0 && poolData[center] > 245);
    assert((darkData[edge] & 255u) == 255 && poolData[edge] == 0);
    unsigned previous = 0;
    for (unsigned x = 32; x < 64; ++x) {
        unsigned alpha = darkData[32 * 64 + x] & 255u;
        assert(alpha >= previous);
        previous = alpha;
    }
    sStats.frames = 1;
    UpdateFlashMask(1, 0, 1, 1, 0); /* pointing right */
    assert((darkData[32 * 64 + 46] & 255u) < 50); /* ahead */
    assert((darkData[46 * 64 + 32] & 255u) > 240); /* to the side */
    assert((darkData[32 * 64 + 18] & 255u) > 240); /* behind */
    unsigned flushed = flushCalls;
    UpdateFlashMask(0, 1, 1, 1, 0); /* second stereo eye in same frame */
    assert(flushCalls == flushed && (darkData[32 * 64 + 46] & 255u) < 50);
    ++sStats.frames;
    UpdateFlashMask(1, 0, 1, 1, 0); /* unchanged state is cached */
    assert(flushCalls == flushed);
    ++sStats.frames;
    UpdateFlashMask(0, 1, 1, 1, 0); /* turning moves the light */
    assert(flushCalls == flushed + 2 && (darkData[46 * 64 + 32] & 255u) < 50);
    unsigned beamAlpha = darkData[46 * 64 + 32] & 255u;
    ++sStats.frames;
    UpdateFlashMask(0, 1, 1, 1, 0.5f); /* gradual transition when Flash opens */
    unsigned halfwayAlpha = darkData[46 * 64 + 32] & 255u;
    ++sStats.frames;
    UpdateFlashMask(0, 1, 1, 1, 1); /* Flash restores the broad lantern */
    unsigned lanternAlpha = darkData[46 * 64 + 32] & 255u;
    assert(abs((int)(2 * halfwayAlpha) - (int)beamAlpha - (int)lanternAlpha) <= 2);
    assert((darkData[32 * 64 + 32] & 255u) == sFlashLanternDark[32 * 64 + 32]);
    assert((darkData[46 * 64 + 32] & 255u) == sFlashLanternDark[46 * 64 + 32]);
    flushed = flushCalls;
    ++sStats.frames;
    UpdateFlashMask(1, 0, 1, 1, 1); /* lantern never rotates */
    assert(flushCalls == flushed);
    allocations = deleteCalls = 0; failAt = 2;
    sFlashTexTried = sFlashTexReady = false;
    MakeFlashLight();
    assert(sFlashTexTried && !sFlashTexReady && allocations == 2 && deleteCalls == 1);
    puts("PASS cave light textures: beam, lantern, stereo cache and allocation fallback");
    return 0;
}
'''
with tempfile.TemporaryDirectory() as tmp:
    src, binary = Path(tmp) / 'test.c', Path(tmp) / 'test'
    src.write_text(source)
    subprocess.run(['gcc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                    '-I', str(ROOT / 'src/voxel'), str(src), '-lm', '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
