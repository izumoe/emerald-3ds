/* Clothing-only RGB555 recoloring for the original Emerald trainer artwork. */
#ifndef CTR_AVATAR_PALETTE_H
#define CTR_AVATAR_PALETTE_H

#include <stdint.h>

/* avatar:0 Brendan,1 May. palette:0 original,1 Ocean,2 Sunset,3 Plum.
 * Supports in-place use. Unknown IDs copy the source unchanged. Skin, hair,
 * eyes, whites and outlines are always copied exactly. Source white/black
 * endpoints carry the game's palette fade into the replacement clothing. */
void CtrAvatarPalette_Apply(uint16_t out[16], const uint16_t source[16],
                            uint8_t avatar, uint8_t palette);

#endif
