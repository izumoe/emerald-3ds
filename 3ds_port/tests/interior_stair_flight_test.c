/* The renderer and actors must agree on each recessed warp flight. */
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

static int flight(unsigned layout, int x, int direction)
{
    VoxelMapInstance inst;
    float lift, shift;
    int ground = -1;
    memset(&inst, 0, sizeof(inst));
    inst.originX = 7; inst.originY = 11;
    inst.layoutId = layout; inst.width = 24; inst.height = 12;
    /* The frame must not own the opening: the flight replaces its ground. */
    if (!VoxelBuildings_CellAt(&inst, inst.originX + x, inst.originY + 1, &ground, NULL)
        || ground != (int)VOXEL_BUILDINGS_NO_GROUND) return 0;
    if (x == 13)
        for (int dx = -1; dx <= 1; dx += 2)
        {
            /* These two Space Center stair cells are blocked by the game,
             * but their visual treads also need an uninterrupted opening. */
            if (!VoxelBuildings_CellAt(&inst, inst.originX + x + dx, inst.originY + 1,
                                       &ground, NULL)
                || ground != (int)VOXEL_BUILDINGS_NO_GROUND) return 0;
        }
    for (unsigned i = 0; i < 2; ++i)
    {
        float f = i ? 0.75f : 0.25f;
        float expected = (direction > 0 ? 6.0f : -3.0f) * (1.0f - f) / 16.0f;
        lift = shift = -42.0f;
        if (!VoxelBuildings_DeckTransformAt(&inst, inst.originX + x + 0.5f,
                                            inst.originY + 1.0f + f, 3, &lift, &shift)
            || fabsf(lift - expected) > 0.0001f || fabsf(shift) > 0.0001f) return 0;
    }
    if (VoxelBuildings_DeckAt(&inst, inst.originX + x + 0.5f,
                              inst.originY + 2.5f, 3, &lift)) return 0;
    return 1;
}

int main(void)
{
    VoxelMapInstance aqua;
    float lift, shift;
    if (!VoxelBuildings_Init()) return 1;
    if (!flight(MUSEUM_1F, 6, 1)) return 2;
    if (!flight(MUSEUM_2F, 6, -1)) return 3;
    if (!flight(SPACE_1F, 13, 1)) return 4;
    if (!flight(SPACE_2F, 13, -1)) return 5;
    memset(&aqua, 0, sizeof(aqua));
    aqua.originX = 7; aqua.originY = 11;
    aqua.layoutId = AQUA_B1F; aqua.width = 51; aqua.height = 24;
    if (!VoxelBuildings_DeckTransformAt(&aqua, 7 + 21.5f, 11 + 9.5f, 4, &lift, &shift)
        || fabsf(lift - 5.0f / 16.0f) > 0.0001f || fabsf(shift) > 0.0001f) return 6;
    if (!VoxelBuildings_DeckTransformAt(&aqua, 7 + 21.5f, 11 + 8.5f, 3, &lift, &shift)
        || fabsf(lift - 6.0f / 16.0f) > 0.0001f || fabsf(shift) > 0.0001f) return 7;
    if (VoxelBuildings_DeckAt(&aqua, 7 + 21.5f, 11 + 10.5f, 3, &lift)) return 8;
    VoxelBuildings_Shutdown();
    puts("PASS: four stair flights and the walkable Aqua sofa have bounded actor heights");
    return 0;
}
