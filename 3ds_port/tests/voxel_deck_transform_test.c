/* Read real packed deck records and compare physical/legacy placement. */
#include <assert.h>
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
    float lift, shift;
    memset(&inst, 0, sizeof(inst));
    inst.layoutId = VICTORY_LAYOUT;
    inst.originX = 10; inst.originY = 20;
    inst.width = 46; inst.height = 31;
    assert(VoxelBuildings_Init());
    /* A gated physical deck is directly above the same lower map cell. */
    assert(VoxelBuildings_DeckTransformAt(&inst, 35.5f, 28.25f, 4, &lift, &shift));
    assert(fabsf(lift - 2.0f) < .001f && fabsf(shift) < .001f);
    assert(!VoxelBuildings_DeckTransformAt(&inst, 35.5f, 28.25f, 3, &lift, &shift));
    /* A legacy ramp still carries its old proportional depth shift. */
    assert(VoxelBuildings_DeckTransformAt(&inst, 36.5f, 28.25f, 0, &lift, &shift));
    assert(fabsf(lift - 1.25f) < .001f && fabsf(shift - lift) < .001f);
    assert(VoxelBuildings_DeckAt(&inst, 36.5f, 28.25f, 0, &lift));
    assert(fabsf(lift - 1.25f) < .001f);
    assert(!VoxelBuildings_DeckTransformAt(&inst, 34.5f, 28.25f, 4, &lift, &shift));
    VoxelBuildings_Shutdown();
    puts("PASS: physical over/under alignment and legacy ramp depth");
    return 0;
}
