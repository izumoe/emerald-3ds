#include "3ds_avatar_palette.h"
#include <string.h>

#define RGB555(r,g,b) ((uint16_t)((r) | ((g) << 5) | ((b) << 10)))

/* Indices10/11 are green fabric (cap/headband, pack and trim);12/13 are
 * red fabric. These roles are shared by Brendan and May's original walking,
 * running, bike and surfing rider pictures. Do not remap skin1..4, Brendan's
 * dark cap/eye shades5..8, May's brown hair7/8, white14 or black outline15.
 * Mounts and other game objects must keep their original palette. */
static const uint16_t sClothing[3][4] = {
    /* Ocean: blue fabric with lighter turquoise accents. */
    {RGB555(8,21,26), RGB555(3,13,20), RGB555(16,27,28), RGB555(7,20,23)},
    /* Sunset: golden trim with warm coral fabric. */
    {RGB555(31,23,10), RGB555(25,15,5), RGB555(28,12,14), RGB555(21,7,11)},
    /* Plum: lilac trim and deep berry fabric. */
    {RGB555(24,17,29), RGB555(16,10,23), RGB555(24,11,22), RGB555(16,6,16)}
};

static unsigned FadeComponent(unsigned component, unsigned black, unsigned white)
{
    /* Palette fades are affine RGB blends. Original slots14/15 are pure
     * white/black in both trainers, so their current endpoints reproduce
     * darken, whiten and colored fades without touching the global palette. */
    return (black * (31u - component) + white * component + 15u) / 31u;
}

void CtrAvatarPalette_Apply(uint16_t out[16], const uint16_t source[16],
                            uint8_t avatar, uint8_t palette)
{
    uint16_t black, white;
    if (out == NULL || source == NULL) return;
    memmove(out, source, 16 * sizeof(*out));
    if (avatar > 1 || palette == 0 || palette > 3) return;
    black = source[15];
    white = source[14];
    for (unsigned i = 0; i < 4; ++i)
    {
        uint16_t target = sClothing[palette - 1][i];
        unsigned r = FadeComponent(target & 31u, black & 31u, white & 31u);
        unsigned g = FadeComponent((target >> 5) & 31u, (black >> 5) & 31u, (white >> 5) & 31u);
        unsigned b = FadeComponent((target >> 10) & 31u, (black >> 10) & 31u, (white >> 10) & 31u);
        out[10 + i] = RGB555(r,g,b) | (source[10 + i] & 0x8000u);
    }
}
