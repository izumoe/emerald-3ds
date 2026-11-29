"""Exercise the actual session gates, cancellation and elapsed-time waits."""
from pathlib import Path
import argparse
import re
import subprocess
import tempfile

from voxel_runtime_test import function

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--tree', type=Path, help='prepared pokeemerald tree (or its 3ds_port directory)')
args = parser.parse_args()
port = Path(__file__).resolve().parents[1]
if args.tree:
    production = args.tree.resolve()
    if production.name == '3ds_port':
        production = production.parent
elif (port.parent / 'src/local_session.c').exists():
    production = port.parent
else:
    production = next((p for p in (port.parent / 'build/production', port.parent / 'build/upstream')
                       if (p / 'src/local_session.c').exists()), None)
if production is None or not (production / 'src/local_session.c').exists():
    raise SystemExit('Prepare the game tree first, or pass --tree /path/to/prepared/tree')
session = (production / 'src/local_session.c').read_text()
scripts = (production / 'data/scripts/cable_club.inc').read_text()


def block(label):
    return re.split(r'\n[A-Za-z0-9_]+::\n', scripts.split(label + '::\n', 1)[1], maxsplit=1)[0]


# Session selection happens only after the activity is known. Existing trade,
# record and multiplayer entry paths must not acquire an online session first.
assert 'LocalSession' not in block('CableClub_EventScript_DirectCornerAttendant')
selection = block('CableClub_EventScript_SaveAndChooseLinkLeader')
assert 'case LINK_GROUP_SINGLE_BATTLE, CableClub_EventScript_ChooseBattleConnection' in selection
assert 'case LINK_GROUP_DOUBLE_BATTLE, CableClub_EventScript_ChooseBattleConnection' in selection
assert 'goto CableClub_EventScript_NearbyDirectSession' in selection
assert 'LINK_GROUP_TRADE' not in selection and 'LINK_GROUP_MULTI_BATTLE' not in selection
assert 'LocalSession_UseNearby' in block('CableClub_EventScript_LocalSession')
assert 'LocalSession_CanEnter' in block('CableClub_EventScript_NearbyDirectSession')
assert 'LOCAL_SESSION_IN' in block('CableClub_EventScript_ConnectOnlineRoom')

# Scripts are preprocessed with PORT_BRIDGE only (full.mk's BRIDGE_FLAGS),
# whereas game C files also have PLATFORM_3DS. Exercise the actual script
# preprocessing pipeline so a wrong guard cannot silently remove the UI.
preproc = production / 'tools/preproc/preproc'
if not preproc.exists():
    raise SystemExit('Build the production preproc tool before this test')
assembly = subprocess.check_output([str(preproc), 'data/event_scripts.s', 'charmap.txt'], cwd=production)
processed = subprocess.check_output(
    ['cpp', '-P', '-Iinclude', '-I.', '-DPORT_BRIDGE', '-'],
    input=assembly, cwd=production,
).decode()
assert 'CableClub_EventScript_ChooseBattleConnection:' in processed
assert 'CableClub_EventScript_OnlineBattleRole:' in processed
assert re.search(r'multichoice\s+0,\s*0,\s*114,\s*', processed)
assert re.search(r'multichoice\s+0,\s*0,\s*115,\s*', processed)
assert 'MULTI_PORT_BATTLE_CONNECTION' not in processed
assert 'MULTI_PORT_ONLINE_ROOM' not in processed

