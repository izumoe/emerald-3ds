#ifndef CTR_ONLINE_PROTOCOL_H
#define CTR_ONLINE_PROTOCOL_H

/* Emerald private relay protocol v1. All multi-byte integers are big endian.
 * Each frame is u16 body_length, u8 type, payload; body_length includes type.
 * No C structs are copied onto the wire. Maximum body_length: 256.
 *
 * Client HELLO: version:u8, action:u8 (0=create,1=join), activity:u8 (0..7),
 * capacity:u8 (2..5 for RFU; requested view40 for activity7 shared overworld),
 * build_id:32 bytes, gameplay_rules:u32, room_code:8 bytes.
 * CREATE uses eight zero bytes for room_code; JOIN uses eight uppercase
 * characters from ABCDEFGHJKLMNPQRSTUVWXYZ23456789. Capacity must match.
 * Server WELCOME: self_id:u16, host_id:u16, room_code:8 bytes.
 * Server PEER_JOIN / PEER_LEFT: peer_id:u16.
 * Client ADVERT: hosting:u8 (0/1), next_slot:u8 (0..3 or 255 when full), has_advert:u8 (0/1),
 * advert:24 bytes. Server prepends source_id:u16. Cached adverts are replayed
 * when joining; peers receive PEER_JOIN before that peer's cached advert.
 * Client DATA: destination_id:u16, data:1..160 bytes. Server substitutes
 * source_id for destination_id. Only another current room member is valid.
 * DATA already in flight to a departed, previously issued guest ID is
 * discarded. IDs are never reused, so it cannot reach a new member.
 * Server ERROR: reason:u8, followed by connection closure.
 * PING / PONG: empty. Either side answers PING with PONG.
 * Client LEAVE: empty, followed by connection closure.
 * Client PRESENCE (activity7 only): sequence:u32, map_group:u8, map_num:u8,
 * elevation:u8 (0..15), facing:u8 (1..4), x:i32, y:i32 (signed Q8 tiles),
 * avatar:u8 (0 male,1 female), motion:u8 (0 idle,1 walk,2 run,3 bike,4 surf),
 * visible:u8 (0/1), reserved:u8 (0). Server prepends source_id:u16.
 * Coordinates are bounded to +/- ONLINE_PRESENCE_COORD_MAX; a sequence is
 * newer when its unsigned difference is1..0x7fffffff, allowing wraparound.
 * The first sequence is unrestricted. Older and duplicate snapshots are
 * discarded. Latest snapshots are replayed after PEER_JOIN to new members.
 * Queued snapshots coalesce by source; reliable controls remain ordered.
 * RFU ADVERT/DATA are rejected in activity7; PRESENCE rejected in RFU rooms.
 * Server PRESENCE_BATCH (type12): count:u8 (1..11), followed by count entries
 * of source_id:u16 and the20-byte snapshot. In activity7 PEER_JOIN/PEER_LEFT
 * describe entry/exit from the recipient's interest set, not the whole room.
 * The same peer ID may re-enter interest later. A presence room can retain
 * its private code after its creator leaves while other players remain.
 *
 * WELCOME comes first, then a PEER_JOIN for every existing peer and any
 * cached adverts. Existing peers receive PEER_JOIN for the new member.
 * The host is always id 1. IDs are never reused during a room's lifetime.
 * Host departure closes the room; other members get HOST_LEFT and close.
 * There is no reconnect/resume token in v1: joining is a fresh connection.
 */
