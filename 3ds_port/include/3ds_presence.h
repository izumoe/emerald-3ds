#ifndef CTR_PRESENCE_H
#define CTR_PRESENCE_H

#include <stdbool.h>
#include <stdint.h>

/* Main-thread world presence. Logical map coordinates are Q8 tile origins;
 * the renderer applies the same foot, terrain and bridge offsets as locals.
 * These records never change the game's NPCs, story flags or save data. */
#define CTR_PRESENCE_MAX_PEERS 40
typedef struct CtrPresenceState {
    uint32_t sequence;
    int32_t xQ8, yQ8;
    uint8_t mapGroup, mapNum, elevation, facing, avatar, motion, visible;
} CtrPresenceState;

typedef struct CtrPresencePeer {
    uint16_t id;
    uint8_t palette;
    CtrPresenceState state;
    float x, y; /* interpolated map-local tile origins */
} CtrPresencePeer;

enum CtrPresenceStatus {
    CTR_PRESENCE_OFF,
    CTR_PRESENCE_CONNECTING,
    CTR_PRESENCE_CONNECTED,
    CTR_PRESENCE_LEAVING,
    CTR_PRESENCE_ERROR
};

int CtrPresence_Create(void);
int CtrPresence_Join(const char *code);
void CtrPresence_Leave(void);
void CtrPresence_Frame(void);
bool CtrPresence_Active(void);
enum CtrPresenceStatus CtrPresence_Status(void);
void CtrPresence_GetRoomCode(char out[9]);
const char *CtrPresence_GetErrorText(void);
unsigned CtrPresence_NearbyCount(void);
int CtrPresence_GetPeers(CtrPresencePeer *out, int max);

#endif
