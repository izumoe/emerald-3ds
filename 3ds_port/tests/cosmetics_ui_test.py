"""Verify wardrobe preview, server-confirmed equip gates, and exit cleanup."""
from pathlib import Path
import subprocess
import tempfile
from voxel_runtime_test import function

port = Path(__file__).resolve().parents[1]
source = (port / 'src/3ds_bottom_options.inc').read_text()
bottom = (port / 'src/3ds_bottom_ui.c').read_text()
# Exercise exit hooks as well as helpers: a preview must never leak into
# exploration when the panel, category, native view or game is left.
assert 'GROUP("WARDROBE", sRowsWardrobe)' in source
assert function(source, 'ShowOptionGroup').index('WardrobeClearPreview();') < function(source, 'ShowOptionGroup').index('sOptPage = cat;')
assert 'WardrobeClearPreview();' in function(source, 'OptionKeys')
for signature in ('LeaveFocus(void)\n{', 'ProcessKeys(u8 mode)\n{', 'CtrBottom_SoftReset(void)\n{'):
    assert 'WardrobeClearPreview();' in function(bottom, signature), signature
frame = function(bottom, 'CtrBottom_Frame(void)\n{')
assert 'WardrobeWatchView(mode == MODE_FIELD && sScreen == SCR_OPTION' in frame
assert frame.index('WardrobeWatchView(') < frame.index('Snapshot(&sState, mode, pressed)')
assert 'probe.wardrobe = shown->wardrobe;' in bottom
assert 'memcmp(&now->wardrobe, &shown->wardrobe' in bottom
fixture = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "3ds_cosmetics.h"
typedef uint8_t u8;
typedef uint32_t u32;
typedef int bool8;
#define TRUE 1
#define FALSE 0
#define SE_SELECT 1
enum { WARDROBE_STATUS, WARDROBE_STYLE, WARDROBE_EQUIP, WARDROBE_OWNED };
typedef struct { u8 status, choice, equipped; u32 owned, generation; char detail[128]; } WardrobeView;
typedef struct { WardrobeView wardrobe; } ViewState;
static u8 sWardrobeChoice;
static bool8 sWardrobeVisible;
static int idle = 1, linked, unionRoom, sForceRedraw, sounds, requests;
static u8 status, equipped, display, requested;
static u32 owned, generation;
static const char *detail = "Profile offline";
static int FieldIdle(void) { return idle; }
static int MenuHelpers_IsLinkActive(void) { return linked; }
static int InUnionRoom(void) { return unionRoom; }
static void PlaySE(int id) { (void)id; ++sounds; }
u8 CtrCosmetics_Status(void) { return status; }
u8 CtrCosmetics_Equipped(void) { return equipped; }
u32 CtrCosmetics_Owned(void) { return owned; }
u32 CtrCosmetics_Generation(void) { return generation; }
const char *CtrCosmetics_StatusText(void) { return detail; }
void CtrCosmetics_Preview(u8 style) { display = style; }
void CtrCosmetics_ClearPreview(void) { display = equipped; }
u8 CtrCosmetics_Equip(u8 style) { ++requests; requested = style; status = CTR_COSMETICS_SAVING; return 1; }
'''
for name, kind in (('WardrobeClearPreview', 'void'), ('WardrobeWatchView', 'void'),
                   ('WardrobeRowLive', 'bool8'), ('WardrobeStep', 'void'), ('SnapshotWardrobe', 'void')):
    fixture += 'static ' + kind + ' ' + function(source, name) + '\n'
fixture += r'''
int main(void) {
    ViewState view = {0};
    status = CTR_COSMETICS_OFFLINE; equipped = 2; display = 2;
    WardrobeWatchView(TRUE); assert(sWardrobeChoice == 2);
    assert(WardrobeRowLive(WARDROBE_STYLE) && !WardrobeRowLive(WARDROBE_EQUIP));
    WardrobeStep(WARDROBE_STYLE, FALSE); assert(display == 3 && equipped == 2);
    WardrobeStep(WARDROBE_STYLE, FALSE); assert(display == 0 && sWardrobeChoice == 0);
    WardrobeStep(WARDROBE_STYLE, TRUE); assert(display == 3);
    WardrobeStep(WARDROBE_EQUIP, FALSE); assert(requests == 0);
    WardrobeWatchView(FALSE); assert(display == 2 && sWardrobeChoice == 2);
    status = CTR_COSMETICS_READY; owned = 15; generation = 7;
    WardrobeWatchView(TRUE);
    assert(!WardrobeRowLive(WARDROBE_EQUIP)); /* already equipped */
    WardrobeStep(WARDROBE_STYLE, TRUE); assert(display == 1 && equipped == 2);
    owned = 1; assert(!WardrobeRowLive(WARDROBE_EQUIP));
    owned = 15; assert(WardrobeRowLive(WARDROBE_EQUIP));
    idle = 0; WardrobeStep(WARDROBE_EQUIP, FALSE); assert(requests == 0);
    idle = 1; linked = 1; assert(!WardrobeRowLive(WARDROBE_STYLE));
    linked = 0; unionRoom = 1; assert(!WardrobeRowLive(WARDROBE_EQUIP));
    unionRoom = 0;
    WardrobeStep(WARDROBE_EQUIP, TRUE); assert(requests == 0);
    WardrobeStep(WARDROBE_EQUIP, FALSE);
    assert(requests == 1 && requested == 1 && status == CTR_COSMETICS_SAVING);
    assert(equipped == 2 && display == 2); /* no optimistic profile change */
    assert(!WardrobeRowLive(WARDROBE_STYLE) && !WardrobeRowLive(WARDROBE_EQUIP));
    SnapshotWardrobe(&view);
    assert(view.wardrobe.choice == 1 && view.wardrobe.equipped == 2);
    assert(view.wardrobe.status == CTR_COSMETICS_SAVING && view.wardrobe.generation == 7);
    /* Simulate an acknowledged profile update; only then is style confirmed. */
    equipped = display = 1; status = CTR_COSMETICS_READY; generation = 8;
    SnapshotWardrobe(&view);
    assert(view.wardrobe.equipped == 1 && view.wardrobe.generation == 8);
    assert(!WardrobeRowLive(WARDROBE_EQUIP));
    WardrobeStep(WARDROBE_STYLE, FALSE); assert(display == 2);
    WardrobeClearPreview(); assert(display == 1 && sWardrobeChoice == 1);
    status = CTR_COSMETICS_ERROR; detail = "The server could not save your style. Try connecting again.";
    SnapshotWardrobe(&view);
    assert(strcmp(view.wardrobe.detail, detail) == 0);
    assert(WardrobeRowLive(WARDROBE_STYLE) && !WardrobeRowLive(WARDROBE_EQUIP));
    status = CTR_COSMETICS_UNAVAILABLE;
    assert(WardrobeRowLive(WARDROBE_STYLE) && !WardrobeRowLive(WARDROBE_EQUIP));
    assert(sForceRedraw && sounds > 0);
    puts("PASS: wardrobe preview, ownership gates, ack-only equip, and exit restoration");
}
'''
with tempfile.TemporaryDirectory(prefix='cosmetics-ui-test-') as temporary:
    path = Path(temporary)
    (path / 'fixture.c').write_text(fixture)
    subprocess.run(['cc', '-std=c99', '-Wall', '-Wextra', '-Werror', '-I' + str(port / 'include'),
                    str(path / 'fixture.c'), '-o', str(path / 'fixture')], check=True)
    subprocess.run([str(path / 'fixture')], check=True)