#define ONLINE_PROTOCOL_VERSION 1
#define ONLINE_PROTOCOL_COSMETICS_VERSION 2
#define ONLINE_COSMETICS_SCHEMA 1
#define ONLINE_COSMETICS_COUNT 4
#define ONLINE_COSMETICS_CAPS_SIZE 2
#define ONLINE_COSMETICS_AUTH_SIZE 50
#define ONLINE_COSMETICS_STATE_SIZE 19
#define ONLINE_COSMETICS_EQUIP_SIZE 10
#define ONLINE_COSMETICS_APPEARANCE_SIZE 5
#define ONLINE_BODY_MAX 256
#define ONLINE_CODE_SIZE 8
#define ONLINE_LINK_CODE_ALPHABET "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
#define ONLINE_BUILD_ID_SIZE 32
#define ONLINE_ADVERT_SIZE 24
#define ONLINE_DATA_MAX 160
#define ONLINE_HELLO_SIZE 48
#define ONLINE_WELCOME_SIZE 12
#define ONLINE_ADVERT_CLIENT_SIZE 27
#define ONLINE_ADVERT_SERVER_SIZE 29
#define ONLINE_CAPACITY_MIN 2
#define ONLINE_CAPACITY_MAX 5
#define ONLINE_NEXT_SLOT_MAX 3
#define ONLINE_NEXT_SLOT_NONE 255
#define ONLINE_ACTIVITY_OVERWORLD 7
#define ONLINE_OVERWORLD_VIEW_MAX 40
#define ONLINE_OVERWORLD_CAPACITY ONLINE_OVERWORLD_VIEW_MAX
#define ONLINE_PRESENCE_CLIENT_SIZE 20
#define ONLINE_PRESENCE_SERVER_SIZE 22
#define ONLINE_PRESENCE_COORD_MAX 16776960
#define ONLINE_PRESENCE_BATCH_MAX 11

enum OnlineMessageType {
    ONLINE_MSG_HELLO = 1,
    ONLINE_MSG_WELCOME = 2,
    ONLINE_MSG_PEER_JOIN = 3,
    ONLINE_MSG_ADVERT = 4,
    ONLINE_MSG_DATA = 5,
    ONLINE_MSG_PEER_LEFT = 6,
    ONLINE_MSG_ERROR = 7,
    ONLINE_MSG_PING = 8,
    ONLINE_MSG_PONG = 9,
    ONLINE_MSG_LEAVE = 10,
    ONLINE_MSG_PRESENCE = 11,
    ONLINE_MSG_PRESENCE_BATCH = 12,
    ONLINE_MSG_CAPS = 13,
    ONLINE_MSG_PROFILE_AUTH = 14,
    ONLINE_MSG_PROFILE_STATE = 15,
    ONLINE_MSG_PROFILE_EQUIP = 16,
    ONLINE_MSG_APPEARANCE = 17
};

/* Optional world-only HELLO v2 leaves movement unchanged. WELCOME is followed
 * immediately by CAPS [schema1,enabled0/1]. Credentials are sent only after
 * verified TLS and enabled CAPS. AUTH [1,action0create-or-resume/1resume,id16,
 * secret32]; STATE [1,status,requestBE32,revisionBE32,ownedBE32,equipped,lastRequestBE32];
 * EQUIP [1,requestBE32,expectedRevisionBE32,palette]; APPEARANCE
 * [1,sourceBE16,catalogVersion,palette]. APPEARANCE follows interest JOIN.
 * Status:0ok,1auth,2storage,3unknown,4unowned,5conflict,6unsupported,7busy. */

enum OnlineError {
    ONLINE_ERROR_MALFORMED = 1,
    ONLINE_ERROR_VERSION = 2,
    ONLINE_ERROR_NO_ROOM = 3,
    ONLINE_ERROR_FULL = 4,
    ONLINE_ERROR_BUILD = 5,
    ONLINE_ERROR_RULES = 6,
    ONLINE_ERROR_ACTIVITY = 7,
    ONLINE_ERROR_RATE = 8,
    ONLINE_ERROR_TIMEOUT = 9,
    ONLINE_ERROR_HOST_LEFT = 10,
    ONLINE_ERROR_BUSY = 11,
    ONLINE_ERROR_EXPIRED = 12,
    ONLINE_ERROR_CAPACITY = 13
};

#endif
