#include <assert.h>
#include <math.h>
#include <stdio.h>
#include "voxel_dapple.h"

/* An anchored texture coordinate before the common repeat wrapping. */
static void anchored(const VoxelDappleSun *sun, float x, float y, float z, float *u, float *v)
{
    float len = sqrtf(sun->dx * sun->dx + sun->dz * sun->dz);
    float c = sun->dx / len, s = sun->dz / len;
    x += sun->dx * y;
    z += sun->dz * y;
    *u = c * x + s * z - sun->offsetU;
    *v = c * z - s * x - sun->offsetV;
}

static float wrappedDistance(float a, float b, float period)
{
    float delta = fmodf(fabsf(a - b), period);
    return fminf(delta, period - delta);
}

int main(void)
{
    unsigned long total[2] = {0, 0}, edge[2] = {0, 0};
    unsigned different = 0;
    for (unsigned y = 0; y < 128; ++y)
        for (unsigned x = 0; x < 128; ++x)
        {
            int value[2] = {VoxelDapple_Texel(x, y, 128, false),
                            VoxelDapple_Texel(x, y, 128, true)};
            for (unsigned p = 0; p < 2; ++p)
            {
                assert(value[p] == VoxelDapple_Texel(x + 128, y, 128, p != 0));
                assert(value[p] == VoxelDapple_Texel(x, y + 128, 128, p != 0));
                int next = VoxelDapple_Texel(x + 1, y, 128, p != 0);
                int delta = value[p] - next;
                if (delta < 0) delta = -delta;
                assert(delta < 90); /* filtered, without one-pixel salt noise */
                total[p] += value[p];
                edge[p] += (unsigned)delta;
            }
            different += value[0] != value[1];
        }
    assert(different > 8000); /* woods are genuinely a different pattern */
    assert(edge[1] > edge[0]); /* more broken canopy shapes than open sky */
    for (unsigned p = 0; p < 2; ++p)
        assert(total[p] > 90u * 128u * 128u && total[p] < 170u * 128u * 128u);
    assert(VoxelDapple_Texel(0, 0, 0, false) == 0);

    /* The varying breeze is a continuous displacement with a 24-hour
     * repeat, so neither a timer wrap nor a stereo eye can make it jump. */
    VoxelDappleBreeze start = VoxelDapple_Breeze(0.0);
    VoxelDappleBreeze wrap = VoxelDapple_Breeze(86400.0);
    assert(fabsf(start.along - wrap.along) < 0.00001f);
    assert(fabsf(start.across - wrap.across) < 0.00001f);
    VoxelDappleBreeze before = VoxelDapple_Breeze(86399.99);
    assert(fabsf(before.along - start.along) < 0.002f);
    assert(fabsf(before.across - start.across) < 0.002f);
    float minVelocity = 1.0f, maxVelocity = -1.0f;
    for (unsigned i = 0; i < 12000; ++i)
    {
        double t = i * 0.01;
        VoxelDappleBreeze a = VoxelDapple_Breeze(t), b = VoxelDapple_Breeze(t + 0.01);
        assert(fabsf(a.along) <= 0.521f && fabsf(a.across) <= 0.221f);
        assert(fabsf(b.along - a.along) < 0.001f);
        assert(fabsf(b.across - a.across) < 0.001f);
        float velocity = (b.along - a.along) * 100.0f;
        if (velocity < minVelocity) minVelocity = velocity;
        if (velocity > maxVelocity) maxVelocity = velocity;
    }
    assert(maxVelocity - minVelocity > 0.08f);

    VoxelDappleSun sun = {0};
    const float x = 85.0f, y = 2.0f, z = -30.0f;
    VoxelDapple_SunStep(&sun, -0.7f, 0.45f, x, y, z, 0.0, false);
    float u, v, originalU, originalV;
    anchored(&sun, x, y, z, &originalU, &originalV);
    for (unsigned i = 1; i <= 1200; ++i)
    {
        float previous = sun.dx;
        VoxelDapple_SunStep(&sun, 0.7f, 0.5f, x + 10.0f, y, z + 10.0f, i / 60.0, false);
        /* It captures the world point when the target changes, then keeps
         * that anchor fixed even if the player walks or the camera moves. */
        if (i == 1)
            anchored(&(VoxelDappleSun){.dx = -0.7f, .dz = 0.45f},
                     x + 10.0f, y, z + 10.0f, &originalU, &originalV);
        anchored(&sun, x + 10.0f, y, z + 10.0f, &u, &v);
        assert(fabsf(u - originalU) < 0.001f && fabsf(v - originalV) < 0.001f);
        assert(sun.dx >= previous && sun.dx - previous < 0.02f);
    }
    assert(fabsf(sun.dx - 0.7f) < 0.001f);
    /* A cut and a clock reset both start directly at the new direction. */
    VoxelDapple_SunStep(&sun, -1.0f, 0.4f, 0, 0, 0, 21.0, true);
    assert(sun.dx == -1.0f && sun.offsetU == 0.0f && sun.offsetV == 0.0f);
    VoxelDapple_SunStep(&sun, 0.5f, 0.6f, 0, 0, 0, 0.0, false);
    assert(sun.dx == 0.5f && sun.dz == 0.6f);

    /* At large coordinates the re-anchoring offsets are reduced by common
     * texture repeats. The visible pattern must survive for both profiles. */
    VoxelDapple_SunStep(&sun, -1.0f, 0.4f, 6000, 2, 6000, 0.0, true);
    anchored(&sun, 6000, 2, 6000, &originalU, &originalV);
    for (unsigned i = 1; i <= 1200; ++i)
    {
        VoxelDapple_SunStep(&sun, 1.0f, 0.5f, 6000, 2, 6000, i / 60.0, false);
        anchored(&sun, 6000, 2, 6000, &u, &v);
        assert(wrappedDistance(u, originalU, 32.0f) < 0.03f);
        assert(wrappedDistance(u, originalU, 18.0f) < 0.03f);
        assert(wrappedDistance(v, originalV, 32.0f * 0.7f) < 0.03f);
        assert(wrappedDistance(v, originalV, 18.0f * 0.7f) < 0.03f);
        assert(fabsf(sun.offsetU) <= 1024.0f && fabsf(sun.offsetV) <= 1024.0f);
    }
    puts("PASS sunlight: seamless patterns, breeze and anchored sun transitions");
    return 0;
}
