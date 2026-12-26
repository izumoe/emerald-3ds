"""Exercise actual layer allocation during a voxel-atlas recovery."""
from pathlib import Path
import subprocess
import tempfile

from voxel_runtime_test import function

ROOT = Path(__file__).resolve().parents[1]
from video_text import read_video
video = read_video()
source = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define CTR_CENTRED_POKENAV 1
#define CTR_CENTRED_NONE 0
#define FIELD_MODE_PIXEL 1
#define FIELD_MODE_VOXEL 2
#define LAYER_IDLE_FRAMES 180
#define LAYER_BATTLE_RETRY_FRAMES 30
#define LAYER_RETRY_FRAMES 30
#define CTR_LOG_ERROR 0
#define GPU_NEAREST 0
#define GPU_REPEAT 0
#define BATTLE_LAYER_VRAM_LEFT 1u
#define BATTLE_LAYER_NO_SURFACE 1
#define CTR_DENIED_LAYER 0
typedef struct { void *data; unsigned width, height; } Tex;
typedef struct { Tex tex; uint32_t usedFrame; } LayerTexture;
static LayerTexture sLayers[4];
static bool sStage, sCentred, sFieldLayers, sAtlasLayerRecovery, sVramAsked, sBattle;
static bool sStageRequested, sBattleRequested, overworld = true, voxel = true, mapAvailable = true;
static unsigned sCentredRequested, sFieldMode = FIELD_MODE_PIXEL;
static bool sBandsReady, sPlaneShrinkAsked, sStageWithoutPlanes, sLayerFailLogged;
static bool sLayerReady[4], windows;
static unsigned sCentredScreen, sLayersWanted, sBattleLayerWanted, sBattleWalk[4], sBandCount, lineMask, textMask = 15;
static unsigned sBattleLayerPicture, sBattleLayerDrawn, sBattleLayerKept, sLayerFresh, sLayersWaitWorld, sBattleLayerHeld;
static unsigned sBattleLayerDenied[4];
static uint32_t sLayerFail[4], sBattleLayerFail[4];
static struct { uint32_t frames; } sStats = {1};
static unsigned releases, creates;
static unsigned Reg(unsigned x) { (void)x; return 0; }
static bool CtrGame_IsOverworld(void) { return overworld; }
static bool CtrSettings_Voxel(void) { return voxel; }
static bool CtrVoxel_IsAvailable(void) { return mapAvailable; }
static unsigned LineBackgrounds(void) { return lineMask; }
static unsigned TextBackgrounds(void) { return textMask; }
static bool LineWindows(void) { return windows; }
static void BattleLayersCount(void) {}
static unsigned BattleLayersAsked(void) { return 0; }
static void BattleLayersGiveWay(unsigned lines) { (void)lines; }
static bool BattleLayerMake(unsigned bg, unsigned w, unsigned h) { (void)bg; (void)w; (void)h; return false; }
static bool SlotsYield(void) { return false; }
static bool BattleLayersYield(unsigned lines) { (void)lines; return false; }
static bool SceneYield(void) { return false; }
static bool StageTakesWorldVram(void) { return false; }
static bool CtrVoxel_HoldsVram(void) { return false; }
static unsigned CtrGpuMem_LargestVram(void) { return 1024 * 1024; }
static void SurfaceDenied(int what) { (void)what; }
static void LayerRelease(unsigned bg) { sLayers[bg].tex.data = NULL; ++releases; }
static bool LayerCreate(unsigned bg, unsigned w, unsigned h) {
    sLayers[bg].tex.data = &sLayers[bg];
    sLayers[bg].tex.width = w; sLayers[bg].tex.height = h; ++creates; return true;
}
static unsigned CtrVoxel_ReleaseIdleVramFor(unsigned n, bool inView) { (void)n; (void)inView; return 0; }
static bool ReleaseIdleSurfaces(void) { return false; }
static void CtrVideo_RequestPlaneRelease(void) {}
static void CtrLog_Write(int level, const char *msg, ...) { (void)level; (void)msg; }
static unsigned long vramSpaceFree(void) { return 0; }
static void C3D_TexSetFilter(Tex *t, int a, int b) { (void)t; (void)a; (void)b; }
static void C3D_TexSetWrap(Tex *t, int a, int b) { (void)t; (void)a; (void)b; }
'''
source += function(video, "static void AtlasLayerRecoveryManage(void)\n{")
source += function(video, "static void LayersPrepare(void)\n{")
source += r'''
int main(void) {
    sFieldLayers = true; lineMask = 8;
    sVramAsked = true; AtlasLayerRecoveryManage();
    assert(sAtlasLayerRecovery);
    sVramAsked = false; AtlasLayerRecoveryManage();
    assert(sAtlasLayerRecovery); /* retain the room while the atlas is building */
    sFieldMode = FIELD_MODE_VOXEL; AtlasLayerRecoveryManage();
    assert(!sAtlasLayerRecovery);
    sFieldMode = FIELD_MODE_PIXEL; sVramAsked = true; AtlasLayerRecoveryManage();
    sVramAsked = false; mapAvailable = false; AtlasLayerRecoveryManage();
    assert(!sAtlasLayerRecovery); /* do not slow an ordinary 2D map */
    mapAvailable = true;
    for (unsigned i = 0; i < 4; ++i) {
        sAtlasLayerRecovery = true; sVramAsked = true;
        if (i == 0) overworld = false;
        if (i == 1) voxel = false;
        if (i == 2) sStageRequested = true;
        if (i == 3) sBattleRequested = true;
        AtlasLayerRecoveryManage();
        assert(!sAtlasLayerRecovery);
        overworld = voxel = true; sStageRequested = sBattleRequested = false;
    }
    sAtlasLayerRecovery = true; sCentredRequested = 2;
    AtlasLayerRecoveryManage(); assert(!sAtlasLayerRecovery);
    sCentredRequested = 0; sVramAsked = false;
    LayersPrepare();
    assert(sLayersWanted == 15 && creates == 4 && releases == 0);
    sAtlasLayerRecovery = true; sVramAsked = true; ++sStats.frames;
    LayersPrepare();
    assert(sLayersWanted == 8 && releases == 3);
    for (unsigned i = 0; i < 3; ++i) assert(!sLayers[i].tex.data && !sLayerReady[i]);
    assert(sLayers[3].tex.data && sLayerReady[3]);
    sVramAsked = false; ++sStats.frames; LayersPrepare();
    assert(creates == 4 && releases == 3); /* don't reallocate during atlas work */
    sAtlasLayerRecovery = false; ++sStats.frames; LayersPrepare();
    assert(sLayersWanted == 15 && creates == 7); /* normal cache resumes */
    sAtlasLayerRecovery = true; sStage = true; ++sStats.frames; LayersPrepare();
    assert(sLayersWanted == 15); /* a stage still has its required layers */
    puts("PASS atlas recovery: preserve line layers, use tile fallback, resume cache");
    return 0;
}
'''
with tempfile.TemporaryDirectory() as tmp:
    src, binary = Path(tmp) / "test.c", Path(tmp) / "test"
    src.write_text(source)
    subprocess.run(["gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                    str(src), "-o", str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
