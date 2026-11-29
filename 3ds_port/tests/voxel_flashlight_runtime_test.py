"""Check actual player-facing and projection code without a PICA device."""
from pathlib import Path
import subprocess
import tempfile

from voxel_runtime_test import function

ROOT = Path(__file__).resolve().parents[1]
entities = (ROOT / 'src/voxel/voxel_entities.c').read_text()
voxel = (ROOT / 'src/voxel/ctr_voxel.c').read_text()
source = r'''
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include "voxel_flashlight.h"
#define OBJECT_EVENTS_COUNT 16
#define DIR_SOUTH 1
#define DIR_NORTH 2
#define DIR_WEST 3
#define DIR_EAST 4
struct ObjectEvent { bool active; unsigned facingDirection; };
static struct { unsigned objectEventId; } gPlayerAvatar;
static struct ObjectEvent gObjectEvents[OBJECT_EVENTS_COUNT];
'''
source += function(entities, 'unsigned VoxelEntities_PlayerFacing(void)\n{')
source += r'''
typedef struct { int unused; } C3D_Mtx;
static bool sReady = true;
static int sDrawEye;
static uint32_t sFrame = 1;
static VoxelFlashFacing sFlashFacing;
static struct { float ground; } sCamera;
static void VoxelEntities_GetPlayerWorldPos(float *x, float *z) { *x = *z = 0; }
static void CameraMatrices(C3D_Mtx *p, C3D_Mtx *v, bool fit, int eye) {
    (void)p; (void)v; (void)fit; (void)eye;
}
static bool ProjectWorldPoint(const C3D_Mtx *v, float x, float y, float z, float *sx, float *sy) {
    (void)v; (void)y;
    *sx = 200 + (x - 0.5f) * 16 + (z - 0.5f) * 4 + sDrawEye * 3;
    *sy = 120 + (z - 0.5f) * 8 - (x - 0.5f) * 2;
    return true;
}
'''
source += function(voxel, 'bool CtrVoxel_PlayerLightSpot(')
source += r'''
int main(void) {
    float x, y, sx, sy, fx, fy;
    gPlayerAvatar.objectEventId = 16;
    assert(VoxelEntities_PlayerFacing() == 0);
    gPlayerAvatar.objectEventId = 0;
    assert(VoxelEntities_PlayerFacing() == 0);
    gObjectEvents[0].active = true;
    gObjectEvents[0].facingDirection = DIR_SOUTH;
    assert(VoxelEntities_PlayerFacing() == DIR_SOUTH);
    sDrawEye = 0;
    assert(CtrVoxel_PlayerLightSpot(&x, &y, &sx, &sy, &fx, &fy));
    assert(fabsf(fx - 4) < 0.0001f && fabsf(fy - 8) < 0.0001f);
    float leftX = x, leftFx = fx, leftFy = fy;
    sDrawEye = 1;
    assert(CtrVoxel_PlayerLightSpot(&x, &y, &sx, &sy, &fx, &fy));
    assert(fabsf(x - leftX - 3) < 0.0001f && fx == leftFx && fy == leftFy);
    gObjectEvents[0].facingDirection = DIR_EAST;
    ++sFrame;
    assert(CtrVoxel_PlayerLightSpot(&x, &y, &sx, &sy, &fx, &fy));
    assert(fx > 4 && fx < 16); /* gradual turn, projected through the camera */
    float firstEye = fx;
    sDrawEye = 0;
    assert(CtrVoxel_PlayerLightSpot(&x, &y, &sx, &sy, &fx, &fy));
    assert(fx == firstEye); /* no second turn for the second eye */
    assert(CtrVoxel_PlayerLightSpot(&x, &y, &sx, &sy, NULL, NULL)); /* fly object */
    gObjectEvents[0].facingDirection = 9;
    assert(VoxelEntities_PlayerFacing() == 0);
    sReady = false;
    assert(!CtrVoxel_PlayerLightSpot(&x, &y, &sx, &sy, &fx, &fy));
    puts("PASS cave light runtime: player facing, smooth turn and stereo projection");
    return 0;
}
'''
with tempfile.TemporaryDirectory() as tmp:
    src, binary = Path(tmp) / 'test.c', Path(tmp) / 'test'
    src.write_text(source)
    subprocess.run(['gcc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                    '-I', str(ROOT / 'src/voxel'), str(src), '-lm', '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
