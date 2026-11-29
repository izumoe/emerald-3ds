/* Shared overworld presence. The game and renderer stay on the main thread;
 * the existing TLS worker owns all network I/O. */
#include "3ds_presence.h"
#include "3ds_local.h"
#include "3ds_online.h"
#include "3ds_online_config.h"
#include "3ds_online_protocol.h"
#include "3ds_online_ui.h"
#include "3ds_cosmetics.h"
#include <stdio.h>
#include <string.h>

#ifdef CTR_PRESENCE_HOST_TEST
extern FILE *CtrPresenceTest_OpenConfig(void);
extern bool CtrPresenceTest_Capture(CtrPresenceState *out);
extern void CtrPresenceTest_Preload(void);
#define OpenConfig() CtrPresenceTest_OpenConfig()
#define Capture(out) CtrPresenceTest_Capture(out)
#define Preload() CtrPresenceTest_Preload()
#define PRESENCE_DATA_DIR ""
#else
#include "3ds_data.h"
#include "3ds_platform.h"
extern bool VoxelEntities_CapturePresence(struct CtrPresenceState *out);
extern void VoxelEntities_PreloadPresence(void);
#define OpenConfig() CtrFs_OpenData("online.ini", "r")
#define Capture(out) VoxelEntities_CapturePresence(out)
#define Preload() VoxelEntities_PreloadPresence()
#define PRESENCE_DATA_DIR CTR_DATA_DIR
#endif

#define SEND_INTERVAL_MS 100u
#define IDLE_INTERVAL_MS 1000u
#define STALE_MS 3000u

struct Remote {
    uint16_t id;
    CtrPresenceState state;
    uint32_t receivedMs, blendStart, blendMs;
    float fromX, fromY, toX, toY;
    bool seen;
    uint8_t palette;
};
static struct Remote sPeers[CTR_PRESENCE_MAX_PEERS];
static CtrPresenceState sLocal;
static enum CtrPresenceStatus sStatus;
static uint32_t sSequence, sSentAt;
static uint8_t sLastWire[20];
static bool sSent;
static const char *sError;

