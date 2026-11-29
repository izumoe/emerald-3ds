#ifndef CTR_ONLINE_H
#define CTR_ONLINE_H

#include <stdint.h>
#include "3ds_local.h"

/* The prototype accepts a numeric IPv4 address. TLS authenticates serverName,
 * using the configured PEM or DER root CA.
 * insecureLoopback is explicitly for local development, restricted to 127/8. */
struct OnlineLinkConfig
{
    char host[128];
    char serverName[128];
    char caPath[256];
    char code[9];
    uint16_t port;
    uint8_t action; /* 0 creates a room, 1 joins code */
    uint8_t capacity; /* battle activity 2: 2; presence activity 7: view limit 40 */
    uint8_t insecureLoopback;
    uint32_t rules;
};

enum OnlineLinkError
{
    ONLINE_LINK_ERROR_NONE,
    ONLINE_LINK_ERROR_CONFIG,
    ONLINE_LINK_ERROR_CONNECT,
    ONLINE_LINK_ERROR_TLS,
    ONLINE_LINK_ERROR_TIMEOUT,
    ONLINE_LINK_ERROR_PROTOCOL,
    ONLINE_LINK_ERROR_DISCONNECTED,
    ONLINE_LINK_ERROR_QUEUE,
    ONLINE_LINK_ERROR_OTHER_BUILD,
    ONLINE_LINK_ERROR_ROOM,
    ONLINE_LINK_ERROR_RULES,
    ONLINE_LINK_ERROR_CANCELLED
};

void OnlineLink_Init(const uint8_t buildId[32]);
void OnlineLink_Shutdown(void);
uint8_t OnlineLink_Enabled(void);
/* Returns 1 on success; configuration cannot change during a session. */
int OnlineLink_Configure(const struct OnlineLinkConfig *config);
void OnlineLink_StartSession(uint8_t kind);
void OnlineLink_LeaveSession(void);
uint8_t OnlineLink_GetSession(void);
uint8_t OnlineLink_GetSessionKind(void);
uint8_t OnlineLink_InSession(void);
uint16_t OnlineLink_MyId(void);
uint32_t OnlineLink_Generation(void);
int OnlineLink_GetPeers(struct LocalPeer *out, int max);
void OnlineLink_SetAdvert(uint8_t hosting, uint8_t nextSlot, const uint8_t *data);
void OnlineLink_Send(uint16_t dest, const void *data, uint32_t len);
uint8_t OnlineLink_PollEvent(struct LocalEvent *ev);
void OnlineLink_GetRoomCode(char out[9]);
uint8_t OnlineLink_LastError(void);

/* Shared overworld snapshots are opaque wire data, not game structures.
 * Only activity 7 accepts them. GetPresence returns the latest snapshot for
 * each current peer; disconnected peers disappear immediately. */
struct OnlinePresencePeer
{
    uint16_t id;
    uint8_t data[20];
    uint32_t receivedMs;
};
int OnlineLink_SetPresence(const uint8_t data[20]);
int OnlineLink_GetPresence(struct OnlinePresencePeer *out, int max);
/* Same monotonic clock used by OnlinePresencePeer.receivedMs. */
uint32_t OnlineLink_Milliseconds(void);

#endif
