/* Private relay transport. Socket I/O is confined to one worker. The RFU
 * adapter consumes the same peers/events as nearby wireless. No game or save
 * structures are interpreted here. */
#ifndef __3DS__
#define _POSIX_C_SOURCE 200809L
#endif
#include "3ds_online.h"
#include "3ds_online_protocol.h"
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <netinet/tcp.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/select.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>
#include <mbedtls/ssl.h>
#include <mbedtls/x509_crt.h>
#include <mbedtls/sha256.h>
#ifdef __3DS__
#include <3ds.h>
#include <malloc.h>
#include "3ds_log.h"
#define ONLINE_LOG(...) CtrLog_Write(CTR_LOG_GAME, __VA_ARGS__)
#else
#include <pthread.h>
#define ONLINE_LOG(...) ((void)0)
#endif

/* Kept numerically compatible with constants/local_link.h without depending
 * on a bootstrapped decompilation for the portable transport tests. */
enum { SESSION_OFF, SESSION_SEARCHING, SESSION_IN, SESSION_FAILED,
       SESSION_NONE, SESSION_OTHER_BUILD };
#define QUEUE_SIZE 128
#define IO_TIMEOUT_MS 4000
#define HELLO_TIMEOUT_MS 6000
#define IDLE_TIMEOUT_MS 10000
#define HEARTBEAT_MS 2000
#define SOC_BUFFER_SIZE 0x10000

struct Tx { uint16_t len; uint8_t body[ONLINE_BODY_MAX]; };
struct PresenceSlot {
    uint8_t member, hasSnapshot;
    struct OnlinePresencePeer latest;
};
struct OnlineState {
#ifdef __3DS__
    LightLock lock;
    Thread thread;
#else
    pthread_mutex_t lock;
    pthread_t thread;
#endif
    uint8_t ready, configured, quit, leave, requested, state, kind, error, validBuild;
    uint8_t fatal, advertDirty, advert[ONLINE_ADVERT_CLIENT_SIZE];
    uint8_t build[ONLINE_BUILD_ID_SIZE];
    uint32_t epoch, generation;
    uint16_t self, seenMax;
    int socket;
    char room[ONLINE_CODE_SIZE + 1];
    struct OnlineLinkConfig config;
    struct LocalPeer peers[LOCAL_MAX_PEERS];
    struct PresenceSlot presencePeers[ONLINE_OVERWORLD_VIEW_MAX];
    uint8_t presence[ONLINE_PRESENCE_CLIENT_SIZE], presenceValid, presenceDirty;
    struct LocalEvent events[QUEUE_SIZE];
    unsigned eventHead, eventCount;
    struct Tx tx[QUEUE_SIZE];
    unsigned txHead, txCount;
    uint8_t cosmeticsCaps, tlsVerified, cosmeticsAuth;
    uint8_t trustHash[32];
    struct Tx cosmeticsTx;
    uint8_t cosmeticsDirty;
    struct OnlineCosmeticsState cosmeticsStates[8];
    unsigned cosmeticsHead, cosmeticsCount;
};
static struct OnlineState sO;

