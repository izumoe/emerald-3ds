"""Check the optional underwater textures when allocation succeeds or fails."""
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
#include <stdio.h>
#include <stdlib.h>
#include "voxel_underwater.h"
#define VOXEL_DAPPLE_DIM 128
#define GPU_L8 1
#define GPU_A8 2
#define GPU_LINEAR 3
#define GPU_REPEAT 4
typedef struct { void *data; } C3D_Tex;
static C3D_Tex sCausticTex, sWaterNoiseTex;
static bool sHaveDapple, sHaveCaustic, sHaveWaterNoise, fail;
static uint8_t caustic[128 * 128], noise[128 * 128];
static unsigned attempts, flushed, filtered, wrapped;
static bool C3D_TexInit(C3D_Tex *tex, int w, int h, int type) {
    ++attempts; assert(w == 128 && h == 128);
    if (fail) return false;
    assert(type == GPU_L8 || type == GPU_A8);
    tex->data = type == GPU_L8 ? caustic : noise;
    return true;
}
static unsigned CtrVideo_Texel(unsigned x, unsigned y, unsigned dim) { return y * dim + x; }
static void C3D_TexSetFilter(C3D_Tex *tex, int a, int b) { assert(tex->data && a == GPU_LINEAR && b == GPU_LINEAR); ++filtered; }
static void C3D_TexSetWrap(C3D_Tex *tex, int a, int b) { assert(tex->data && a == GPU_REPEAT && b == GPU_REPEAT); ++wrapped; }
static void C3D_TexFlush(C3D_Tex *tex) { assert(tex->data); ++flushed; }
'''
checks = r'''
int main(void) {
    MakeCaustic();
    assert(!sHaveCaustic && attempts == 0);
    sHaveDapple = true; fail = true;
    MakeCaustic(); MakeWaterNoise();
    assert(!sHaveCaustic && !sHaveWaterNoise && attempts == 2 && flushed == 0);
    fail = false; MakeCaustic(); MakeWaterNoise();
    assert(sHaveCaustic && sHaveWaterNoise && attempts == 4 && flushed == 2);
    assert(filtered == 2 && wrapped == 2);
    static uint8_t expected[128 * 128], scratch[128 * 128];
    for (unsigned y = 0; y < 128; ++y) for (unsigned x = 0; x < 128; ++x)
        expected[y * 128 + x] = VoxelUnderwater_Caustic(x, y, 128);
    VoxelUnderwater_Soften(expected, scratch, 128);
    VoxelUnderwater_RestoreContrast(expected, 128);
    assert(caustic[17 * 128 + 9] == expected[17 * 128 + 9]);
    assert(noise[17 * 128 + 9] == VoxelUnderwater_Noise(9, 17, 128));
    puts("PASS underwater textures: optional allocation, patterns, filtering and fallback");
    return 0;
}
'''
source = prelude + function(voxel, 'static void MakeCaustic(void)\n{') \
                 + function(voxel, 'static void MakeWaterNoise(void)\n{') + checks
with tempfile.TemporaryDirectory() as tmp:
    path, binary = Path(tmp) / 'test.c', Path(tmp) / 'test'
    path.write_text(source)
    subprocess.run(['gcc', '-std=c11', '-Wall', '-Wextra', '-Werror',
                    '-I', str(ROOT / 'src/voxel'), str(path), '-lm', '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
