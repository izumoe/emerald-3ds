/* Check the actor-height lookups for the new physical stage and table. */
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
int VoxelWorld_GetMetatileId(int x, int y) { (void)x; (void)y; return 0; }

static int check(const VoxelMapInstance *inst, float x, float z, unsigned elevation, float expected)
{
    float lift = -1.0f, shift = -1.0f;
    return VoxelBuildings_DeckTransformAt(inst, x + inst->originX, z + inst->originY,
                                           elevation, &lift, &shift)
        && fabsf(lift - expected / 16.0f) < 0.001f && fabsf(shift) < 0.001f;
}

int main(void)
{
    VoxelMapInstance inst;
    const int origins[][2] = {{18, 7}, {6, 19}, {30, 19}};
    memset(&inst, 0, sizeof(inst));
    inst.originX = 5; inst.originY = 11;
    inst.layoutId = HALL_LAYOUT; inst.width = 51; inst.height = 33;
    if (!VoxelBuildings_Init()) return 1;
    for (unsigned i = 0; i < sizeof(origins) / sizeof(origins[0]); ++i)
    {
        int x = origins[i][0], z = origins[i][1];
        float unused;
        /* The performer, the center of each tread, and the room outside. */
        if (!check(&inst, x + 7.5f, z + 5.5f, 3, 3.0f)) return 2;
        if (!check(&inst, x + 7.5f, z + 7.5f, 3, 3.0f)) return 3;
        if (!check(&inst, x + 7.5f, z + 8.5f, 3, 2.5f)) return 4;
        if (!check(&inst, x + 7.5f, z + 9.5f, 3, 1.0f)) return 5;
        if (VoxelBuildings_DeckAt(&inst, inst.originX + x + 7.5f,
                                  inst.originY + z + 10.5f, 3, &unused)) return 6;
    }
    inst.layoutId = STEVEN_LAYOUT; inst.width = 11; inst.height = 8;
    if (!check(&inst, 4.5f, 3.5f, 3, 8.0f)) return 7;
    {
        float unused;
        /* The ball's blocked table tile must not lift other elevations or
         * the neighboring walking path. */
        if (VoxelBuildings_DeckAt(&inst, inst.originX + 4.5f, inst.originY + 3.5f,
                                  2, &unused)) return 8;
        if (VoxelBuildings_DeckAt(&inst, inst.originX + 4.5f, inst.originY + 5.5f,
                                  3, &unused)) return 9;
    }
    VoxelBuildings_Shutdown();
    puts("PASS: contest stages and Steven's gift use bounded physical supports");
    return 0;
}