struct Connection {
    int fd, secure;
    mbedtls_ssl_context ssl;
    mbedtls_ssl_config config;
    mbedtls_x509_crt ca;
    int tlsInitialized, psReady;
    uint8_t trustHash[32];
};
static void Lock(void)
{
#ifdef __3DS__
    LightLock_Lock(&sO.lock);
#else
    pthread_mutex_lock(&sO.lock);
#endif
}
static void Unlock(void)
{
#ifdef __3DS__
    LightLock_Unlock(&sO.lock);
#else
    pthread_mutex_unlock(&sO.lock);
#endif
}
static uint32_t Now(void)
{
#ifdef __3DS__
    return (uint32_t)(svcGetSystemTick() / (SYSCLOCK_ARM11 / 1000));
#else
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint32_t)((uint64_t)ts.tv_sec * 1000 + ts.tv_nsec / 1000000);
#endif
}
static void Pause(void)
{
#ifdef __3DS__
    svcSleepThread(10000000LL);
#else
    struct timespec ts = {0, 10000000};
    nanosleep(&ts, NULL);
#endif
}
static uint16_t Read16(const uint8_t *p) { return (uint16_t)((p[0] << 8) | p[1]); }
static void Write16(uint8_t *p, uint16_t n) { p[0] = n >> 8; p[1] = n & 255; }
static uint32_t Read32(const uint8_t *p)
{
    return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) | ((uint32_t)p[2] << 8) | p[3];
}
static void Write32(uint8_t *p, uint32_t n)
{ p[0]=n>>24; p[1]=n>>16; p[2]=n>>8; p[3]=n; }
static int SequenceNewer(uint32_t next, uint32_t previous)
{
    uint32_t delta = next - previous;
    return delta && delta < 0x80000000u;
}
static int PresenceValid(const uint8_t *data)
{
    int32_t x = (int32_t)Read32(data + 8), y = (int32_t)Read32(data + 12);
    return data[6] <= 15 && data[7] >= 1 && data[7] <= 4
        && data[16] <= 1 && data[17] <= 4 && data[18] <= 1 && !data[19]
        && x >= -ONLINE_PRESENCE_COORD_MAX && x <= ONLINE_PRESENCE_COORD_MAX
        && y >= -ONLINE_PRESENCE_COORD_MAX && y <= ONLINE_PRESENCE_COORD_MAX;
}
static int CodeValid(const char *code)
{
    static const char alphabet[] = ONLINE_LINK_CODE_ALPHABET;
    unsigned i;
    for (i = 0; i < ONLINE_CODE_SIZE; i++)
        if (!code[i] || !strchr(alphabet, code[i])) return 0;
    return code[ONLINE_CODE_SIZE] == 0;
}
static int Stopped(uint32_t epoch)
{
    int stop;
    Lock(); stop = sO.quit || sO.leave || sO.epoch != epoch || sO.fatal; Unlock();
    return stop;
}
static int WaitSocket(int fd, int writing, uint32_t epoch, uint32_t until)
{
    while (!Stopped(epoch)) {
        fd_set fds;
        struct timeval timeout = {0, 20000};
        int n;
        if ((int32_t)(Now() - until) >= 0) return 0;
        FD_ZERO(&fds); FD_SET(fd, &fds);
        n = select(fd + 1, writing ? NULL : &fds, writing ? &fds : NULL, NULL, &timeout);
        if (n > 0) return 1;
        if (n < 0 && errno != EINTR) return 0;
    }
    return 0;
}
static void CloseConnection(struct Connection *c)
{
    if (c->tlsInitialized) {
        mbedtls_ssl_free(&c->ssl);
        mbedtls_ssl_config_free(&c->config);
        mbedtls_x509_crt_free(&c->ca);
    }
#ifdef __3DS__
    if (c->psReady) psExit();
#endif
    if (c->fd >= 0) { shutdown(c->fd, SHUT_RDWR); close(c->fd); }
    Lock(); if (sO.socket == c->fd) sO.socket = -1; Unlock();
    memset(c, 0, sizeof(*c)); c->fd = -1;
}
static int TlsSend(void *opaque, const unsigned char *buf, size_t size)
{
    struct Connection *c = opaque;
#ifdef MSG_NOSIGNAL
    int n = send(c->fd, buf, size, MSG_NOSIGNAL);
#else
    int n = send(c->fd, buf, size, 0);
#endif
    if (n < 0 && (errno == EAGAIN || errno == EWOULDBLOCK || errno == EINTR))
        return MBEDTLS_ERR_SSL_WANT_WRITE;
    return n < 0 ? MBEDTLS_ERR_SSL_INTERNAL_ERROR : n;
}
static int TlsRecv(void *opaque, unsigned char *buf, size_t size)
{
    struct Connection *c = opaque;
    int n = recv(c->fd, buf, size, 0);
    if (n < 0 && (errno == EAGAIN || errno == EWOULDBLOCK || errno == EINTR))
        return MBEDTLS_ERR_SSL_WANT_READ;
    return n < 0 ? MBEDTLS_ERR_SSL_INTERNAL_ERROR : n;
}
static int TlsRandom(void *unused, unsigned char *buf, size_t size)
{
    (void)unused;
#ifdef __3DS__
    return R_SUCCEEDED(PS_GenerateRandomBytes(buf, size)) ? 0 : MBEDTLS_ERR_SSL_INTERNAL_ERROR;
#else
    int fd = open("/dev/urandom", O_RDONLY | O_NONBLOCK);
    size_t done = 0;
    if (fd < 0) return MBEDTLS_ERR_SSL_INTERNAL_ERROR;
    while (done < size) {
        ssize_t n = read(fd, buf + done, size - done);
        if (n <= 0) { close(fd); return MBEDTLS_ERR_SSL_INTERNAL_ERROR; }
        done += n;
    }
    close(fd); return 0;
#endif
}
static int StartTls(struct Connection *c, const struct OnlineLinkConfig *cfg, uint32_t epoch)
{
    FILE *file;
    long size;
    uint8_t *data;
    int result;
    uint32_t until;
    mbedtls_ssl_init(&c->ssl);
    mbedtls_ssl_config_init(&c->config);
    mbedtls_x509_crt_init(&c->ca);
    c->tlsInitialized = 1;
#ifdef __3DS__
    if (R_FAILED(psInit())) return 0;
    c->psReady = 1;
#endif
    file = fopen(cfg->caPath, "rb");
    if (!file) { ONLINE_LOG("online: CA file could not be opened"); return 0; }
    if (fseek(file, 0, SEEK_END) || (size = ftell(file)) <= 0 || size > 16384 || fseek(file, 0, SEEK_SET)) {
        fclose(file); return 0;
    }
    data = malloc(size + 1);
    if (!data) { fclose(file); return 0; }
    if (fread(data, 1, size, file) != (size_t)size) { free(data); fclose(file); return 0; }
    fclose(file); data[size] = 0;
    if (mbedtls_sha256(data,(size_t)size,c->trustHash,0)) { free(data); return 0; }
    result = mbedtls_x509_crt_parse(&c->ca, data, size + (data[0] == '-' ? 1 : 0));
    free(data);
    if (result) { ONLINE_LOG("online: CA parse failed %d", result); return 0; }
    result = mbedtls_ssl_config_defaults(&c->config, MBEDTLS_SSL_IS_CLIENT,
            MBEDTLS_SSL_TRANSPORT_STREAM, MBEDTLS_SSL_PRESET_DEFAULT);
    if (result) { ONLINE_LOG("online: TLS config failed %d", result); return 0; }
    mbedtls_ssl_conf_authmode(&c->config, MBEDTLS_SSL_VERIFY_REQUIRED);
    mbedtls_ssl_conf_ca_chain(&c->config, &c->ca, NULL);
    mbedtls_ssl_conf_rng(&c->config, TlsRandom, NULL);
    result = mbedtls_ssl_setup(&c->ssl, &c->config);
    if (!result) result = mbedtls_ssl_set_hostname(&c->ssl, cfg->serverName);
    if (result) { ONLINE_LOG("online: TLS setup failed %d", result); return 0; }
    mbedtls_ssl_set_bio(&c->ssl, c, TlsSend, TlsRecv, NULL);
    until = Now() + IO_TIMEOUT_MS;
    for (;;) {
        result = mbedtls_ssl_handshake(&c->ssl);
        if (!result) break;
        if ((result != MBEDTLS_ERR_SSL_WANT_READ && result != MBEDTLS_ERR_SSL_WANT_WRITE)
            || !WaitSocket(c->fd, result == MBEDTLS_ERR_SSL_WANT_WRITE, epoch, until)) {
            ONLINE_LOG("online: TLS handshake failed %d verify %08lx", result,
                (unsigned long)mbedtls_ssl_get_verify_result(&c->ssl));
            return 0;
        }
    }
    if (mbedtls_ssl_get_verify_result(&c->ssl)) return 0;
    c->secure = 1;
    ONLINE_LOG("online: TLS verified %s %s", mbedtls_ssl_get_version(&c->ssl),
        mbedtls_ssl_get_ciphersuite(&c->ssl));
    return 1;
}
static int OpenConnection(struct Connection *c, const struct OnlineLinkConfig *cfg,
                          uint32_t epoch, uint8_t *error)
{
    struct sockaddr_in addr;
    int flags, result, socketError = 0;
    int noDelay = 1;
    socklen_t errorSize = sizeof(socketError);
    uint32_t until = Now() + IO_TIMEOUT_MS;
    memset(c, 0, sizeof(*c)); c->fd = -1;
    c->fd = socket(AF_INET, SOCK_STREAM, 0);
    if (c->fd < 0 || c->fd >= FD_SETSIZE) { *error = ONLINE_LINK_ERROR_CONNECT; return 0; }
    Lock(); sO.socket = c->fd; Unlock();
    /* RFU exchanges many small messages. Nagle's batching would add an
     * avoidable delayed-ACK round trip to otherwise ready game frames. */
    if (setsockopt(c->fd, IPPROTO_TCP, TCP_NODELAY, &noDelay, sizeof(noDelay)) < 0) {
        *error = ONLINE_LINK_ERROR_CONNECT; return 0;
    }
    flags = fcntl(c->fd, F_GETFL, 0);
    if (flags < 0 || fcntl(c->fd, F_SETFL, flags | O_NONBLOCK) < 0) {
        *error = ONLINE_LINK_ERROR_CONNECT; return 0;
    }
    memset(&addr, 0, sizeof(addr)); addr.sin_family = AF_INET;
    addr.sin_port = htons(cfg->port);
    if (inet_pton(AF_INET, cfg->host, &addr.sin_addr) != 1) {
        *error = ONLINE_LINK_ERROR_CONFIG; return 0;
    }
    result = connect(c->fd, (struct sockaddr *)&addr, sizeof(addr));
    if (result < 0 && errno != EINPROGRESS && errno != EWOULDBLOCK) {
        ONLINE_LOG("online: connect failed errno %d", errno);
        *error = ONLINE_LINK_ERROR_CONNECT; return 0;
    }
    if (result < 0 && (!WaitSocket(c->fd, 1, epoch, until)
        || getsockopt(c->fd, SOL_SOCKET, SO_ERROR, &socketError, &errorSize) < 0 || socketError)) {
        ONLINE_LOG("online: connect wait failed socket error %d errno %d", socketError, errno);
        *error = ONLINE_LINK_ERROR_CONNECT; return 0;
    }
    if (!cfg->insecureLoopback && !StartTls(c, cfg, epoch)) {
        *error = ONLINE_LINK_ERROR_TLS; return 0;
    }
    return !Stopped(epoch);
}
/* Positive=bytes, zero=closed, -1=error, -2=would block. */
static int ReadBytes(struct Connection *c, uint8_t *buf, int size)
{
    if (c->secure) {
        int n = mbedtls_ssl_read(&c->ssl, buf, size);
        if (n == MBEDTLS_ERR_SSL_WANT_READ || n == MBEDTLS_ERR_SSL_WANT_WRITE) return -2;
        if (n == MBEDTLS_ERR_SSL_PEER_CLOSE_NOTIFY) return 0;
        if (n < 0) ONLINE_LOG("online: TLS read failed %d", n);
        return n < 0 ? -1 : n;
    }
    {
        int n = recv(c->fd, buf, size, 0);
        if (n < 0 && (errno == EAGAIN || errno == EWOULDBLOCK || errno == EINTR)) return -2;
        return n;
    }
}
static int WriteBytes(struct Connection *c, const uint8_t *buf, int size, int *writing)
{
    if (c->secure) {
        int n = mbedtls_ssl_write(&c->ssl, buf, size);
        if (n == MBEDTLS_ERR_SSL_WANT_READ || n == MBEDTLS_ERR_SSL_WANT_WRITE) {
            *writing = n == MBEDTLS_ERR_SSL_WANT_WRITE; return -2;
        }
        return n < 0 ? -1 : n;
    }
    *writing = 1;
    {
#ifdef MSG_NOSIGNAL
        int n = send(c->fd, buf, size, MSG_NOSIGNAL);
#else
        int n = send(c->fd, buf, size, 0);
#endif
        if (n < 0 && (errno == EAGAIN || errno == EWOULDBLOCK || errno == EINTR)) return -2;
        return n;
    }
}
static int SendFrame(struct Connection *c, const uint8_t *body, uint16_t len, uint32_t epoch)
{
    uint8_t wire[ONLINE_BODY_MAX + 2];
    unsigned sent = 0;
    uint32_t until = Now() + IO_TIMEOUT_MS;
    Write16(wire, len); memcpy(wire + 2, body, len);
    while (sent < (unsigned)len + 2 && !Stopped(epoch)) {
        int writing = 1;
        int n = WriteBytes(c, wire + sent, len + 2 - sent, &writing);
        if (n > 0) sent += n;
        else if (n != -2 || !WaitSocket(c->fd, writing, epoch, until)) return 0;
    }
    return sent == (unsigned)len + 2;
}
static struct LocalPeer *Peer(uint16_t id)
{
    unsigned i;
    for (i = 0; i < LOCAL_MAX_PEERS; i++)
        if (sO.peers[i].valid && sO.peers[i].id == id) return &sO.peers[i];
    return NULL;
}
static struct PresenceSlot *PresencePeer(uint16_t id)
{
    unsigned i;
    for (i = 0; i < ONLINE_OVERWORLD_VIEW_MAX; i++)
        if (sO.presencePeers[i].member && sO.presencePeers[i].latest.id == id)
            return &sO.presencePeers[i];
    return NULL;
}
static int PushEvent(uint8_t type, uint16_t id, const uint8_t *data, uint16_t len)
{
    struct LocalEvent *ev;
    if (sO.eventCount >= QUEUE_SIZE) { sO.fatal = ONLINE_LINK_ERROR_QUEUE; return 0; }
    ev = &sO.events[(sO.eventHead + sO.eventCount++) % QUEUE_SIZE];
    ev->type = type; ev->id = id; ev->len = len;
    if (len) memcpy(ev->data, data, len);
    return 1;
}
static uint8_t RelayError(uint8_t error)
{
    switch (error) {
    case ONLINE_ERROR_BUILD: return ONLINE_LINK_ERROR_OTHER_BUILD;
    case ONLINE_ERROR_RULES: return ONLINE_LINK_ERROR_RULES;
    case ONLINE_ERROR_NO_ROOM: case ONLINE_ERROR_FULL: case ONLINE_ERROR_EXPIRED:
    case ONLINE_ERROR_ACTIVITY: case ONLINE_ERROR_CAPACITY: return ONLINE_LINK_ERROR_ROOM;
    case ONLINE_ERROR_TIMEOUT: return ONLINE_LINK_ERROR_TIMEOUT;
    case ONLINE_ERROR_HOST_LEFT: return ONLINE_LINK_ERROR_DISCONNECTED;
    default: return ONLINE_LINK_ERROR_PROTOCOL;
    }
}
static int HandleFrame(const uint8_t *body, unsigned len, uint32_t epoch,
                       const struct OnlineLinkConfig *cfg, uint8_t *error, int *replyPong)
{
    unsigned i;
    uint16_t id;
    struct LocalPeer *p;
    int ok = 1;
    Lock();
    if (sO.epoch != epoch) { Unlock(); return 0; }
    if (body[0] == ONLINE_MSG_ERROR) {
        if (len == 2) ONLINE_LOG("online: relay error %u", body[1]);
        *error = len == 2 ? RelayError(body[1]) : ONLINE_LINK_ERROR_PROTOCOL;
        Unlock(); return 0;
    }
    if (body[0] == ONLINE_MSG_PING || body[0] == ONLINE_MSG_PONG) {
        if (len != 1) ok = 0;
        else if (body[0] == ONLINE_MSG_PING) *replyPong = 1;
        if (!ok) *error = ONLINE_LINK_ERROR_PROTOCOL;
        Unlock(); return ok;
    }
    if (sO.state == SESSION_SEARCHING) {
        char code[ONLINE_CODE_SIZE + 1];
        if (body[0] != ONLINE_MSG_WELCOME || len != ONLINE_WELCOME_SIZE + 1) ok = 0;
        else {
            id = Read16(body + 1);
            memcpy(code, body + 5, ONLINE_CODE_SIZE); code[ONLINE_CODE_SIZE] = 0;
            if (!id || Read16(body + 3) != 1 || !CodeValid(code)
                || (cfg->action == 0 && id != 1) || (cfg->action == 1 && (id == 1 || strcmp(code, cfg->code)))) ok = 0;
            else {
                sO.self = sO.seenMax = id; memcpy(sO.room, code, sizeof(code)); sO.state = SESSION_IN; sO.advertDirty = 1;
                ONLINE_LOG("online: entered room as peer %u", id);
            }
        }
    } else if (sO.state != SESSION_IN) ok = 0;
    else if (cfg->cosmetics && !sO.cosmeticsCaps) {
        if (body[0] != ONLINE_MSG_CAPS || len != 3 || body[1] != ONLINE_COSMETICS_SCHEMA || body[2] > 1) ok = 0;
        else sO.cosmeticsCaps = body[2] && sO.tlsVerified ? 2 : 1;
    } else if (body[0] == ONLINE_MSG_PROFILE_STATE) {
        if (!cfg->cosmetics || sO.cosmeticsCaps != 2 || !sO.cosmeticsAuth
            || len != ONLINE_COSMETICS_STATE_SIZE + 1 || body[1] != 1 || body[2] > 7
            || body[15] >= ONLINE_COSMETICS_COUNT || (Read32(body+11) & ~15u)
            || (!body[2] && !(Read32(body+11) & (1u << body[15]))) || sO.cosmeticsCount == 8) ok = 0;
        else {
            struct OnlineCosmeticsState *state = &sO.cosmeticsStates[(sO.cosmeticsHead+sO.cosmeticsCount)%8];
            state->status=body[2]; state->request=Read32(body+3); state->revision=Read32(body+7);
            state->owned=Read32(body+11); state->equipped=body[15]; sO.cosmeticsCount++;
            state->lastRequest=Read32(body+16);
            if (!state->request) sO.cosmeticsAuth = state->status ? 1 : 2;
        }
    } else if (body[0] == ONLINE_MSG_APPEARANCE) {
        struct PresenceSlot *presence = len == ONLINE_COSMETICS_APPEARANCE_SIZE + 1 ? PresencePeer(Read16(body+2)) : NULL;
        if (!cfg->cosmetics || !sO.cosmeticsCaps || !presence || body[1] != 1
            || (body[4] == 1 && body[5] >= ONLINE_COSMETICS_COUNT)) ok = 0;
        else presence->latest.palette = body[4] == 1 ? body[5] : 0;
    }
    else if (body[0] == ONLINE_MSG_PEER_JOIN) {
        id = len == 3 ? Read16(body + 1) : 0;
        if (sO.kind == ONLINE_ACTIVITY_OVERWORLD) {
            if (!id || id == sO.self || PresencePeer(id)) ok = 0;
            else {
                for (i = 0; i < ONLINE_OVERWORLD_VIEW_MAX && sO.presencePeers[i].member; i++);
                if (i == ONLINE_OVERWORLD_VIEW_MAX) ok = 0;
                else {
                    memset(&sO.presencePeers[i], 0, sizeof(sO.presencePeers[i]));
                    sO.presencePeers[i].member = 1;
                    sO.presencePeers[i].latest.id = id;
                }
            }
        } else if (!id || id == sO.self || Peer(id)) ok = 0;
        else {
            for (i = 0; i < LOCAL_MAX_PEERS && sO.peers[i].valid; i++);
            if (i == LOCAL_MAX_PEERS) ok = 0;
            else {
                memset(&sO.peers[i], 0, sizeof(sO.peers[i])); sO.peers[i].id = id; sO.peers[i].valid = 1;
                if (id > sO.seenMax) sO.seenMax = id;
                ONLINE_LOG("online: peer %u joined", id);
            }
        }
    } else if (body[0] == ONLINE_MSG_PEER_LEFT) {
        id = len == 3 ? Read16(body + 1) : 0;
        if (sO.kind == ONLINE_ACTIVITY_OVERWORLD) {
            struct PresenceSlot *presence = PresencePeer(id);
            if (!presence) ok = 0;
            else memset(presence, 0, sizeof(*presence));
        } else if (!(p = Peer(id))) ok = 0;
        else {
            p->valid = 0; ok = PushEvent(LOCAL_EV_LEFT, id, NULL, 0);
            ONLINE_LOG("online: peer %u left", id);
        }
    } else if (body[0] == ONLINE_MSG_ADVERT) {
        id = len == ONLINE_ADVERT_SERVER_SIZE + 1 ? Read16(body + 1) : 0;
        p = Peer(id);
        if (sO.kind == ONLINE_ACTIVITY_OVERWORLD || !p || body[3] > 1 || (body[4] > 3 && body[4] != 255) || body[5] > 1) ok = 0;
        else {
            p->hosting = body[3]; p->nextSlot = body[4]; p->hasAdvert = body[5];
            memcpy(p->advert, body + 6, LOCAL_ADVERT_SIZE);
            if (p->hosting) p->lastHostingMs = Now();
        }
    } else if (body[0] == ONLINE_MSG_DATA) {
        id = len >= 4 && len <= ONLINE_DATA_MAX + 3 ? Read16(body + 1) : 0;
        if (sO.kind == ONLINE_ACTIVITY_OVERWORLD || !Peer(id)) ok = 0;
        else ok = PushEvent(LOCAL_EV_RECV, id, body + 3, len - 3);
    } else if (body[0] == ONLINE_MSG_PRESENCE_BATCH) {
        unsigned count = len > 1 ? body[1] : 0, j;
        struct PresenceSlot *slots[ONLINE_PRESENCE_BATCH_MAX];
        const uint8_t *snapshots[ONLINE_PRESENCE_BATCH_MAX];
        if (sO.kind != ONLINE_ACTIVITY_OVERWORLD || !count || count > ONLINE_PRESENCE_BATCH_MAX
            || len != 2 + count * ONLINE_PRESENCE_SERVER_SIZE) ok = 0;
        else {
            /* Validate the complete batch before changing any snapshot. A
             * malformed tail must not apply its otherwise valid prefix. */
            for (i = 0; i < count && ok; i++) {
                const uint8_t *entry = body + 2 + i * ONLINE_PRESENCE_SERVER_SIZE;
                slots[i] = PresencePeer(Read16(entry));
                snapshots[i] = entry + 2;
                if (!slots[i] || !PresenceValid(snapshots[i])) ok = 0;
                for (j = 0; j < i; j++) if (slots[j] == slots[i]) ok = 0;
            }
            if (ok) {
                uint32_t received = Now();
                for (i = 0; i < count; i++) {
                    struct PresenceSlot *presence = slots[i];
                    if (!presence->hasSnapshot || SequenceNewer(Read32(snapshots[i]), Read32(presence->latest.data))) {
                        memcpy(presence->latest.data, snapshots[i], ONLINE_PRESENCE_CLIENT_SIZE);
                        presence->latest.receivedMs = received;
                        presence->hasSnapshot = 1;
                    }
                }
            }
        }
    } else ok = 0;
    if (!ok && !*error) *error = sO.fatal ? sO.fatal : ONLINE_LINK_ERROR_PROTOCOL;
    Unlock(); return ok;
}
static void EndSession(uint32_t epoch, uint8_t error)
{
    unsigned i;
    Lock();
    if (sO.epoch == epoch) {
        sO.eventHead = sO.eventCount = 0;
        if (sO.kind != ONLINE_ACTIVITY_OVERWORLD) for (i = 0; i < LOCAL_MAX_PEERS; i++)
            if (sO.peers[i].valid) PushEvent(LOCAL_EV_LEFT, sO.peers[i].id, NULL, 0);
        memset(sO.peers, 0, sizeof(sO.peers));
        memset(sO.presencePeers, 0, sizeof(sO.presencePeers));
        sO.presenceValid = sO.presenceDirty = 0;
        sO.cosmeticsCaps=sO.cosmeticsAuth=sO.cosmeticsDirty=sO.tlsVerified=0;
        sO.cosmeticsHead=sO.cosmeticsCount=0;
        sO.self = 0; sO.txHead = sO.txCount = 0; sO.advertDirty = 0;
        sO.generation++; sO.room[0] = 0;
        if (sO.quit || sO.leave) { sO.state = SESSION_NONE; sO.error = ONLINE_LINK_ERROR_NONE; }
        else { sO.error = sO.fatal ? sO.fatal : error; sO.state = sO.error == ONLINE_LINK_ERROR_OTHER_BUILD ? SESSION_OTHER_BUILD : SESSION_FAILED; }
        sO.leave = sO.fatal = 0;
        ONLINE_LOG("online: session ended state %u error %u", sO.state, sO.error);
    }
    Unlock();
}
#ifdef __3DS__
static int ConnectInfrastructure(uint32_t epoch)
{
    acuConfig config;
    Handle completed = 0;
    uint32_t status = 0, until;
    int connected = 0;
    if (R_FAILED(ACU_GetStatus(&status))) return 0;
    ONLINE_LOG("online: infrastructure initial status %lu", (unsigned long)status);
    if (status == 3) return 1;
    if (R_FAILED(ACU_CreateDefaultConfig(&config))
        || R_FAILED(ACU_SetNetworkArea(&config, 2))
        || R_FAILED(ACU_SetAllowApType(&config, AC_AP_TYPE_SLOT1 | AC_AP_TYPE_SLOT2 | AC_AP_TYPE_SLOT3))
        || R_FAILED(svcCreateEvent(&completed, RESET_STICKY))) return 0;
    if (R_FAILED(ACU_ConnectAsync(&config, completed))) {
        svcCloseHandle(completed); return 0;
    }
    until = Now() + 10000;
    while (!Stopped(epoch) && (int32_t)(Now() - until) < 0) {
        Result event = svcWaitSynchronization(completed, 20000000LL);
        if (R_SUCCEEDED(ACU_GetStatus(&status)) && status == 3) { connected = 1; break; }
        if (R_SUCCEEDED(event)) break; /* completed without a connection */
    }
    svcCloseHandle(completed);
    ONLINE_LOG("online: infrastructure connected %d status %lu", connected, (unsigned long)status);
    return connected;
}
#endif
static void RunSession(const struct OnlineLinkConfig *cfg, uint8_t kind, uint32_t epoch)
{
    struct Connection c;
    uint8_t error = ONLINE_LINK_ERROR_NONE;
    uint8_t body[ONLINE_BODY_MAX], input[ONLINE_BODY_MAX + 2];
    unsigned have = 0, need = 2;
    uint32_t lastRead, lastPing, started, frameStarted = 0;
    ONLINE_LOG("online: starting activity %u TLS %u", kind, !cfg->insecureLoopback);
#ifdef __3DS__
    void *socBuffer = NULL;
    if (R_FAILED(acInit())) { EndSession(epoch, ONLINE_LINK_ERROR_CONNECT); return; }
    if (!ConnectInfrastructure(epoch)) {
        acExit(); EndSession(epoch, ONLINE_LINK_ERROR_CONNECT); return;
    }
    socBuffer = memalign(0x1000, SOC_BUFFER_SIZE);
    if (!socBuffer || R_FAILED(socInit(socBuffer, SOC_BUFFER_SIZE))) {
        free(socBuffer); acExit(); EndSession(epoch, ONLINE_LINK_ERROR_CONNECT); return;
    }
#endif
    if (!OpenConnection(&c, cfg, epoch, &error)) goto done;
    Lock(); if (sO.epoch==epoch) { sO.tlsVerified=c.secure; memcpy(sO.trustHash,c.trustHash,32); } Unlock();
    body[0] = ONLINE_MSG_HELLO; body[1] = cfg->cosmetics ? ONLINE_PROTOCOL_COSMETICS_VERSION : ONLINE_PROTOCOL_VERSION;
    body[2] = cfg->action; body[3] = kind; body[4] = cfg->capacity;
    memcpy(body + 5, sO.build, ONLINE_BUILD_ID_SIZE);
    body[37] = cfg->rules >> 24; body[38] = cfg->rules >> 16;
    body[39] = cfg->rules >> 8; body[40] = cfg->rules;
    memset(body + 41, 0, ONLINE_CODE_SIZE);
    if (cfg->action) memcpy(body + 41, cfg->code, ONLINE_CODE_SIZE);
    if (!SendFrame(&c, body, ONLINE_HELLO_SIZE + 1, epoch)) { error = ONLINE_LINK_ERROR_DISCONNECTED; goto done; }
    started = lastRead = lastPing = Now();
    while (!Stopped(epoch)) {
        struct Tx tx;
        int outgoing = 0, pong = 0, n;
        uint32_t now = Now();
        uint8_t state, caps;
        Lock();
        state = sO.state; caps=sO.cosmeticsCaps;
        if (state == SESSION_IN && sO.cosmeticsDirty) {
            tx=sO.cosmeticsTx; sO.cosmeticsDirty=0; outgoing=1;
        } else if (state == SESSION_IN && sO.kind == ONLINE_ACTIVITY_OVERWORLD && sO.presenceDirty) {
            tx.body[0] = ONLINE_MSG_PRESENCE;
            memcpy(tx.body + 1, sO.presence, ONLINE_PRESENCE_CLIENT_SIZE);
            tx.len = ONLINE_PRESENCE_CLIENT_SIZE + 1; sO.presenceDirty = 0; outgoing = 1;
        } else if (state == SESSION_IN && sO.kind != ONLINE_ACTIVITY_OVERWORLD && sO.advertDirty) {
            tx.body[0] = ONLINE_MSG_ADVERT;
            memcpy(tx.body + 1, sO.advert, ONLINE_ADVERT_CLIENT_SIZE);
            tx.len = ONLINE_ADVERT_CLIENT_SIZE + 1; sO.advertDirty = 0; outgoing = 1;
        } else while (sO.txCount) {
            tx = sO.tx[sO.txHead]; sO.txHead = (sO.txHead + 1) % QUEUE_SIZE;
            sO.txCount--;
            /* A peer can leave after the game queued its last frame. The
             * relay also drops packets already in flight to departed IDs. */
            if (Peer(Read16(tx.body + 1))) { outgoing = 1; break; }
        }
        Unlock();
        if (outgoing && !SendFrame(&c, tx.body, tx.len, epoch)) { error = ONLINE_LINK_ERROR_DISCONNECTED; break; }
        if (((state == SESSION_SEARCHING || (cfg->cosmetics && !caps)) && now - started > HELLO_TIMEOUT_MS) || now - lastRead > IDLE_TIMEOUT_MS) {
            error = ONLINE_LINK_ERROR_TIMEOUT; break;
        }
        if (have && now - frameStarted > IO_TIMEOUT_MS) {
            error = ONLINE_LINK_ERROR_TIMEOUT; break;
        }
        if (now - lastPing > HEARTBEAT_MS) {
            body[0] = ONLINE_MSG_PING;
            if (!SendFrame(&c, body, 1, epoch)) { error = ONLINE_LINK_ERROR_DISCONNECTED; break; }
            lastPing = now;
        }
        /* Nonblocking reads run even without raw socket readiness: TLS
         * can retain decrypted bytes after the fd is no longer readable. */
        n = ReadBytes(&c, input + have, need - have);
        if (n == -2) { if (!outgoing) Pause(); continue; }
        if (n <= 0) { error = ONLINE_LINK_ERROR_DISCONNECTED; break; }
        if (!have) frameStarted = Now();
        have += n; lastRead = Now();
        if (have != need) continue;
        if (need == 2) {
            unsigned length = Read16(input);
            if (!length || length > ONLINE_BODY_MAX) { error = ONLINE_LINK_ERROR_PROTOCOL; break; }
            need = length + 2;
        } else {
            if (!HandleFrame(input + 2, need - 2, epoch, cfg, &error, &pong)) break;
            if (pong) { body[0] = ONLINE_MSG_PONG; if (!SendFrame(&c, body, 1, epoch)) { error = ONLINE_LINK_ERROR_DISCONNECTED; break; } }
            have = 0; need = 2;
        }
    }
    /* Closing the TCP stream is an unambiguous leave even if a graceful
     * LEAVE frame cannot be delivered; never block exit trying to send one. */
done:
    CloseConnection(&c);
#ifdef __3DS__
    socExit(); free(socBuffer); acExit();
#endif
    EndSession(epoch, error ? error : ONLINE_LINK_ERROR_DISCONNECTED);
}
#ifdef __3DS__
static void Worker(void *unused)
#else
static void *Worker(void *unused)
#endif
{
    (void)unused;
    for (;;) {
        struct OnlineLinkConfig cfg;
        uint8_t kind;
        uint32_t epoch;
        int go, quit;
        Lock();
        quit = sO.quit; go = sO.requested;
        cfg = sO.config; kind = sO.kind; epoch = sO.epoch;
        if (go) sO.requested = 0;
        Unlock();
        if (quit) break;
        if (go) RunSession(&cfg, kind, epoch);
        else Pause();
    }
#ifndef __3DS__
    return NULL;
#endif
}
void OnlineLink_Init(const uint8_t buildId[32])
{
    unsigned i;
    if (sO.ready) return;
    memset(&sO, 0, sizeof(sO)); sO.socket = -1; sO.state = SESSION_NONE;
    if (buildId) memcpy(sO.build, buildId, ONLINE_BUILD_ID_SIZE);
    for (i = 0; i < ONLINE_BUILD_ID_SIZE; i++) if (sO.build[i]) sO.validBuild = 1;
#ifdef __3DS__
    LightLock_Init(&sO.lock);
    {
        s32 priority = 0x30;
        svcGetThreadPriority(&priority, CUR_THREAD_HANDLE);
        sO.thread = threadCreate(Worker, NULL, 0x8000, priority < 0x3f ? priority + 1 : 0x3f, -2, false);
        if (!sO.thread) return;
    }
#else
    if (pthread_mutex_init(&sO.lock, NULL)) return;
    if (pthread_create(&sO.thread, NULL, Worker, NULL)) { pthread_mutex_destroy(&sO.lock); return; }
#endif
    sO.ready = 1;
}
void OnlineLink_Shutdown(void)
{
    if (!sO.ready) return;
    Lock(); sO.quit = 1; Unlock();
#ifdef __3DS__
    if (R_FAILED(threadJoin(sO.thread, 3000000000LL))) return;
    threadFree(sO.thread);
#else
    pthread_join(sO.thread, NULL);
    pthread_mutex_destroy(&sO.lock);
#endif
    sO.ready = 0;
}
uint8_t OnlineLink_Enabled(void) { return sO.ready; }
int OnlineLink_Configure(const struct OnlineLinkConfig *cfg)
{
    struct in_addr ip;
    int valid;
    if (!sO.ready || !cfg) return 0;
    valid = memchr(cfg->host, 0, sizeof(cfg->host)) && memchr(cfg->serverName, 0, sizeof(cfg->serverName))
        && memchr(cfg->caPath, 0, sizeof(cfg->caPath)) && memchr(cfg->code, 0, sizeof(cfg->code));
    if (!sO.validBuild || !valid || !cfg->port || cfg->action > 1 || cfg->insecureLoopback > 1 || cfg->cosmetics > 1
        || (cfg->capacity != 2 && cfg->capacity != ONLINE_OVERWORLD_VIEW_MAX)
        || inet_pton(AF_INET, cfg->host, &ip) != 1 || (cfg->action && !CodeValid(cfg->code))
        || (cfg->insecureLoopback && (ntohl(ip.s_addr) >> 24) != 127)
        || (!cfg->insecureLoopback && (!cfg->serverName[0] || !cfg->caPath[0]))) {
        Lock(); sO.error = ONLINE_LINK_ERROR_CONFIG; Unlock(); return 0;
    }
    Lock();
    if (sO.state == SESSION_IN || sO.state == SESSION_SEARCHING) { Unlock(); return 0; }
    sO.config = *cfg; sO.configured = 1; sO.error = ONLINE_LINK_ERROR_NONE;
    Unlock(); return 1;
}
void OnlineLink_StartSession(uint8_t kind)
{
    if (!sO.ready) return;
    Lock();
    if (!sO.configured || !((kind == 2 && sO.config.capacity == 2 && !sO.config.cosmetics)
        || (kind == ONLINE_ACTIVITY_OVERWORLD && sO.config.capacity == ONLINE_OVERWORLD_VIEW_MAX))) {
        sO.error = ONLINE_LINK_ERROR_CONFIG; sO.state = SESSION_FAILED; Unlock(); return;
    }
    sO.epoch++; sO.generation++; sO.kind = kind;
    sO.self = sO.seenMax = 0; sO.room[0] = 0; sO.error = sO.fatal = sO.leave = 0;
    sO.eventHead = sO.eventCount = sO.txHead = sO.txCount = 0;
    memset(sO.peers, 0, sizeof(sO.peers)); memset(sO.advert, 0, sizeof(sO.advert));
    memset(sO.presencePeers, 0, sizeof(sO.presencePeers));
    sO.presenceValid = sO.presenceDirty = 0;
    sO.cosmeticsCaps=sO.cosmeticsAuth=sO.cosmeticsDirty=sO.tlsVerified=0;
    sO.cosmeticsHead=sO.cosmeticsCount=0;
    sO.advertDirty = 1; sO.requested = 1; sO.state = SESSION_SEARCHING;
    Unlock();
}
void OnlineLink_LeaveSession(void)
{
    if (!sO.ready) return;
    Lock();
    if (sO.state == SESSION_SEARCHING || sO.state == SESSION_IN) {
        sO.leave = 1;
        memset(sO.presencePeers, 0, sizeof(sO.presencePeers));
        sO.presenceValid = sO.presenceDirty = 0;
        sO.cosmeticsCaps=sO.cosmeticsAuth=sO.cosmeticsDirty=0;
        sO.cosmeticsHead=sO.cosmeticsCount=0;
        if (sO.requested) { sO.requested = 0; sO.state = SESSION_NONE; sO.generation++; }
    }
    Unlock();
}
uint8_t OnlineLink_GetSession(void) { uint8_t v; if (!sO.ready) return SESSION_OFF; Lock(); v = sO.state; Unlock(); return v; }
uint8_t OnlineLink_GetSessionKind(void) { uint8_t v; if (!sO.ready) return 0; Lock(); v = sO.kind; Unlock(); return v; }
uint8_t OnlineLink_InSession(void) { uint8_t v = OnlineLink_GetSession(); return v == SESSION_SEARCHING || v == SESSION_IN; }
uint16_t OnlineLink_MyId(void) { uint16_t v; if (!sO.ready) return 0; Lock(); v = sO.self; Unlock(); return v; }
uint32_t OnlineLink_Generation(void) { uint32_t v; if (!sO.ready) return 0; Lock(); v = sO.generation; Unlock(); return v; }
uint8_t OnlineLink_LastError(void) { uint8_t v; if (!sO.ready) return ONLINE_LINK_ERROR_CONFIG; Lock(); v = sO.error; Unlock(); return v; }
void OnlineLink_GetRoomCode(char out[9]) { if (!out) return; if (!sO.ready) { out[0] = 0; return; } Lock(); memcpy(out, sO.room, 9); Unlock(); }
int OnlineLink_GetPeers(struct LocalPeer *out, int max)
{
    unsigned i; int n = 0; uint32_t now = Now();
    if (!sO.ready || !out || max <= 0) return 0;
    Lock();
    if (sO.state == SESSION_IN) for (i = 0; i < LOCAL_MAX_PEERS && n < max; i++) if (sO.peers[i].valid) {
        out[n] = sO.peers[i];
        out[n].hostedAgoMs = out[n].hosting ? 0 : out[n].lastHostingMs ? now - out[n].lastHostingMs : UINT32_MAX;
        n++;
    }
    Unlock(); return n;
}
void OnlineLink_SetAdvert(uint8_t hosting, uint8_t slot, const uint8_t *data)
{
    uint8_t advert[ONLINE_ADVERT_CLIENT_SIZE];
    if (!sO.ready) return;
    Lock();
    if (sO.kind == ONLINE_ACTIVITY_OVERWORLD) { Unlock(); return; }
    Unlock();
    if (hosting > 1 || (slot > 3 && slot != 255)) { Lock(); sO.fatal = ONLINE_LINK_ERROR_PROTOCOL; Unlock(); return; }
    advert[0] = hosting; advert[1] = slot; advert[2] = data != NULL;
    if (data) memcpy(advert + 3, data, LOCAL_ADVERT_SIZE); else memset(advert + 3, 0, LOCAL_ADVERT_SIZE);
    Lock();
    if (memcmp(sO.advert, advert, sizeof(advert))) { memcpy(sO.advert, advert, sizeof(advert)); sO.advertDirty = 1; }
    Unlock();
}
void OnlineLink_Send(uint16_t dest, const void *data, uint32_t len)
{
    struct Tx *tx;
    if (!sO.ready) return;
    Lock();
    if (sO.state != SESSION_IN) { Unlock(); return; }
    if (sO.kind == ONLINE_ACTIVITY_OVERWORLD) { Unlock(); return; }
    if (!data || !len || len > ONLINE_DATA_MAX) { sO.fatal = ONLINE_LINK_ERROR_PROTOCOL; Unlock(); return; }
    if (!Peer(dest)) {
        /* PEER_LEFT can reach the worker before the game consumes its event.
         * Relay IDs increase monotonically and are never reused in a room. */
        if (!dest || dest == sO.self || dest > sO.seenMax) sO.fatal = ONLINE_LINK_ERROR_PROTOCOL;
        Unlock(); return;
    }
    if (sO.txCount == QUEUE_SIZE) { sO.fatal = ONLINE_LINK_ERROR_QUEUE; Unlock(); return; }
    tx = &sO.tx[(sO.txHead + sO.txCount++) % QUEUE_SIZE];
    tx->body[0] = ONLINE_MSG_DATA; Write16(tx->body + 1, dest);
    memcpy(tx->body + 3, data, len); tx->len = len + 3;
    Unlock();
}
uint8_t OnlineLink_PollEvent(struct LocalEvent *ev)
{
    int got = 0;
    if (!sO.ready || !ev) return 0;
    Lock();
    if (sO.eventCount) { *ev = sO.events[sO.eventHead]; sO.eventHead = (sO.eventHead + 1) % QUEUE_SIZE; sO.eventCount--; got = 1; }
    Unlock(); return got;
}
uint32_t OnlineLink_Milliseconds(void) { return Now(); }
int OnlineLink_SetPresence(const uint8_t data[20])
{
    int accepted = 0;
    if (!sO.ready || !data || !PresenceValid(data)) return 0;
    Lock();
    if (sO.kind == ONLINE_ACTIVITY_OVERWORLD && !sO.leave && !sO.fatal
        && (sO.state == SESSION_SEARCHING || sO.state == SESSION_IN)
        && (!sO.presenceValid || SequenceNewer(Read32(data), Read32(sO.presence)))) {
        memcpy(sO.presence, data, ONLINE_PRESENCE_CLIENT_SIZE);
        sO.presenceValid = sO.presenceDirty = 1; accepted = 1;
    }
    Unlock(); return accepted;
}
int OnlineLink_GetPresence(struct OnlinePresencePeer *out, int max)
{
    int n = 0;
    unsigned i;
    if (!sO.ready || !out || max <= 0) return 0;
    Lock();
    if (sO.kind == ONLINE_ACTIVITY_OVERWORLD && sO.state == SESSION_IN && !sO.leave && !sO.fatal)
        for (i = 0; i < ONLINE_OVERWORLD_VIEW_MAX && n < max; i++)
            if (sO.presencePeers[i].member && sO.presencePeers[i].hasSnapshot)
                out[n++] = sO.presencePeers[i].latest;
    Unlock(); return n;
}

