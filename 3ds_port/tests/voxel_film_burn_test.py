"""Exercise the drought leak's activation and compositor order."""
from pathlib import Path
import re
import subprocess
import tempfile

from voxel_runtime_test import function

ROOT = Path(__file__).resolve().parents[1]
voxel = (ROOT / 'src/voxel/ctr_voxel.c').read_text()
from video_text import read_video
video = read_video()
prelude = r'''
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stdio.h>
#include "voxel_weather_profiles.h"
#define CTR_VOXEL_LIGHTING 1
@FILM_BURN_SIZE@
typedef struct { int ready; } C3D_Tex;
typedef struct { bool indoor; } VoxelMapInstance;
static C3D_Tex sGloomTex;
static VoxelMapInstance map;
static bool sReady = true, sHaveGloom = true, hasMap = true;
static struct { bool on; } sBattle;
static struct { float amount; } sWorldFade;
static float sDroughtBlend = 1.0f, sFilmBurnPulse = 1.0f, sFilmBurnX = 270.0f, sFilmBurnY = 185.0f;
static float neutral;
static const VoxelMapInstance *VoxelWorld_Instance(int n) { (void)n; return hasMap ? &map : NULL; }
static float CtrVoxel_SwoopNeutral(void) { return neutral; }
'''
checks = r'''
int main(void) {
    float x=0,y=0,size=0,amount=0;
    assert(CtrVoxel_FilmBurn(&x,&y,&size,&amount) == &sGloomTex);
    assert(x == 270 && y == 185 && fabsf(amount - 0.38f) < 0.0001f);
    /* The drifting quad must always cover the whole 400x240 view. */
    assert(294 - size / 2 <= 0 && 238 + size / 2 >= 400);
    assert(200 - size / 2 <= 0 && 170 + size / 2 >= 240);
    float first = amount;
    assert(CtrVoxel_FilmBurn(&x,&y,&size,&amount) == &sGloomTex && first == amount);
    sWorldFade.amount = 1; assert(!CtrVoxel_FilmBurn(&x,&y,&size,&amount));
    sWorldFade.amount = 0; neutral = 1; assert(!CtrVoxel_FilmBurn(&x,&y,&size,&amount));
    neutral = 0; sDroughtBlend = 0; assert(!CtrVoxel_FilmBurn(&x,&y,&size,&amount));
    sDroughtBlend = 1; map.indoor = true; assert(!CtrVoxel_FilmBurn(&x,&y,&size,&amount));
    map.indoor = false; sBattle.on = true; assert(!CtrVoxel_FilmBurn(&x,&y,&size,&amount));
    sBattle.on = false; hasMap = false; assert(!CtrVoxel_FilmBurn(&x,&y,&size,&amount));
    hasMap = true; sHaveGloom = false; assert(!CtrVoxel_FilmBurn(&x,&y,&size,&amount));
    sHaveGloom = true; sReady = false; assert(!CtrVoxel_FilmBurn(&x,&y,&size,&amount));
    puts("PASS film burn: fades, context, availability and shared stereo state");
    return 0;
}
'''
size_define = re.search(r'^#define VOXEL_FILMBURN_SIZE\s+\S+', voxel, re.MULTILINE)
assert size_define is not None
source = prelude.replace('@FILM_BURN_SIZE@', size_define.group()) + function(voxel, 'const C3D_Tex *CtrVoxel_FilmBurn(') + checks
render = function(video, 'static void RenderVoxelTo(C3D_RenderTarget *target, int eye, uint32_t clear, bool first)\n{')
assert render.index('VoxelBloomCompose(bloom)') < render.index('VoxelFilmBurn()') < render.index('ComposeVoxelOverlay()')
with tempfile.TemporaryDirectory() as tmp:
    path, binary = Path(tmp) / 'test.c', Path(tmp) / 'test'
    path.write_text(source)
    subprocess.run(['gcc', '-std=c11', '-Wall', '-Wextra', '-Werror',
                    '-I', str(ROOT / 'src/voxel'), str(path), '-lm', '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
