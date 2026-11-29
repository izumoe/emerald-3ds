"""Exercise the real RFU channel assembler with ordered and malformed traffic."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from voxel_runtime_test import ROOT, function


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--cc', default='gcc')
    parser.add_argument('--sanitize', action='store_true')
    args = parser.parse_args()
    rfu = (ROOT / 'src/3ds_rfu_adapter.c').read_text()
    # Extract definitions too, so limits and queue layout track production.
    start = rfu.index('#define CHANNEL_MSG_MAX ')
    end = rfu.index('static void ChannelReceive(', start)
    definitions = rfu[start:end]
    source = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;
#define ARRAY_COUNT(a) (sizeof(a) / sizeof((a)[0]))
#define RFU_CHILD_MAX 4
#define CTR_LOG_ERROR 1
#define TRACE(...) ((void)0)
enum { AD_HOST = 1, AD_CHILD = 5, PEER_BATTLE = 6, PEER_BLOCK = 7 };
static struct {
    u8 state;
    u32 hostFramesIn;
    struct { bool active; u16 id; } children[RFU_CHILD_MAX];
} sA;
static unsigned forwarded, malformed, forwardedSize;
static u8 forwardedData[1024];
static void CtrLog_Write(int level, const char *format, ...) {
    (void)level; (void)format; ++malformed;
}
static u8 PlatformRfuPlayerIndexForSlot(u8 slot) { return slot + 1; }
static void ChannelSendAll(u8 type, const u8 *data, u16 size, u16 except) {
    (void)type; (void)except;
    ++forwarded; forwardedSize = size;
    assert(size <= sizeof(forwardedData));
    memcpy(forwardedData, data, size);
}
'''
    source += definitions
    source += function(rfu, 'static void QueuePushMessage(')
    # Require the definition rather than its forward declaration.
    source += function(rfu, 'static void ChannelReceive(u8 type, u16 from, const u8 *msg, u32 len)\n{')
    source += r'''
static void Reset(void) {
    memset(&sA, 0, sizeof(sA));
    memset(&sBattleQueue, 0, sizeof(sBattleQueue));
    memset(&sBlockQueue, 0, sizeof(sBlockQueue));
    /* Poison old buffers: no result may contain bytes not supplied now. */
    memset(sParts, 0xa5, sizeof(sParts));
    for (unsigned i = 0; i < ARRAY_COUNT(sParts); ++i) sParts[i].from = 0;
    sA.state = AD_CHILD;
    forwarded = malformed = forwardedSize = 0;
}
static void Fragment(u8 type, u16 peer, u16 total, u16 offset,
                     const u8 *bytes, unsigned length) {
    u8 message[CHANNEL_MSG_MAX + 4];
    assert(length <= CHANNEL_MSG_MAX);
    message[0] = total; message[1] = total >> 8;
    message[2] = offset; message[3] = offset >> 8;
    memcpy(message + 4, bytes, length);
    ChannelReceive(type, peer, message, length + 4);
}
static void NoDelivery(void) {
    assert(!sBattleQueue.count && !sBlockQueue.count && !forwarded);
}
int main(void) {
    const u8 payload[] = {0, 1, 2, 3, 4, 5, 6, 7};
    u8 full[CHANNEL_MSG_MAX];
    for (unsigned i = 0; i < sizeof(full); ++i) full[i] = i ^ (i >> 8);

    Reset();
    Fragment(PEER_BATTLE, 1, 8, 0, payload, 8);
    assert(sBattleQueue.count == 1 && sBattleQueue.len[0] == 8);
    assert(!memcmp(sBattleQueue.data[0], payload, 8) && !malformed);

    Reset();
    Fragment(PEER_BATTLE, 1, 8, 0, payload, 3); NoDelivery();
    Fragment(PEER_BATTLE, 1, 8, 3, payload + 3, 5);
    assert(sBattleQueue.count == 1 && !memcmp(sBattleQueue.data[0], payload, 8));

    /* All legal chunk boundaries, including a one-byte final fragment. */
    for (unsigned split = 1; split < 8; ++split) {
        Reset();
        Fragment(PEER_BATTLE, 1, 8, 0, payload, split);
        Fragment(PEER_BATTLE, 1, 8, split, payload + split, 8 - split);
        assert(sBattleQueue.count == 1 && !memcmp(sBattleQueue.data[0], payload, 8));
    }

    Reset();
    for (unsigned offset = 0; offset < sizeof(full); offset += CHANNEL_CHUNK) {
        unsigned length = sizeof(full) - offset;
        if (length > CHANNEL_CHUNK) length = CHANNEL_CHUNK;
        Fragment(PEER_BATTLE, 1, sizeof(full), offset, full + offset, length);
    }
    assert(sBattleQueue.count == 1 && sBattleQueue.len[0] == sizeof(full));
    assert(!memcmp(sBattleQueue.data[0], full, sizeof(full)) && !malformed);

    Reset();
    Fragment(PEER_BATTLE, 1, 8, 3, payload + 3, 5);
    assert(malformed); NoDelivery();

    Reset();
    Fragment(PEER_BATTLE, 1, 8, 0, payload, 3);
    Fragment(PEER_BATTLE, 1, 8, 4, payload + 4, 4); /* gap */
    Fragment(PEER_BATTLE, 1, 8, 3, payload + 3, 5);
    assert(malformed >= 2); NoDelivery();

    Reset();
    Fragment(PEER_BATTLE, 1, 8, 0, payload, 3);
    Fragment(PEER_BATTLE, 1, 8, 3, payload + 3, 2);
    Fragment(PEER_BATTLE, 1, 8, 3, payload + 3, 2); /* duplicate */
    Fragment(PEER_BATTLE, 1, 8, 5, payload + 5, 3);
    assert(malformed >= 2); NoDelivery();

    Reset();
    Fragment(PEER_BATTLE, 1, 8, 0, payload, 3);
    Fragment(PEER_BATTLE, 1, 8, 0, payload, 3); /* duplicate first */
    Fragment(PEER_BATTLE, 1, 8, 3, payload + 3, 5);
    assert(malformed >= 2); NoDelivery();
    Fragment(PEER_BATTLE, 1, 8, 0, payload, 8); /* fresh valid message */
    assert(sBattleQueue.count == 1 && !memcmp(sBattleQueue.data[0], payload, 8));

    Reset();
    Fragment(PEER_BATTLE, 1, 8, 0, payload, 3);
    Fragment(PEER_BATTLE, 1, 7, 3, payload + 3, 4); /* changed total */
    NoDelivery(); assert(malformed);
    Fragment(PEER_BATTLE, 1, 8, 3, payload + 3, 5);
    NoDelivery();

    Reset();
    Fragment(PEER_BATTLE, 1, 0, 0, payload, 0);
    Fragment(PEER_BATTLE, 1, CHANNEL_MSG_MAX + 1, 0, payload, 1);
    Fragment(PEER_BATTLE, 1, 8, 8, payload, 1);
    Fragment(PEER_BATTLE, 1, 8, 0, payload, 0);
    Fragment(PEER_BATTLE, 0, 8, 0, payload, 8);
    ChannelReceive(PEER_BATTLE, 1, payload, 3);
    assert(malformed == 6); NoDelivery();

    /* Peer and channel assemblies cannot borrow one another's bytes. */
    Reset();
    Fragment(PEER_BATTLE, 1, 8, 0, payload, 3);
    Fragment(PEER_BLOCK, 1, 8, 0, payload, 4);
    Fragment(PEER_BATTLE, 2, 8, 0, payload, 2);
    Fragment(PEER_BLOCK, 1, 8, 4, payload + 4, 4);
    assert(sBlockQueue.count == 1 && !memcmp(sBlockQueue.data[0], payload, 8));
    assert(sBlockQueue.after[0] == 2 && !sBattleQueue.count);
    Fragment(PEER_BATTLE, 2, 8, 2, payload + 2, 6);
    Fragment(PEER_BATTLE, 1, 8, 3, payload + 3, 5);
    assert(sBattleQueue.count == 2 && !malformed);

    Reset();
    sA.state = AD_HOST;
    sA.children[0].active = true; sA.children[0].id = 2;
    Fragment(PEER_BLOCK, 2, 8, 0, payload, 3);
    Fragment(PEER_BLOCK, 2, 8, 3, payload + 3, 5);
    assert(sBlockQueue.count == 1 && sBlockQueue.data[0][0] == 1);
    assert(!memcmp(sBlockQueue.data[0] + 1, payload + 1, 7));
    assert(forwarded == 1 && forwardedSize == 8 && forwardedData[0] == 1);
    assert(!malformed);
    return 0;
}
'''
    with tempfile.TemporaryDirectory(prefix='online-rfu-fragments-') as directory:
        c = Path(directory) / 'fragments.c'
        executable = Path(directory) / 'fragments'
        c.write_text(source)
        flags = ['-fsanitize=address,undefined', '-fno-omit-frame-pointer'] if args.sanitize else []
        subprocess.run([args.cc, '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror',
                        *flags, str(c), '-o', str(executable)], check=True)
        subprocess.run([str(executable)], check=True)
    print('PASS: real RFU assembler delivers contiguous messages and rejects malformed fragments')


if __name__ == '__main__':
    main()