fixture = r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
typedef uint8_t u8;
typedef uint16_t u16;
typedef int16_t s16;
typedef uint32_t u32;
typedef u8 bool8;
#define TRUE 1
#define FALSE 0
#define WAIT_LOCAL_MS 10000
#define WAIT_ONLINE_MS 30000
#define LEAVE_FRAMES 30
#define LOCAL_SESSION_OFF 0
#define LOCAL_SESSION_SEARCHING 1
#define LOCAL_SESSION_IN 2
#define LOCAL_SESSION_FAILED 3
#define LOCAL_SESSION_NONE 4
#define LOCAL_KIND_ANY 0
#define LOCAL_KIND_DIRECT_CORNER 2
#define B_BUTTON 2
#define JOY_NEW(key) (pressed & (key))
#define ARRAY_COUNT(a) (sizeof(a) / sizeof((a)[0]))
#define MAP_UNION_ROOM 1
#define MAP_TRADE_CENTER 2
#define MAP_RECORD_CORNER 3
#define MAP_BATTLE_COLOSSEUM_2P 4
#define MAP_BATTLE_COLOSSEUM_4P 5
#define MAP_GROUP(map) 0
#define MAP_NUM(map) (map)
static u16 gSpecialVar_0x800A, gSpecialVar_Result;
static struct { s16 data[16]; } gTasks[16];
static struct { void (*callback2)(void); } gMain;
static struct { struct { int mapGroup, mapNum; } location; } save, *gSaveBlock1Ptr = &save;
static u8 state, kind, online, pressed, destroyed, resumed, leaves;
static u8 locked, scriptEnabled, starts;
static u32 clockMs;
static u8 gStringVar1[256];
#define CHAR_A 'A'
#define CHAR_a 'a'
#define CHAR_0 '0'
#define CHAR_SPACE ' '
#define CHAR_PERIOD '.'
#define CHAR_HYPHEN '-'
#define CHAR_COLON ':'
#define CHAR_QUESTION_MARK '?'
#define CHAR_NEWLINE 254
#define EOS 255
static const char *LocalLink_OnlineErrorText(void) { return "The other player has a different game build."; }
static u8 LocalLink_GetSession(void) { return state; }
static u8 LocalLink_GetSessionKind(void) { return kind; }
static u8 LocalLink_IsOnline(void) { return online; }
static u32 LocalLink_Milliseconds(void) { return clockMs; }
static void LocalLink_StartSession(u8 k) { kind = k; state = LOCAL_SESSION_SEARCHING; starts++; }
static void LocalLink_LeaveSession(void) { leaves++; }
static int LocalLink_SetOnline(u8 on) {
    if (on != online && (state == LOCAL_SESSION_IN || state == LOCAL_SESSION_SEARCHING)) return 0;
    online = on; return 1;
}
static u8 CreateTask(void (*f)(u8), u8 priority) { (void)f; (void)priority; return 3; }
static void DestroyTask(u8 id) { assert(id == 3); destroyed++; }
static void ScriptContext_Enable(void) { resumed++; }
static bool8 ScriptContext_IsEnabled(void) { return scriptEnabled; }
static bool8 ArePlayerFieldControlsLocked(void) { return locked; }
static void CB2_Overworld(void) {}
'''
for name in (
    'static u8 CounterKind(void)',
    'u16 LocalSession_Start(void)',
    'u16 LocalSession_CanEnter(void)',
    'u16 LocalSession_UseNearby(void)',
    'static u8 OnlineAsciiChar(unsigned char c)',
    'void LocalSession_CopyOnlineError(void)',
):
    fixture += function(session, name)
fixture += '#define tStartLo data[0]\n#define tStartHi data[1]\n'
fixture += function(session, 'static void Task_WaitForSession(u8 taskId)')
fixture += function(session, 'void LocalSession_Wait(void)')
fixture += function(session, 'static bool8 InLinkRoom(void)')
fixture += function(session, 'void LocalSession_Update(void)')
fixture += r'''
static void begin(u8 isOnline, u32 now) {
    online = isOnline; state = LOCAL_SESSION_SEARCHING; clockMs = now;
    pressed = destroyed = resumed = leaves = 0; LocalSession_Wait();
}
int main(void) {
    gSpecialVar_0x800A = LOCAL_KIND_DIRECT_CORNER;
    state = LOCAL_SESSION_IN; kind = LOCAL_KIND_DIRECT_CORNER; online = 0;
    assert(LocalSession_CanEnter()); assert(LocalSession_Start()); assert(!starts);
    online = 1;
    assert(!LocalSession_CanEnter()); // no legacy trade/minigame gate admits online
    assert(!LocalSession_UseNearby()); assert(online); // cannot replace an active backend
    state = LOCAL_SESSION_NONE;
    assert(LocalSession_UseNearby()); assert(!online);
    assert(!LocalSession_Start()); assert(starts == 1);
    kind = 3; state = LOCAL_SESSION_IN;
    assert(!LocalSession_CanEnter());

    begin(1, 100);
    for (int i = 0; i < 60000; i++) Task_WaitForSession(3);
    assert(!destroyed && !resumed && !leaves); // game frames do not consume a timeout
    clockMs = 30099; Task_WaitForSession(3); assert(!destroyed);
    clockMs = 30100; Task_WaitForSession(3);
    assert(destroyed == 1 && resumed == 1 && leaves == 1 && gSpecialVar_Result == LOCAL_SESSION_FAILED);

    begin(0, UINT32_MAX - 4999u);
    clockMs += 9999u; Task_WaitForSession(3); assert(!destroyed);
    clockMs++; Task_WaitForSession(3);
    assert(destroyed == 1 && gSpecialVar_Result == LOCAL_SESSION_FAILED);

    begin(1, 100); pressed = B_BUTTON; Task_WaitForSession(3);
    assert(destroyed == 1 && leaves == 1 && gSpecialVar_Result == LOCAL_SESSION_NONE);
    begin(1, 100); state = LOCAL_SESSION_IN; Task_WaitForSession(3);
    assert(destroyed == 1 && resumed == 1 && !leaves && gSpecialVar_Result == LOCAL_SESSION_IN);

    leaves = 0; gMain.callback2 = CB2_Overworld; save.location.mapNum = MAP_BATTLE_COLOSSEUM_2P;
    for (int i = 0; i < 60; i++) LocalSession_Update();
    assert(!leaves); // a battle room stays joined
    save.location.mapNum = 99;
    for (int i = 0; i < 29; i++) LocalSession_Update();
    assert(!leaves); LocalSession_Update(); assert(leaves == 1);
    LocalSession_CopyOnlineError();
    char reason[256]; int n = 0, column = 0;
    while (gStringVar1[n] != EOS) {
        if (gStringVar1[n] == CHAR_NEWLINE) { assert(column <= 28); reason[n] = ' '; column = 0; }
        else { reason[n] = gStringVar1[n]; column++; }
        n++;
    }
    reason[n] = 0;
    assert(column <= 28 && !strcmp(reason, LocalLink_OnlineErrorText()));
    return 0;
}
'''

normalization = r'''
#include "3ds_online_ui.h"
#include <assert.h>
#include <string.h>
int main(void) {
    char code[9] = "PRESERVE";
    assert(CtrOnlineUi_NormalizeRoomCode(code, "ab2cd9ef"));
    assert(!strcmp(code, "AB2CD9EF"));
    assert(!CtrOnlineUi_NormalizeRoomCode(code, ""));
    assert(!CtrOnlineUi_NormalizeRoomCode(code, "ABC"));
    assert(!CtrOnlineUi_NormalizeRoomCode(code, "ABC DEF3"));
    assert(!CtrOnlineUi_NormalizeRoomCode(code, "ABCDEFGH1"));
    assert(!CtrOnlineUi_NormalizeRoomCode(code, "ABCDEFIO"));
    assert(!CtrOnlineUi_NormalizeRoomCode(code, "ABCDEF01"));
    assert(!CtrOnlineUi_NormalizeRoomCode(code, "ABCD\xC3\xA9" "F1"));
    assert(!strcmp(code, "AB2CD9EF")); // rejection does not partially overwrite
    return 0;
}
'''
with tempfile.TemporaryDirectory() as directory:
    tmp = Path(directory)
    for name, source, extra in (
        ('session', fixture, []),
        ('code', normalization, [str(port / 'src/3ds_online_ui.c')]),
    ):
        path = tmp / (name + '.c')
        path.write_text(source)
        exe = tmp / name
        subprocess.run(['cc', '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror',
                        '-I' + str(port / 'include'), str(path), *extra,
                        '-o', str(exe)], check=True)
        subprocess.run([str(exe)], check=True)
print('PASS: online entry gates, monotonic waits, cancellation and room codes')
