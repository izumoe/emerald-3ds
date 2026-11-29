#ifndef CTR_NEARBY_H
#define CTR_NEARBY_H
#include "3ds_local.h"

/* At start and exit. Nothing uses the wireless until a session starts. */
void NearbyLink_Init(void);
void NearbyLink_Shutdown(void);
uint8_t NearbyLink_Enabled(void);     /* the adapter is there (always, once set up) */
uint16_t NearbyLink_MyId(void);       /* our id in the session; 0 if not in one */
uint32_t NearbyLink_Generation(void); /* changes with every session */
/* Our adapter's broadcast while hosting (data NULL: none). */
void NearbyLink_SetAdvert(uint8_t hosting, uint8_t nextSlot, const uint8_t *data);
int NearbyLink_GetPeers(struct LocalPeer *out, int max);
void NearbyLink_Send(uint16_t dest, const void *data, uint32_t len);
uint8_t NearbyLink_PollEvent(struct LocalEvent *ev);
uint32_t NearbyLink_Milliseconds(void);

/* Sessions. NearbyLink_StartSession leaves the current one and joins the
 * nearby session of that kind (LOCAL_KIND_*), or hosts one if there is none;
 * NearbyLink_GetSession says how that went (LOCAL_SESSION_*). */
void NearbyLink_StartSession(uint8_t kind);
void NearbyLink_LeaveSession(void);
uint8_t NearbyLink_GetSession(void);
uint8_t NearbyLink_GetSessionKind(void);
uint8_t NearbyLink_InSession(void); /* in a session, or looking for one */
/* The system is going to sleep (the lid closed): the session is left now,
 * waiting a moment for it to be, so the others see the link end at once
 * rather than a partner gone silent. */
void NearbyLink_LeaveBeforeSleep(void);
/* And it woke: the wireless service is started again for the next session. */
void NearbyLink_AfterWake(void);

#endif
