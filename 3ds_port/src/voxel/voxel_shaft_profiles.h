/* Authored sunlight shafts, in the map's local tile coordinates.
 * The ends are suggestions of openings, not simulated light sources: they
 * are depth-tested against geometry but do not trace a path back to the sky. */
#ifndef VOXEL_SHAFT_PROFILES_H
#define VOXEL_SHAFT_PROFILES_H

#include <stddef.h>

typedef struct
{
    float x, z, height, width, leanX, leanZ, strength;
} VoxelShaft;

typedef struct
{
    int group, map;
    int forest;
    float brightness;
    const VoxelShaft *shafts;
    size_t count;
} VoxelShaftProfile;

static const VoxelShaft kShaftSteven[] = {
    {6.0f, 4.8f, 3.4f, 0.75f, -0.55f, -0.35f, 0.32f},
};
static const VoxelShaft kShaftTunnel[] = {
    {8.5f, 5.5f, 3.6f, 0.70f, -0.45f, -0.30f, 0.28f},
    {21.5f, 5.5f, 3.8f, 0.80f, -0.45f, -0.30f, 0.25f},
    {30.0f, 9.0f, 3.6f, 0.65f, -0.45f, -0.30f, 0.22f},
};
static const VoxelShaft kShaftWoods[] = {
    {15.0f, 35.0f, 5.0f, 0.85f, -0.8f, -0.5f, 0.34f},
    {18.0f, 33.0f, 4.5f, 0.65f, -0.8f, -0.5f, 0.31f},
    {21.5f, 28.0f, 4.8f, 0.85f, -0.8f, -0.5f, 0.35f},
    {25.5f, 24.0f, 4.6f, 0.75f, -0.8f, -0.5f, 0.32f},
    {22.5f, 25.0f, 4.5f, 0.75f, -0.8f, -0.5f, 0.32f},
    {27.0f, 22.0f, 4.5f, 0.70f, -0.8f, -0.5f, 0.30f},
    {17.0f, 24.0f, 4.7f, 0.85f, -0.8f, -0.5f, 0.34f},
    {13.5f, 19.0f, 4.6f, 0.70f, -0.8f, -0.5f, 0.30f},
    {9.5f, 15.0f, 4.8f, 0.80f, -0.8f, -0.5f, 0.32f},
    {11.0f, 9.5f, 4.6f, 0.70f, -0.8f, -0.5f, 0.31f},
    {16.5f, 7.5f, 5.0f, 0.85f, -0.8f, -0.5f, 0.35f},
    {31.0f, 6.5f, 4.7f, 0.75f, -0.8f, -0.5f, 0.32f},
    {35.0f, 22.5f, 4.7f, 0.75f, -0.8f, -0.5f, 0.31f},
    {34.5f, 31.0f, 4.6f, 0.80f, -0.8f, -0.5f, 0.32f},
};

/* At the wooded north and south approaches to Petalburg Woods. The shafts
 * land on walkable grass and path just outside the modeled tree line. */
static const VoxelShaft kShaftRoute104[] = {
    {10.5f, 26.1f, 4.1f, 0.65f, -0.70f, -0.45f, 0.27f},
    {13.5f, 26.3f, 4.4f, 0.65f, -0.75f, -0.48f, 0.29f},
    {17.5f, 26.2f, 4.6f, 0.70f, -0.78f, -0.50f, 0.28f},
    {21.5f, 26.1f, 4.2f, 0.60f, -0.71f, -0.46f, 0.27f},
    {25.5f, 26.3f, 4.5f, 0.70f, -0.77f, -0.50f, 0.29f},
    {29.5f, 26.1f, 4.3f, 0.60f, -0.73f, -0.47f, 0.27f},
    {10.5f, 41.4f, 4.3f, 0.60f, -0.73f, -0.47f, 0.27f},
    {13.5f, 42.4f, 4.5f, 0.70f, -0.77f, -0.49f, 0.30f},
    {16.5f, 42.3f, 4.4f, 0.65f, -0.75f, -0.48f, 0.28f},
    {19.5f, 42.5f, 4.6f, 0.70f, -0.78f, -0.50f, 0.30f},
    {23.5f, 42.5f, 4.2f, 0.60f, -0.71f, -0.46f, 0.27f},
    {25.5f, 43.5f, 4.5f, 0.65f, -0.77f, -0.49f, 0.28f},
};

/* The wooded western clearing and the southern canopy island. Route 119's
 * ordinary rain cycle still decides whether these fair-weather shafts show. */
static const VoxelShaft kShaftRoute119[] = {
    {7.5f, 63.5f, 4.8f, 0.70f, -0.82f, -0.53f, 0.32f},
    {8.5f, 66.0f, 4.6f, 0.65f, -0.78f, -0.51f, 0.30f},
    {9.5f, 68.5f, 4.8f, 0.70f, -0.82f, -0.53f, 0.32f},
    {10.5f, 71.0f, 4.5f, 0.60f, -0.77f, -0.50f, 0.30f},
    {9.0f, 74.0f, 4.7f, 0.70f, -0.80f, -0.52f, 0.32f},
    {8.0f, 77.0f, 4.6f, 0.65f, -0.78f, -0.51f, 0.29f},
    {15.5f, 116.5f, 4.5f, 0.65f, -0.77f, -0.50f, 0.29f},
    {18.5f, 118.5f, 4.8f, 0.70f, -0.82f, -0.53f, 0.31f},
    {23.5f, 119.5f, 4.5f, 0.65f, -0.77f, -0.50f, 0.30f},
    {26.5f, 122.5f, 4.8f, 0.70f, -0.82f, -0.53f, 0.31f},
    {29.0f, 124.5f, 4.5f, 0.65f, -0.77f, -0.50f, 0.29f},
    {31.5f, 129.5f, 4.7f, 0.70f, -0.80f, -0.52f, 0.30f},
    {13.0f, 125.0f, 4.6f, 0.65f, -0.78f, -0.51f, 0.29f},
};

/* Emerald map IDs: group 24 has the caves and woods, group 0 the routes. */
static const VoxelShaftProfile kShaftProfiles[] = {
    {24, 10, 0, 1.0f, kShaftSteven, sizeof(kShaftSteven) / sizeof(kShaftSteven[0])},
    {24, 4, 0, 1.0f, kShaftTunnel, sizeof(kShaftTunnel) / sizeof(kShaftTunnel[0])},
    {24, 11, 1, 2.5f, kShaftWoods, sizeof(kShaftWoods) / sizeof(kShaftWoods[0])},
    {0, 19, 0, 1.6f, kShaftRoute104, sizeof(kShaftRoute104) / sizeof(kShaftRoute104[0])},
    {0, 34, 0, 1.9f, kShaftRoute119, sizeof(kShaftRoute119) / sizeof(kShaftRoute119[0])},
};

static inline const VoxelShaftProfile *VoxelShaft_Profile(int group, int map)
{
    for (size_t i = 0; i < sizeof(kShaftProfiles) / sizeof(kShaftProfiles[0]); ++i)
        if (kShaftProfiles[i].group == group && kShaftProfiles[i].map == map)
            return &kShaftProfiles[i];
    return NULL;
}

#endif