static uint32_t Read32(const uint8_t *p)
{
    return (uint32_t)p[0] << 24 | (uint32_t)p[1] << 16 | (uint32_t)p[2] << 8 | p[3];
}
static int32_t Signed32(const uint8_t *p)
{
    uint32_t n = Read32(p);
    return (int32_t)((int64_t)n - ((n & 0x80000000u) ? 4294967296LL : 0));
}
static void Write32(uint8_t *p, uint32_t n)
{
    p[0] = n >> 24; p[1] = n >> 16; p[2] = n >> 8; p[3] = n;
}
static void Encode(uint8_t out[20], const CtrPresenceState *state)
{
    Write32(out, state->sequence);
    out[4] = state->mapGroup; out[5] = state->mapNum;
    out[6] = state->elevation; out[7] = state->facing;
    Write32(out + 8, (uint32_t)state->xQ8); Write32(out + 12, (uint32_t)state->yQ8);
    out[16] = state->avatar; out[17] = state->motion;
    out[18] = state->visible; out[19] = 0;
}
static void Decode(CtrPresenceState *out, const uint8_t data[20])
{
    out->sequence = Read32(data);
    out->mapGroup = data[4]; out->mapNum = data[5];
    out->elevation = data[6]; out->facing = data[7];
    out->xQ8 = Signed32(data + 8); out->yQ8 = Signed32(data + 12);
    out->avatar = data[16]; out->motion = data[17]; out->visible = data[18];
}
static void Position(const struct Remote *peer, uint32_t now, float *x, float *y)
{
    float t = peer->blendMs ? (float)(uint32_t)(now - peer->blendStart) / peer->blendMs : 1.0f;
    if (t > 1.0f) t = 1.0f;
    *x = peer->fromX + (peer->toX - peer->fromX) * t;
    *y = peer->fromY + (peer->toY - peer->fromY) * t;
}
static void ClearPeers(void)
{
    memset(sPeers, 0, sizeof(sPeers));
    memset(&sLocal, 0, sizeof(sLocal));
    sSent = false;
}
static int Start(uint8_t action, const char *code)
{
    struct OnlineLinkConfig config;
    CtrPresenceState state = {0};
    char normalized[9] = {0};
    FILE *file;
    if (CtrPresence_Active()) return 0;
    sError = NULL;
    if (LocalLink_InSession()) { sError = "Leave the link activity first."; goto failed; }
    if (!Capture(&state) || !state.visible) { sError = "Join while exploring the field."; goto failed; }
    if (action && !CtrOnlineUi_NormalizeRoomCode(normalized, code))
    { sError = "Enter the eight-character code."; goto failed; }
    file = OpenConfig();
    int configured = OnlineLink_ReadConfig(file, PRESENCE_DATA_DIR, &config);
    if (file) fclose(file);
    if (!configured) { sError = "Configure online.ini first."; goto failed; }
    config.action = action;
    config.capacity = ONLINE_OVERWORLD_VIEW_MAX;
    config.rules = 0;
    config.cosmetics = 1;
    memcpy(config.code, normalized, sizeof(config.code));
    if (!LocalLink_ReservePresence()) { sError = "The network is still busy."; goto failed; }
    if (!OnlineLink_Configure(&config))
    {
        LocalLink_ReleasePresence();
        sError = "Cannot configure the connection.";
        goto failed;
    }
    CtrCosmetics_Prepare(&config);
    ClearPeers();
    Preload();
    sLocal = state;
    sSequence = 0;
    sStatus = CTR_PRESENCE_CONNECTING;
    OnlineLink_StartSession(ONLINE_ACTIVITY_OVERWORLD);
    return 1;
failed:
    sStatus = CTR_PRESENCE_ERROR;
    return 0;
}
int CtrPresence_Create(void) { return Start(0, NULL); }
int CtrPresence_Join(const char *code) { return Start(1, code); }
bool CtrPresence_Active(void)
{
    return sStatus == CTR_PRESENCE_CONNECTING || sStatus == CTR_PRESENCE_CONNECTED
        || sStatus == CTR_PRESENCE_LEAVING;
}
enum CtrPresenceStatus CtrPresence_Status(void) { return sStatus; }
void CtrPresence_GetRoomCode(char out[9])
{
    if (!out) return;
    if (CtrPresence_Active()) OnlineLink_GetRoomCode(out); else out[0] = 0;
}
const char *CtrPresence_GetErrorText(void)
{
    return sError ? sError : LocalLink_OnlineErrorText();
}
void CtrPresence_Leave(void)
{
    if (!CtrPresence_Active()) { sStatus = CTR_PRESENCE_OFF; sError = NULL; return; }
    sStatus = CTR_PRESENCE_LEAVING;
    OnlineLink_LeaveSession();
    ClearPeers();
}
static void Receive(uint32_t now)
{
    struct OnlinePresencePeer incoming[CTR_PRESENCE_MAX_PEERS];
    int count = OnlineLink_GetPresence(incoming, CTR_PRESENCE_MAX_PEERS);
    /* Retire interest departures before allocating newcomers, including a
     * complete forty-peer replacement within a single game frame. */
    for (unsigned i = 0; i < CTR_PRESENCE_MAX_PEERS; ++i)
    {
        bool present = false;
        for (int j = 0; j < count; ++j)
            if (sPeers[i].id == incoming[j].id) { present = true; break; }
        if (!present) memset(&sPeers[i], 0, sizeof(sPeers[i]));
        sPeers[i].seen = false;
    }
    for (int i = 0; i < count; ++i)
    {
        struct Remote *peer = NULL;
        CtrPresenceState state;
        Decode(&state, incoming[i].data);
        for (unsigned j = 0; j < CTR_PRESENCE_MAX_PEERS; ++j)
            if (sPeers[j].id == incoming[i].id) { peer = &sPeers[j]; break; }
        if (!peer)
            for (unsigned j = 0; j < CTR_PRESENCE_MAX_PEERS; ++j)
                if (!sPeers[j].id) { peer = &sPeers[j]; break; }
        if (!peer) continue;
        peer->seen = true;
        peer->palette = incoming[i].palette;
        if (peer->id && peer->state.sequence == state.sequence)
        { peer->receivedMs = incoming[i].receivedMs; continue; }
        float x = state.xQ8 / 256.0f, y = state.yQ8 / 256.0f;
        float oldX, oldY;
        Position(peer, now, &oldX, &oldY);
        bool snap = !peer->id || !peer->state.visible || !state.visible
                 || peer->state.mapGroup != state.mapGroup || peer->state.mapNum != state.mapNum
                 || peer->state.elevation != state.elevation
                 || (x - oldX) * (x - oldX) + (y - oldY) * (y - oldY) > 9.0f;
        uint32_t interval = incoming[i].receivedMs - peer->receivedMs;
        peer->blendMs = snap ? 0 : interval < 70 ? 70 : interval > 250 ? 250 : interval;
        peer->fromX = snap ? x : oldX; peer->fromY = snap ? y : oldY;
        peer->toX = x; peer->toY = y; peer->blendStart = now;
        peer->id = incoming[i].id; peer->state = state; peer->receivedMs = incoming[i].receivedMs;
    }
    for (unsigned i = 0; i < CTR_PRESENCE_MAX_PEERS; ++i)
        if (!sPeers[i].seen) memset(&sPeers[i], 0, sizeof(sPeers[i]));
}
void CtrPresence_Frame(void)
{
    CtrCosmetics_Frame();
    if (!CtrPresence_Active()) return;
    uint8_t session = OnlineLink_GetSession();
    if (session != 1 && session != 2) /* LOCAL_SESSION_SEARCHING / IN */
    {
        bool failed = sStatus != CTR_PRESENCE_LEAVING && OnlineLink_LastError() != ONLINE_LINK_ERROR_NONE;
        sStatus = failed ? CTR_PRESENCE_ERROR : CTR_PRESENCE_OFF;
        ClearPeers();
        LocalLink_ReleasePresence();
        return;
    }
    if (sStatus == CTR_PRESENCE_LEAVING || session != 2) return;
    sStatus = CTR_PRESENCE_CONNECTED;
    uint32_t now = OnlineLink_Milliseconds();
    CtrPresenceState state = {0};
    if (!Capture(&state)) state.visible = 0;
    if (state.facing < 1 || state.facing > 4) state.facing = 1;
    sLocal = state;
    uint8_t wire[20];
    state.sequence = sSequence;
    Encode(wire, &state);
    bool changed = !sSent || memcmp(wire + 4, sLastWire + 4, 16) != 0;
    if (!sSent || (uint32_t)(now - sSentAt) >= (changed ? SEND_INTERVAL_MS : IDLE_INTERVAL_MS))
    {
        state.sequence = ++sSequence;
        Encode(wire, &state);
        if (OnlineLink_SetPresence(wire))
        { memcpy(sLastWire, wire, sizeof(wire)); sSentAt = now; sSent = true; }
    }
    Receive(now);
}
int CtrPresence_GetPeers(CtrPresencePeer *out, int max)
{
    int count = 0;
    if (!out || max <= 0 || sStatus != CTR_PRESENCE_CONNECTED || !sLocal.visible) return 0;
    uint32_t now = OnlineLink_Milliseconds();
    for (unsigned i = 0; i < CTR_PRESENCE_MAX_PEERS && count < max; ++i)
    {
        const struct Remote *peer = &sPeers[i];
        if (!peer->id || !peer->state.visible || now - peer->receivedMs > STALE_MS
         || peer->state.mapGroup != sLocal.mapGroup || peer->state.mapNum != sLocal.mapNum) continue;
        out[count].id = peer->id; out[count].state = peer->state;
        out[count].palette = peer->palette;
        Position(peer, now, &out[count].x, &out[count].y);
        ++count;
    }
    return count;
}
unsigned CtrPresence_NearbyCount(void)
{
    CtrPresencePeer peers[CTR_PRESENCE_MAX_PEERS];
    return (unsigned)CtrPresence_GetPeers(peers, CTR_PRESENCE_MAX_PEERS);
}
