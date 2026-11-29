/* Check the actual game lookup for walkable chairs and animated pool ground. */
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
int VoxelWorld_GetMetatileId(int x, int y) { (void)x; (void)y; return 0x189; }

static int chair(const VoxelMapInstance *inst, int x, int y)
{
    float lift = -1, shift = -1;
    int ground = -1;
    return VoxelBuildings_CellAt(inst, inst->originX + x, inst->originY + y, &ground, NULL)
        && ground == 0x252
        && VoxelBuildings_DeckTransformAt(inst, inst->originX + x + .5f,
                                          inst->originY + y + .5f, 3, &lift, &shift)
        && fabsf(lift - 6.0f / 16.0f) < .0001f && fabsf(shift) < .0001f;
}

int main(void)
{
    static const int chairs1[][2] = {{10,5},{15,5},{13,5},{18,5}};
    static const int chairs2[][2] = {{7,4},{0,4},{12,4},{7,8},{12,8},{0,9},
                                     {10,4},{15,4},{15,8}};
    static const int water[][2] = {{1,16},{2,16},{12,16},{13,16},{14,17},
                                    {21,17},{22,17},{1,17},{1,22},{22,18},{22,22}};
    VoxelMapInstance inst;
    float lift;
    int ground;
    if (!VoxelBuildings_Init()) return 1;
    memset(&inst, 0, sizeof(inst));
    inst.originX = 7; inst.originY = 11; inst.width = 20; inst.height = 13;
    inst.layoutId = WEATHER_1F;
    for (unsigned i = 0; i < sizeof(chairs1)/sizeof(chairs1[0]); ++i)
        if (!chair(&inst, chairs1[i][0], chairs1[i][1])) return 2;
    if (VoxelBuildings_DeckAt(&inst, 7 + 9.5f, 11 + 6.5f, 3, &lift)) return 3;
    inst.layoutId = WEATHER_2F; inst.height = 11;
    for (unsigned i = 0; i < sizeof(chairs2)/sizeof(chairs2[0]); ++i)
        if (!chair(&inst, chairs2[i][0], chairs2[i][1])) return 4;
    if (VoxelBuildings_DeckAt(&inst, 7 + 6.5f, 11 + 6.5f, 3, &lift)) return 5;
    inst.layoutId = AQUA_B2F; inst.width = 34; inst.height = 24;
    for (unsigned i = 0; i < sizeof(water)/sizeof(water[0]); ++i)
    {
        ground = -1;
        if (!VoxelBuildings_CellAt(&inst, 7 + water[i][0], 11 + water[i][1], &ground, NULL)
            || ground != 0x189) return 6;
    }
    VoxelBuildings_Shutdown();
    puts("PASS: all thirteen chair supports and neighboring floor use the game lookup");
    puts("PASS: sampled pool edges keep their live map metatile");
    return 0;
}
