/* Small, SDK-independent helpers for cutscene lens effects. */
#ifndef VOXEL_CINEMATIC_LENS_H
#define VOXEL_CINEMATIC_LENS_H
#include <math.h>

typedef struct { float from, value, target; unsigned frame, duration; } VoxelLensTween;
static inline float VoxelLens_Clamp(float x,float lo,float hi) { return x<lo?lo:x>hi?hi:x; }
static inline void VoxelLens_Set(VoxelLensTween *t,float target,unsigned frames)
{
    t->from=t->value; t->target=target; t->frame=0; t->duration=frames ? frames : 1;
}
static inline float VoxelLens_Step(VoxelLensTween *t)
{
    if (t->frame<t->duration) ++t->frame;
    float a=t->duration ? (float)t->frame/t->duration : 1.0f;
    a=a*a*(3.0f-2.0f*a); t->value=t->from+(t->target-t->from)*a;
    return t->value;
}
/* Keep apparent size at the original aim plane as camera distance changes. */
static inline float VoxelLens_DollyFov(float referenceFov,float referenceDepth,float currentDepth)
{
    const float rad=0.01745329251994329577f;
    if (currentDepth<0.01f || referenceDepth<0.01f) return referenceFov;
    float fov=2.0f*atanf(tanf(referenceFov*rad*0.5f)*referenceDepth/currentDepth)/rad;
    return VoxelLens_Clamp(fov,18.0f,60.0f);
}
#endif
