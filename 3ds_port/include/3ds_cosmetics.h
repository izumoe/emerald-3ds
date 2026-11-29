#ifndef CTR_COSMETICS_H
#define CTR_COSMETICS_H

#include <stdint.h>
struct OnlineLinkConfig;

#define CTR_COSMETICS_COUNT 4
#define CTR_COSMETICS_VERSION 1
enum CtrCosmeticsStatus {
    CTR_COSMETICS_OFFLINE,
    CTR_COSMETICS_CONNECTING,
    CTR_COSMETICS_READY,
    CTR_COSMETICS_SAVING,
    CTR_COSMETICS_UNAVAILABLE,
    CTR_COSMETICS_ERROR
};

/* Main-thread profile preparation and durable storage, separate from game saves.
 * Failure disables profile requests; it never prevents world exploration. */
int CtrCosmetics_Prepare(const struct OnlineLinkConfig *config);
void CtrCosmetics_Frame(void);
uint8_t CtrCosmetics_Status(void);
const char *CtrCosmetics_StatusText(void);
uint8_t CtrCosmetics_Equipped(void);
uint32_t CtrCosmetics_Owned(void);
uint32_t CtrCosmetics_Generation(void);
uint8_t CtrCosmetics_Equip(uint8_t palette);
void CtrCosmetics_Preview(uint8_t palette);
void CtrCosmetics_ClearPreview(void);
uint8_t CtrCosmetics_DisplayPalette(void);
const char *CtrCosmetics_Name(uint8_t palette);

#endif
