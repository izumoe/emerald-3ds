/* Exercise the prototype pack through the runtime elevation-gated deck lookup. */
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
    /* These six cells are elevation 15: incoming level 4 is on the deck,
     * incoming level 3 is underneath. They must not both be lifted. */
    for (int x = 14; x <= 16; ++x)
        for (int y = 34; y <= 35; ++y)
        {
            if (!VoxelBuildings_DeckAt(&inst, 10+x+0.5f, 20+y+0.5f, 4, &lift)
                || fabsf(lift - 1.0f) > 0.001f) return 2;
            if (VoxelBuildings_DeckAt(&inst, 10+x+0.5f, 20+y+0.5f, 3, &lift)) return 3;
            if (VoxelBuildings_DeckAt(&inst, 10+x+0.5f, 20+y+0.5f, 0, &lift)) return 4;
        }
    if (!VoxelBuildings_DeckAt(&inst, 22.5f, 54.5f, 4, &lift)
        || fabsf(lift - 1.0f) > 0.001f) return 5;
    if (VoxelBuildings_DeckAt(&inst, 21.5f, 54.5f, 4, &lift)) return 6;
    VoxelBuildings_Shutdown();
    puts("PASS Victory Road: level 4 stands on the deck, level 3 stays beneath");
    return 0;
}
