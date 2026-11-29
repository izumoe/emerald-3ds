/* Host driver for the real asynchronous client, controlled by the Python test. */
#include "3ds_online.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char **argv)
{
    struct OnlineLinkConfig cfg;
    unsigned char build[32];
    char line[256];
    if (argc != 8) return 2;
    memset(&cfg, 0, sizeof(cfg));
    snprintf(cfg.host, sizeof(cfg.host), "%s", argv[1]);
    cfg.port = (unsigned)strtoul(argv[2], NULL, 0);
    snprintf(cfg.serverName, sizeof(cfg.serverName), "%s", argv[3]);
    snprintf(cfg.caPath, sizeof(cfg.caPath), "%s", argv[4]);
    cfg.insecureLoopback = atoi(argv[5]); cfg.capacity = 2;
    memset(build, atoi(argv[6]), sizeof(build)); cfg.rules = strtoul(argv[7], NULL, 0);
    setvbuf(stdout, NULL, _IOLBF, 0);
    OnlineLink_Init(build);
    puts("READY");
    while (fgets(line, sizeof(line), stdin)) {
        if (!strncmp(line, "create", 6) || !strncmp(line, "join ", 5)) {
            cfg.action = line[0] == 'j';
            memset(cfg.code, 0, sizeof(cfg.code));
            if (cfg.action) sscanf(line + 5, "%8s", cfg.code);
            if (OnlineLink_Configure(&cfg)) { OnlineLink_StartSession(2); puts("OK"); }
            else printf("CONFIG %u\n", OnlineLink_LastError());
        } else if (!strncmp(line, "state", 5)) {
            char code[9]; OnlineLink_GetRoomCode(code);
            printf("STATE %u %u %u %s %lu\n", OnlineLink_GetSession(), OnlineLink_LastError(),
                   OnlineLink_MyId(), code[0] ? code : "-", (unsigned long)OnlineLink_Generation());
        } else if (!strncmp(line, "peers", 5)) {
            struct LocalPeer peers[LOCAL_MAX_PEERS]; int n = OnlineLink_GetPeers(peers, LOCAL_MAX_PEERS), i;
            printf("PEERS %d", n);
            for (i = 0; i < n; i++) printf(" %u:%u:%u:%u:%u", peers[i].id, peers[i].hosting,
                peers[i].nextSlot, peers[i].hasAdvert, peers[i].advert[0]);
            puts("");
        } else if (!strncmp(line, "advert ", 7)) {
            unsigned marker = 0, slot = 0; unsigned char data[24];
            sscanf(line + 7, "%u %u", &marker, &slot); memset(data, marker, sizeof(data));
            OnlineLink_SetAdvert(1, slot, data); puts("OK");
        } else if (!strncmp(line, "send ", 5)) {
            unsigned dest = 0, marker = 0, len = 0; unsigned char data[161];
            sscanf(line + 5, "%u %u %u", &dest, &marker, &len); memset(data, marker, sizeof(data));
            OnlineLink_Send(dest, data, len); puts("OK");
        } else if (!strncmp(line, "burst ", 6)) {
            unsigned dest = 0, count = 0, i; unsigned char data[160];
            sscanf(line + 6, "%u %u", &dest, &count); memset(data, 66, sizeof(data));
            for (i = 0; i < count; i++) OnlineLink_Send(dest, data, sizeof(data));
            puts("OK");
        } else if (!strncmp(line, "event", 5)) {
            struct LocalEvent ev;
            if (OnlineLink_PollEvent(&ev)) printf("EVENT %u %u %u %u\n", ev.type, ev.id, ev.len, ev.len ? ev.data[0] : 0);
            else puts("EMPTY");
        } else if (!strncmp(line, "leave", 5)) {
            OnlineLink_LeaveSession(); puts("OK");
        } else if (!strncmp(line, "unsupported", 11)) {
            if (!OnlineLink_Configure(&cfg)) puts("CONFIG");
            else { OnlineLink_StartSession(1); printf("UNSUPPORTED %u %u\n", OnlineLink_GetSession(), OnlineLink_LastError()); }
        } else if (!strncmp(line, "quit", 4)) break;
        else puts("UNKNOWN");
    }
    OnlineLink_Shutdown(); puts("BYE"); return 0;
}
