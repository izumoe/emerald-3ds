/* Check both study packs through the runtime's real elevation-gated lookup. */
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "voxel_building.h"
#include "voxel_relief.h"

void VoxelBuilder_Tri(VoxelBuilder *b, const VoxelVertex *a, const VoxelVertex *c,
                      const VoxelVertex *d) { (void)b; (void)a; (void)c; (void)d; }
void VoxelBuilder_Quad(VoxelBuilder *b, const VoxelVertex *a, const VoxelVertex *c,
                       const VoxelVertex *d, const VoxelVertex *e)
{ (void)b; (void)a; (void)c; (void)d; (void)e; }
float VoxelBuilder_StretchZ(const VoxelBuilder *b, float z) { (void)b; return z; }
float VoxelRelief_CellLift(const VoxelMapInstance *i, int x, int y)
{ (void)i; (void)x; (void)y; return 0; }
float VoxelRelief_CellShift(const VoxelMapInstance *i, int x, int y)
{ (void)i; (void)x; (void)y; return 0; }
int VoxelWorld_GetMetatileId(int x, int y) { (void)x; (void)y; return 0x201; }

int main(void)
{
    VoxelMapInstance inst;
    float lift;
    memset(&inst, 0, sizeof(inst));
    inst.layoutId = VICTORY_LAYOUT;
    inst.originX = 10; inst.originY = 20;
    inst.width = 46; inst.height = 45;
    if (!VoxelBuildings_Init()) return 1;
    for (int y = SPAN_Y; y < SPAN_Y + 2; ++y)
        for (int x = SPAN_X; x < SPAN_X + SPAN_W; ++x)
        {
            float wx = 10.0f + x + 0.5f, wz = 20.0f + y + 0.5f;
            if (!VoxelBuildings_DeckAt(&inst, wx, wz, 4, &lift)
                || fabsf(lift - VICTORY_DECK_PX / 16.0f) > 0.001f) return 2;
            if (x >= SHARED_MIN && x <= SHARED_MAX)
            {
                if (VoxelBuildings_DeckAt(&inst, wx, wz, 3, &lift)) return 3;
                if (VoxelBuildings_DeckAt(&inst, wx, wz, 0, &lift)) return 4;
            }
        }
    if (VoxelBuildings_DeckAt(&inst, 10.0f + SPAN_X - 0.5f,
                              20.0f + SPAN_Y + 0.5f, 4, &lift)) return 5;
    VoxelBuildings_Shutdown();
    puts("PASS: raised deck and gated underpass lookup");
    return 0;
}
