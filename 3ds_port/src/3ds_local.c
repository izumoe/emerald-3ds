/* Select one transport for the game's existing Wireless Adapter interface. */
#include "3ds_local.h"
#include "3ds_nearby.h"
#include "3ds_online.h"
#include "3ds_online_config.h"
#include <string.h>
#ifdef CTR_LINK_HOST_TEST
extern uint32_t LinkTest_Milliseconds(void);
extern FILE *CtrFs_OpenAsset(const char *path);
extern FILE *CtrFs_OpenData(const char *path, const char *mode);
#define LINK_DATA_DIR ""
#else
#include <3ds.h>
#include "3ds_platform.h"
#include "3ds_data.h"
#define LINK_DATA_DIR CTR_DATA_DIR
#endif

static uint8_t sOnline, sInitialized, sConfigError, sPresence;
static uint32_t sGeneration = 1, sObservedGeneration;

static uint32_t BackendGeneration(void)
{
    return sOnline ? OnlineLink_Generation() : NearbyLink_Generation();
}

static int ReadBuildId(uint8_t out[32])
{
    FILE *f = CtrFs_OpenAsset("engine/build_id.bin");
    size_t n = f ? fread(out, 1, 32, f) : 0;
    uint8_t any = 0;
    if (f) fclose(f);
    if (n != 32) return 0;
    for (unsigned i = 0; i < 32; ++i) any |= out[i];
    return any != 0;
}

void LocalLink_Init(void)
{
    if (sInitialized) return;
    sOnline = 0;
    NearbyLink_Init();
    sInitialized = NearbyLink_Enabled();
    sObservedGeneration = BackendGeneration();
    ++sGeneration;
}

void LocalLink_Shutdown(void)
{
    if (!sInitialized) return;
    if (sOnline) OnlineLink_Shutdown(); else NearbyLink_Shutdown();
    if (sOnline ? OnlineLink_Enabled() : NearbyLink_Enabled()) return;
    sInitialized = 0;
    sPresence = 0;
    ++sGeneration;
}

int LocalLink_SetOnline(uint8_t on)
{
    uint8_t build[32];
    on = on != 0;
    if (!sInitialized) LocalLink_Init();
    if (on == sOnline) return sInitialized != 0;
    if (sPresence) return 0;
    if (LocalLink_InSession()) return 0;
    if (on && !ReadBuildId(build)) { sConfigError = 1; return 0; }
    if (sOnline)
    {
        OnlineLink_Shutdown();
        if (OnlineLink_Enabled()) return 0;
    }
    else
    {
        NearbyLink_Shutdown();
        if (NearbyLink_Enabled()) return 0;
    }
    sOnline = on;
    if (on) OnlineLink_Init(build); else NearbyLink_Init();
    sInitialized = on ? OnlineLink_Enabled() : NearbyLink_Enabled();
    sObservedGeneration = BackendGeneration();
    ++sGeneration;
    return sInitialized != 0;
}

uint8_t LocalLink_IsOnline(void) { return sOnline; }

int LocalLink_ReservePresence(void)
{
    if (sPresence || LocalLink_InSession() || !LocalLink_SetOnline(1)) return 0;
    sConfigError = 0;
    sPresence = 1;
    ++sGeneration;
    return 1;
}
void LocalLink_ReleasePresence(void)
{
    if (sPresence && !OnlineLink_InSession()) { sPresence = 0; ++sGeneration; }
}
uint8_t LocalLink_PresenceReserved(void) { return sPresence; }

int LocalLink_ConfigureOnline(uint8_t action, const char *code, uint32_t rules)
{
    struct OnlineLinkConfig config;
    if (sPresence) return 0;
    FILE *file = CtrFs_OpenData("online.ini", "r");
    int ok = OnlineLink_ReadConfig(file, LINK_DATA_DIR, &config);
    if (file) fclose(file);
    sConfigError = 0;
    if (!ok || action > 1 || (action == 1 && (!code || strlen(code) != 8)))
    {
        sConfigError = 1;
        return 0;
    }
    config.action = action;
    config.rules = rules;
    if (action) memcpy(config.code, code, 9);
    if (!LocalLink_SetOnline(1) || !OnlineLink_Configure(&config))
    {
        sConfigError = 1;
        return 0;
    }
    return 1;
}

void LocalLink_GetOnlineRoomCode(char out[9])
{
    if (sOnline) OnlineLink_GetRoomCode(out); else memset(out, 0, 9);
}

