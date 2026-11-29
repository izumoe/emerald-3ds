/* Exercise the real runtime's map placement at walkable Fortree-area seams. */
#include <math.h>
#include <stdio.h>
#include "voxel_relief.h"

const VoxelMapInstance *VoxelWorld_GetInstanceAt(int x, int y)
{ (void)x; (void)y; return NULL; }

typedef struct {
    const char *name;
    int a, aw, ah, b, bw, bh, dy;
    /* A's walkable seam rows, determined from the original map collision. */
    const int *rows;
    unsigned count;
} Seam;

int main(void)
{
    static const int r119[] = {6,7,8,9,10};
    static const int r120[] = {7,8,9,10};
    static const int r121[] = {86,87,88,89,90,91,92,93,99};
    static const int lily[] = {5,6,7};
    static const int sea[] = {0,1,2,3,4,5,6,10,11,12,13,14,15,16,17,
                              21,22,23,24,25,26,27,28,29,30,31,32,33,
                              34,35,36,37,38,39};
#define N(a) ((unsigned)(sizeof(a) / sizeof((a)[0])))
    static const Seam seams[] = {
        {"119 -> Fortree",35,40,140,5,40,20,0,r119,N(r119)},
        {"Fortree -> 120",5,40,20,36,40,100,0,r120,N(r120)},
        {"120 -> 121",36,40,100,37,80,20,80,r121,N(r121)},
        {"121 -> Lilycove",37,80,20,6,80,40,-10,lily,N(lily)},
        {"Lilycove -> 124",6,80,40,40,80,80,-10,sea,N(sea)}
    };
    if (!VoxelRelief_Init()) return 1;
    for (unsigned i = 0; i < N(seams); ++i) {
        const Seam *s = &seams[i];
        VoxelMapInstance a = {0}, b = {0};
        a.layoutId=s->a; a.width=s->aw; a.height=s->ah;
        b.layoutId=s->b; b.width=s->bw; b.height=s->bh;
        b.originX=s->aw; b.originY=s->dy;
        int step=VoxelRelief_SeamStep(&a,&b);
        if (step != -VoxelRelief_SeamStep(&b,&a)) {
            fprintf(stderr,"%s: seam direction disagrees\n",s->name); return 1;
        }
        b.lift=step;
        for (unsigned j = 0; j < s->count; ++j) {
            int y=s->rows[j];
            const int16_t *ga=VoxelRelief_Cell(&a,s->aw-1,y);
            const int16_t *gb=VoxelRelief_Cell(&b,s->aw,y);
            float ah=VoxelRelief_Base(&a)*16.0f+(ga ? ga[14] : 0);
            float bh=VoxelRelief_Base(&b)*16.0f+(gb ? gb[10] : 0);
            if (fabsf(ah-bh)>1.0f) {
                fprintf(stderr,"%s row %d: %.1f vs %.1f px\n",s->name,y,ah,bh); return 1;
            }
        }
        printf("%s: %u walkable crossings align (lift %+d px)\n",s->name,s->count,step);
    }
    VoxelRelief_Shutdown();
    return 0;
}
