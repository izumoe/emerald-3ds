#include <assert.h>
#include <math.h>
#include <stdio.h>
#include "voxel_flashlight.h"

int main(void)
{
    VoxelFlashSample center = VoxelFlash_Sample(0), midpoint = VoxelFlash_Sample(1);
    VoxelFlashSample edge = VoxelFlash_Sample(VOXEL_FLASH_OUTER);
    assert(center.dark == 0 && center.pool == 1);
    assert(midpoint.dark > 0.49f && midpoint.dark < 0.54f);
    assert(edge.dark == 1 && edge.pool == 0 && edge.amber == 0);
    float previous = 0;
    for (unsigned i = 0; i <= 2000; ++i)
    {
        float d = (float)i / 1000.0f;
        VoxelFlashSample s = VoxelFlash_Sample(d);
        assert(s.dark >= previous && s.dark - previous < 0.002f);
        assert(s.dark >= 0 && s.dark <= 1 && s.pool >= 0 && s.pool <= 1);
        previous = s.dark;
    }
    assert(VoxelFlash_Sample(0.5f).dark > 0.10f); /* no flat bright disc */
    assert(VoxelFlash_Sample(1.5f).dark < 0.90f); /* long feather outside */
    VoxelFlashSample ahead = VoxelFlash_Beam(0.9f, 0.0f);
    assert(ahead.dark < 0.2f);
    assert(VoxelFlash_Beam(0.9f, 0.8f).dark > 0.95f); /* narrow sides */
    assert(VoxelFlash_Beam(-0.9f, 0.0f).dark == 1.0f); /* behind the player */
    assert(VoxelFlash_Beam(-0.3f, 0.0f).dark < 0.35f); /* visible head */
    assert(VoxelFlash_Beam(0.0f, 0.0f).dark < 0.5f); /* visible feet */
    assert(VoxelFlash_Beam(1.9f, 0.0f).dark == 1.0f);
    /* Both the end and sides lose light gradually, rather than forming a
     * bright triangle with a flat edge. */
    assert(VoxelFlash_Beam(1.1f, 0.0f).dark > ahead.dark);
    assert(VoxelFlash_Beam(1.4f, 0.0f).dark > VoxelFlash_Beam(1.1f, 0.0f).dark + 0.2f);
    assert(VoxelFlash_Beam(1.65f, 0.0f).dark > VoxelFlash_Beam(1.4f, 0.0f).dark);
    assert(VoxelFlash_Beam(0.9f, 0.2f).dark < VoxelFlash_Beam(0.9f, 0.4f).dark);
    assert(VoxelFlash_Beam(0.9f, 0.4f).dark < VoxelFlash_Beam(0.9f, 0.7f).dark);
    for (unsigned n = 0; n < 360; ++n)
    {
        float angle = n * 3.14159265359f / 180.0f;
        for (unsigned i = 0; i < 64; ++i)
        {
            float x = 1.96875f, y = (i + 0.5f) / 16.0f - 2.0f;
            float along = x * cosf(angle) + y * sinf(angle);
            float across = -x * sinf(angle) + y * cosf(angle);
            assert(VoxelFlash_Beam(along, across).dark > 0.9999f); /* seamless borders */
        }
    }
    assert(VoxelFlash_LanternMix(24) == 0 && VoxelFlash_LanternMix(72) == 1);
    assert(fabsf(VoxelFlash_LanternMix(48) - 0.5f) < 0.0001f);
    /* The larger flashlight must grow into the lantern without a visible
     * overshoot, including the fully closed darkness used by other scenes. */
    assert(VoxelFlash_VisualRadius(0) == 0);
    assert(VoxelFlash_VisualRadius(12) == 27);
    assert(VoxelFlash_VisualRadius(24) == 54); /* 1.5 times the previous 36 */
    assert(VoxelFlash_VisualRadius(72) == 72);
    assert(VoxelFlash_VisualRadius(100) == 100);
    float lastRadius = VoxelFlash_VisualRadius(24);
    for (unsigned i = 1; i <= 4800; ++i)
    {
        float visualRadius = VoxelFlash_VisualRadius(24.0f + i * 0.01f);
        assert(visualRadius >= lastRadius - 0.00001f);
        assert(visualRadius - lastRadius < 0.011f);
        lastRadius = visualRadius;
    }

    VoxelFlashFacing facing = {0};
    VoxelFlash_StepFacing(&facing, 1, 1); /* south */
    assert(facing.ready && fabsf(facing.x) < 0.0001f && facing.z > 0.999f);
    VoxelFlash_StepFacing(&facing, 4, 2); /* turn east smoothly */
    assert(facing.x > 0 && facing.x < 0.5f && facing.z > 0.8f);
    float firstEyeX = facing.x, firstEyeZ = facing.z;
    VoxelFlash_StepFacing(&facing, 4, 2); /* the second stereo eye */
    assert(firstEyeX == facing.x && firstEyeZ == facing.z);
    for (unsigned frame = 3; frame < 70; ++frame)
        VoxelFlash_StepFacing(&facing, 4, frame);
    assert(facing.x > 0.999f && fabsf(facing.z) < 0.002f);
    VoxelFlash_StepFacing(&facing, 3, 70); /* reverse smoothly */
    assert(facing.x > 0.8f && fabsf(facing.z) > 0.1f);
    VoxelFlash_StepFacing(&facing, 2, 80); /* return after a scene cut */
    assert(fabsf(facing.x) < 0.0001f && facing.z < -0.999f);
    float oldAngle = facing.angle;
    VoxelFlash_StepFacing(&facing, 0, 81); /* unavailable player */
    assert(facing.angle == oldAngle);
    puts("PASS cave light: narrow feathered beam, lantern transition and shared facing");
    return 0;
}