int LocalLink_OnlineError(void)
{
    return sConfigError ? ONLINE_LINK_ERROR_CONFIG : OnlineLink_LastError();
}

const char *LocalLink_OnlineErrorText(void)
{
    switch (LocalLink_OnlineError())
    {
    case ONLINE_LINK_ERROR_NONE: return "";
    case ONLINE_LINK_ERROR_CONFIG: return "Online server not configured.";
    case ONLINE_LINK_ERROR_CONNECT: return "Cannot reach the online server.";
    case ONLINE_LINK_ERROR_TLS: return "Cannot verify the online server.";
    case ONLINE_LINK_ERROR_TIMEOUT: return "Online connection timed out.";
    case ONLINE_LINK_ERROR_OTHER_BUILD: return "The game builds do not match.";
    case ONLINE_LINK_ERROR_RULES: return "Battle rules do not match.";
    case ONLINE_LINK_ERROR_ROOM: return "Check the room code and retry.";
    case ONLINE_LINK_ERROR_CANCELLED: return "The connection was cancelled.";
    case ONLINE_LINK_ERROR_PROTOCOL: return "Online connection failed.";
    case ONLINE_LINK_ERROR_QUEUE: return "Online connection is too slow.";
    default: return "The online connection ended.";
    }
}

uint8_t LocalLink_Enabled(void) { return sOnline ? OnlineLink_Enabled() : NearbyLink_Enabled(); }
uint16_t LocalLink_MyId(void) { return sPresence ? 0 : sOnline ? OnlineLink_MyId() : NearbyLink_MyId(); }
uint32_t LocalLink_Milliseconds(void)
{
#ifdef CTR_LINK_HOST_TEST
    return LinkTest_Milliseconds();
#else
    uint32_t ms = (uint32_t)(svcGetSystemTick() / CPU_TICKS_PER_MSEC);
    return ms ? ms : 1;
#endif
}
uint32_t LocalLink_Generation(void)
{
    uint32_t raw = BackendGeneration();
    if (raw != sObservedGeneration) { sObservedGeneration = raw; ++sGeneration; }
    return sGeneration;
}
void LocalLink_SetAdvert(uint8_t hosting, uint8_t nextSlot, const uint8_t *data)
{
    if (sPresence) return;
    if (sOnline) OnlineLink_SetAdvert(hosting, nextSlot, data); else NearbyLink_SetAdvert(hosting, nextSlot, data);
}
int LocalLink_GetPeers(struct LocalPeer *out, int max)
{
    if (sPresence) return 0;
    return sOnline ? OnlineLink_GetPeers(out, max) : NearbyLink_GetPeers(out, max);
}
void LocalLink_Send(uint16_t dest, const void *data, uint32_t len)
{
    if (sPresence) return;
    if (sOnline) OnlineLink_Send(dest, data, len); else NearbyLink_Send(dest, data, len);
}
uint8_t LocalLink_PollEvent(struct LocalEvent *ev)
{
    if (sPresence) return 0;
    return sOnline ? OnlineLink_PollEvent(ev) : NearbyLink_PollEvent(ev);
}
void LocalLink_StartSession(uint8_t kind)
{
    if (sPresence) return;
    if (sOnline) OnlineLink_StartSession(kind); else NearbyLink_StartSession(kind);
}
void LocalLink_LeaveSession(void)
{
    if (sPresence) return;
    if (sOnline) OnlineLink_LeaveSession(); else NearbyLink_LeaveSession();
}
void LocalLink_LeaveBeforeSleep(void)
{
    if (sOnline)
    {
        OnlineLink_LeaveSession();
#ifndef CTR_LINK_HOST_TEST
        for (unsigned i = 0; i < 50 && OnlineLink_InSession(); ++i)
            svcSleepThread(10000000LL);
#endif
    }
    else NearbyLink_LeaveBeforeSleep();
}
void LocalLink_AfterWake(void)
{
    if (!sOnline) NearbyLink_AfterWake();
}
uint8_t LocalLink_GetSession(void)
{
    if (sPresence) return 4; /* LOCAL_SESSION_NONE: no RFU session */
    return sOnline ? OnlineLink_GetSession() : NearbyLink_GetSession();
}
uint8_t LocalLink_GetSessionKind(void)
{
    if (sPresence) return 0;
    return sOnline ? OnlineLink_GetSessionKind() : NearbyLink_GetSessionKind();
}
uint8_t LocalLink_InSession(void)
{
    return sOnline ? OnlineLink_InSession() : NearbyLink_InSession();
}
