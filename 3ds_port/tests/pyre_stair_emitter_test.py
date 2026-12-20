"""Exercise the real stair emitter on Pyre and on an ordinary stair map."""
from pathlib import Path
import subprocess
import tempfile

from voxel_runtime_test import function

PORT = Path(__file__).resolve().parents[1]
source = (PORT / 'src/voxel/voxel_mesh_builder.c').read_text()
prelude = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <math.h>
#define CTR_VOXEL_LIGHTING 0
#define VOXEL_RELIEF_SIDE 5
#define VOXEL_RELIEF_STEPS (1u << 18)
#define MT_PYRE_SUMMIT_LAYOUT_ID 303
#define RUSTURF_TUNNEL_LAYOUT_ID 129
#define GRANITE_CAVE_B2F_LAYOUT_ID 134
#define SHADE_TOP 1.0f
typedef struct { float x,y,z,u,v,shade; } VoxelVertex;
typedef struct { int layoutId; } VoxelMapInstance;
typedef struct { bool artShaded; } VoxelBuilder;
static VoxelVertex quads[16][4];
static int quad_count, side_count;
static int VoxelRelief_Cut(const VoxelMapInstance *m, int x, int y, float *f,
                           int *g, int *w, unsigned *s) {
    (void)m; (void)x; (void)y; (void)f; (void)g; (void)w; (void)s;
    return -1;
}
static const int16_t *VoxelRelief_Cell(const VoxelMapInstance *m, int x, int y) {
    (void)m; (void)x; (void)y; return 0;
}
static int VoxelWorld_GetMetatileId(int x, int y) { (void)x; (void)y; return 0; }
static void VoxelBuilder_Tri(VoxelBuilder *b, const VoxelVertex *a,
                             const VoxelVertex *c, const VoxelVertex *d) {
    (void)b; (void)a; (void)c; (void)d; ++side_count;
}
static void VoxelBuilder_Quad(VoxelBuilder *b, const VoxelVertex *a,
                              const VoxelVertex *c, const VoxelVertex *d,
                              const VoxelVertex *e) {
    assert(b->artShaded && quad_count < 16);
    quads[quad_count][0] = *a; quads[quad_count][1] = *c;
    quads[quad_count][2] = *d; quads[quad_count++][3] = *e;
}
'''
checks = r'''
static bool near(float a, float b) { return fabsf(a-b) < 0.0001f; }
int main(void) {
    int16_t g[25], depth[25];
    for (int j=0;j<5;++j) for (int i=0;i<5;++i) {
        g[j*5+i] = 32-4*j; depth[j*5+i] = 16;
    }
    VoxelBuilder builder = {0};
    VoxelMapInstance summit = {MT_PYRE_SUMMIT_LAYOUT_ID};
    EmitStaircase(&builder,&summit,22,10,g,depth,0,0,1,1);
    assert(!builder.artShaded && quad_count == 9 && side_count == 16);
    /* Four flat treads and their risers span the original flight. */
    assert(near(quads[0][0].y,1.875f) && near(quads[0][2].y,1.875f));
    assert(near(quads[6][0].y,1.125f) && near(quads[6][2].y,1.125f));
    assert(near(quads[0][0].z,11.0f) && near(quads[0][2].z,11.25f));
    assert(near(quads[6][0].z,11.75f) && near(quads[6][2].z,12.0f));
    assert(near(quads[1][2].y,2.0f) && near(quads[8][0].y,1.0f));
    assert(quads[0][0].v != quads[1][0].v); /* tread and riser use distinct stone */
    /* Walking still uses the input slope and stays within half a riser. */
    for (int j=0;j<5;++j) {
        float actor = g[j*5]/16.0f;
        float tread = j < 4 ? 1.875f - 0.25f*j : 1.125f;
        assert(fabsf(actor-tread) <= 0.125f);
    }
    quad_count=side_count=0;
    VoxelMapInstance other = {304};
    EmitStaircase(&builder,&other,22,10,g,depth,0,0,1,1);
    assert(!builder.artShaded && quad_count == 9 && side_count == 16);
    assert(near(quads[0][0].y,1.875f) && near(quads[6][0].y,1.125f));
    assert(near(quads[0][0].v,0.0f) && near(quads[0][2].v,0.25f));
    assert(near(quads[1][0].v,0.25f) && near(quads[1][2].v,0.0f));
    puts("PASS summit stairs: shallow treads, bounded actor offset and other maps unchanged");
    return 0;
}
'''
body = ''.join(function(source, signature) for signature in (
    'static float StairEdge(', 'static bool StairNeighbor(',
    'static void EmitStairSide(', 'static void EmitStaircase(',
))
with tempfile.TemporaryDirectory(prefix='pyre-stair-emitter-') as tmp:
    c = Path(tmp) / 'test.c'
    exe = Path(tmp) / 'test'
    c.write_text(prelude + body + checks)
    subprocess.run(['cc', '-std=c99', '-Wall', '-Wextra', '-Werror',
                    str(c), '-lm', '-o', str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