uint8_t OnlineLink_CosmeticsCapabilities(void)
{
    uint8_t value=0;
    if (!sO.ready) return 0;
    Lock(); if (sO.state==SESSION_IN && !sO.leave) value=sO.cosmeticsCaps; Unlock(); return value;
}
uint8_t OnlineLink_CosmeticsTrustHash(uint8_t out[32])
{
    uint8_t ok=0;
    if (!sO.ready || !out) return 0;
    Lock(); if (sO.state==SESSION_IN && sO.tlsVerified && !sO.leave) { memcpy(out,sO.trustHash,32); ok=1; } Unlock(); return ok;
}
uint8_t OnlineLink_CosmeticsAuthenticate(uint8_t action, const uint8_t id[16], const uint8_t secret[32])
{
    uint8_t ok=0;
    if (!sO.ready || !id || !secret || action>1) return 0;
    Lock();
    if (sO.state==SESSION_IN && !sO.leave && sO.cosmeticsCaps==2 && sO.tlsVerified && !sO.cosmeticsDirty) {
        struct Tx *tx=&sO.cosmeticsTx;
        tx->body[0]=ONLINE_MSG_PROFILE_AUTH; tx->body[1]=1; tx->body[2]=action;
        memcpy(tx->body+3,id,16); memcpy(tx->body+19,secret,32);
        tx->len=ONLINE_COSMETICS_AUTH_SIZE+1; sO.cosmeticsAuth=1; sO.cosmeticsDirty=1; ok=1;
    }
    Unlock(); return ok;
}
uint8_t OnlineLink_CosmeticsEquip(uint32_t request, uint32_t revision, uint8_t palette)
{
    uint8_t ok=0;
    if (!sO.ready || !request || palette>=ONLINE_COSMETICS_COUNT) return 0;
    Lock();
    if (sO.state==SESSION_IN && !sO.leave && sO.cosmeticsCaps==2 && sO.tlsVerified && sO.cosmeticsAuth==2 && !sO.cosmeticsDirty) {
        struct Tx *tx=&sO.cosmeticsTx;
        tx->body[0]=ONLINE_MSG_PROFILE_EQUIP; tx->body[1]=1;
        Write32(tx->body+2,request); Write32(tx->body+6,revision); tx->body[10]=palette;
        tx->len=ONLINE_COSMETICS_EQUIP_SIZE+1; sO.cosmeticsDirty=1; ok=1;
    }
    Unlock(); return ok;
}
uint8_t OnlineLink_CosmeticsPoll(struct OnlineCosmeticsState *out)
{
    uint8_t ok=0;
    if (!sO.ready || !out) return 0;
    Lock();
    if (sO.cosmeticsCount) { *out=sO.cosmeticsStates[sO.cosmeticsHead]; sO.cosmeticsHead=(sO.cosmeticsHead+1)%8; sO.cosmeticsCount--; ok=1; }
    Unlock(); return ok;
}
