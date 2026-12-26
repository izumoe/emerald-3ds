"""Exercise the actual DoF manager against fragmented and unavailable VRAM."""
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
#define GPU_RGB565 0
#define GPU_NEAREST 0
#define GPU_CLAMP_TO_EDGE 0
#define GPU_TEXFACE_2D 0
#define GPU_RB_DEPTH16 0
#define CTR_LOG_VIDEO 0
#define CTR_CENTRED_NONE 0
typedef struct { void *data; } C3D_Tex;
typedef struct { struct { int depthBuf; } frameBuf; } C3D_RenderTarget;
static C3D_Tex sDofTex;
static C3D_RenderTarget target, logical, *sDof, *sLogical = &logical;
static bool sDofWanted, sVramAsked, sTransitionRequested;
static bool sStageRequested, sBattleRequested;
static unsigned sCentredRequested;
static uint32_t sDofUsedFrame, sDofRetryFrame;
static struct { uint32_t frames; } sStats;
static bool overworld = true, blur = true, contiguous, idleLayers, idleSurfaces, targetAvailable = true;
static unsigned attempts, layersChecks, surfacesChecks, frees;
static bool CtrSettings_VoxelBlur(void) { return blur; }
static bool CtrGame_IsOverworld(void) { return overworld; }
static bool C3D_TexInitVRAM(C3D_Tex *t, int w, int h, int fmt) {
    assert(w == 512 && h == 256 && fmt == GPU_RGB565);
    ++attempts;
    if (!contiguous) return false;
    t->data = t;
    return true;
}
static bool ReleaseIdleLayers(void) {
    ++layersChecks;
    if (!idleLayers) return false;
    idleLayers = false; contiguous = true; return true;
}
static bool ReleaseIdleSurfaces(void) {
    ++surfacesChecks;
    if (!idleSurfaces) return false;
    idleSurfaces = false; contiguous = true; return true;
}
static void DofRelease(void) { sDof = NULL; sDofTex.data = NULL; ++frees; }
static void C3D_TexSetFilter(C3D_Tex *t, int x, int y) { (void)t; (void)x; (void)y; }
static void C3D_TexSetWrap(C3D_Tex *t, int x, int y) { (void)t; (void)x; (void)y; }
static C3D_RenderTarget *C3D_RenderTargetCreateFromTex(C3D_Tex *t, int a, int b, int c) {
    (void)t; (void)a; (void)b; (void)c; return targetAvailable ? &target : NULL;
}
static void C3D_FrameBufDepth(void *fb, int d, int mode) { (void)fb; (void)d; (void)mode; }
static unsigned long vramSpaceFree(void) { return 0; }
static void CtrLog_Write(int level, const char *msg, ...) { (void)level; (void)msg; }
'''
source += function(video, "static void DofManage(void)\n{")
source += r'''
static void reset(void) {
    sDof = NULL; sDofTex.data = NULL; sDofWanted = true; sVramAsked = false;
    sTransitionRequested = sStageRequested = sBattleRequested = false;
    sCentredRequested = 0; sDofRetryFrame = 0; sStats.frames = 200;
    attempts = layersChecks = surfacesChecks = frees = 0;
    overworld = blur = targetAvailable = true;
    contiguous = idleLayers = idleSurfaces = false;
}
int main(void) {
    reset(); contiguous = true;
    DofManage();
    assert(sDof == &target && attempts == 1 && layersChecks == 0 && surfacesChecks == 0);

    reset(); idleLayers = true; /* fragmented, but unused menu memory can be returned */
    DofManage();
    assert(sDof == &target && attempts == 2 && layersChecks == 1 && surfacesChecks == 1);

    reset(); idleSurfaces = true;
    DofManage();
    assert(sDof == &target && attempts == 2 && layersChecks == 1 && surfacesChecks == 1);

    reset(); /* no idle resources: keep the sharp fallback and retry later */
    DofManage();
    assert(!sDof && attempts == 1 && sDofRetryFrame == 320);
    sDofWanted = true; ++sStats.frames; DofManage();
    assert(attempts == 1);

    for (unsigned which = 0; which < 4; ++which) {
        reset(); idleLayers = idleSurfaces = true;
        if (which == 0) sStageRequested = true;
        if (which == 1) sBattleRequested = true;
        if (which == 2) sCentredRequested = 1;
        if (which == 3) overworld = false;
        DofManage();
        assert(!sDof && attempts == 1 && layersChecks == 0 && surfacesChecks == 0);
    }

    reset(); contiguous = true; idleLayers = true; targetAvailable = false;
    DofManage(); /* a target failure is not fixed by evicting VRAM */
    assert(!sDof && attempts == 1 && layersChecks == 0 && sDofRetryFrame == 320);

    reset(); sDof = &target; sDofTex.data = &sDofTex; sVramAsked = true;
    DofManage(); /* field atlases retain priority */
    assert(!sDof && attempts == 0 && frees == 1 && sDofRetryFrame == 320);
    puts("PASS DoF recovery: reclaim idle surfaces, protect active screens, bounded retry");
    return 0;
}
'''
with tempfile.TemporaryDirectory() as tmp:
    src, binary = Path(tmp) / "test.c", Path(tmp) / "test"
    src.write_text(source)
    subprocess.run(["gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                    str(src), "-o", str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
