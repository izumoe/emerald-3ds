#include "voxel_cinematic_lens.h"
#include <assert.h>
#include <stdio.h>
static void near(float a,float b) { assert(fabsf(a-b)<0.0001f); }
int main(void)
{
    VoxelLensTween t={0};
    VoxelLens_Set(&t,8,60);
    for (int i=0;i<30;++i) VoxelLens_Step(&t);
    near(t.value,4);
    VoxelLens_Set(&t,-4,60);
    VoxelLens_Step(&t); assert(t.value<4 && t.value>3.9f);
    for (int i=1;i<60;++i) VoxelLens_Step(&t);
    near(t.value,-4);
    VoxelLens_Set(&t,0,0); near(VoxelLens_Step(&t),0);
    float fov=VoxelLens_DollyFov(35,10,7);
    const float rad=0.01745329251994329577f;
    near(7*tanf(fov*rad/2),10*tanf(35*rad/2));
    near(VoxelLens_DollyFov(35,10,10),35);
    near(VoxelLens_DollyFov(35,10,0),35);
    near(VoxelLens_DollyFov(35,10,1),60);
    puts("cinematic lens: easing, interrupted cues, dolly compensation and limits pass");
}
