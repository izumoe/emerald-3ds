"""Exercise the real Online options actions without a renderer or network."""
from pathlib import Path
import subprocess
import tempfile
from voxel_runtime_test import function

port = Path(__file__).resolve().parents[1]
source = (port / 'src/3ds_bottom_options.inc').read_text()
bottom = (port / 'src/3ds_bottom_ui.c').read_text()
# Preserve the existing menus: this feature belongs to one Options group.
assert 'GROUP("ONLINE", sRowsOnline)' in source
assert 'memcpy(probe.onlineText, shown->onlineText' in bottom
assert 'memcmp(now->onlineText, shown->onlineText' in bottom
assert 'CtrLocale_ToGame(text, sizeof(text), message)' in source
fixture = r'''
#include <assert.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include "3ds_presence.h"
typedef int bool8;
#define TRUE 1
#define FALSE 0
#define ARRAY_COUNT(a) (sizeof(a) / sizeof((a)[0]))
#define SE_SELECT 1
enum { ONLINE_STATUS, ONLINE_ROOM, ONLINE_NEARBY, ONLINE_CREATE, ONLINE_JOIN, ONLINE_LEAVE };
typedef struct { char onlineText[3][64]; } ViewState;
static int idle = 1, linked, unionRoom, creates, joins, leaves, keyboardOK, keyboardChangesField, sounds;
static int sSwallow, sForceRedraw;
static unsigned nearby;
static enum CtrPresenceStatus status;
static const char *error;
static char joinedCode[9];
static int FieldIdle(void) { return idle; }
static int MenuHelpers_IsLinkActive(void) { return linked; }
static int InUnionRoom(void) { return unionRoom; }
static void PlaySE(int id) { (void)id; ++sounds; }
enum CtrPresenceStatus CtrPresence_Status(void) { return status; }
int CtrPresence_Create(void) { ++creates; return 1; }
int CtrPresence_Join(const char *code) { ++joins; memcpy(joinedCode, code, 9); return 1; }
void CtrPresence_Leave(void) { ++leaves; }
void CtrPresence_GetRoomCode(char out[9]) { memcpy(out, "ABCD2345", 9); }
unsigned CtrPresence_NearbyCount(void) { return nearby; }
const char *CtrPresence_GetErrorText(void) { return error; }
static int CtrOnlineUi_ReadRoomCode(char out[9]) {
    memcpy(out, "EFGH6789", 9);
    if (keyboardChangesField) idle = 0;
    return keyboardOK;
}
'''
for name in ('OnlineCanStart', 'OnlineRowLive', 'OnlineAction', 'SnapshotOnlineOptions'):
    fixture += ('static bool8 ' if name in ('OnlineCanStart', 'OnlineRowLive') else 'static void ') + function(source, name) + '\n'
fixture += r'''
int main(void) {
    ViewState view = {0};
    status = CTR_PRESENCE_OFF;
    assert(OnlineRowLive(ONLINE_CREATE) && OnlineRowLive(ONLINE_JOIN));
    assert(!OnlineRowLive(ONLINE_STATUS) && !OnlineRowLive(ONLINE_LEAVE));
    idle = 0; OnlineAction(ONLINE_CREATE); assert(creates == 0);
    idle = 1; linked = 1; OnlineAction(ONLINE_JOIN); assert(joins == 0);
    linked = 0; unionRoom = 1; assert(!OnlineCanStart());
    unionRoom = 0; OnlineAction(ONLINE_CREATE); assert(creates == 1 && sForceRedraw);
    keyboardOK = 0; OnlineAction(ONLINE_JOIN); assert(joins == 0 && sSwallow);
    keyboardOK = 1; keyboardChangesField = 1; OnlineAction(ONLINE_JOIN); assert(joins == 0);
    idle = 1; keyboardChangesField = 0; OnlineAction(ONLINE_JOIN);
    assert(joins == 1 && strcmp(joinedCode, "EFGH6789") == 0);
    for (status = CTR_PRESENCE_CONNECTING; status <= CTR_PRESENCE_LEAVING; ++status) {
        assert(!OnlineCanStart());
        OnlineAction(ONLINE_CREATE); OnlineAction(ONLINE_JOIN);
    }
    assert(creates == 1 && joins == 1);
    status = CTR_PRESENCE_CONNECTING; OnlineAction(ONLINE_LEAVE); assert(leaves == 1);
    status = CTR_PRESENCE_CONNECTED; OnlineAction(ONLINE_LEAVE); assert(leaves == 2);
    status = CTR_PRESENCE_LEAVING; OnlineAction(ONLINE_LEAVE); assert(leaves == 2);
    status = CTR_PRESENCE_CONNECTED; nearby = 40; SnapshotOnlineOptions(&view);
    assert(strcmp(view.onlineText[0], "STATUS: CONNECTED") == 0);
    assert(strcmp(view.onlineText[1], "ROOM: ABCD2345") == 0);
    assert(strcmp(view.onlineText[2], "NEARBY TRAINERS: 40") == 0);
    nearby = 3; SnapshotOnlineOptions(&view);
    assert(strcmp(view.onlineText[2], "NEARBY TRAINERS: 3") == 0);
    status = CTR_PRESENCE_ERROR;
    error = "The server certificate could not be verified. Check your server settings and CA certificate.";
    SnapshotOnlineOptions(&view);
    char combined[192];
    snprintf(combined, sizeof(combined), "%s%s%s", view.onlineText[0], view.onlineText[1], view.onlineText[2]);
    assert(strcmp(combined, error) == 0 && OnlineCanStart());
    error = "Retry."; SnapshotOnlineOptions(&view);
    assert(strcmp(view.onlineText[0], "Retry.") == 0 && !view.onlineText[1][0] && !view.onlineText[2][0]);
    error = NULL; SnapshotOnlineOptions(&view);
    assert(strcmp(view.onlineText[0], "The online connection failed. Please try again.") == 0);
    char longError[320]; memset(longError, 'x', sizeof(longError) - 1); longError[319] = 0;
    error = longError; SnapshotOnlineOptions(&view);
    for (unsigned i = 0; i < 3; ++i) assert(strlen(view.onlineText[i]) == 63);
    assert(sounds == 6);
    puts("presence options actions and live snapshots: PASS");
}
'''
with tempfile.TemporaryDirectory(prefix='presence-ui-test-') as temporary:
    path = Path(temporary)
    (path / 'fixture.c').write_text(fixture)
    subprocess.run(['cc', '-std=c99', '-Wall', '-Wextra', '-Werror', '-I' + str(port / 'include'),
                    str(path / 'fixture.c'), '-o', str(path / 'fixture')], check=True)
    subprocess.run([str(path / 'fixture')], check=True)
