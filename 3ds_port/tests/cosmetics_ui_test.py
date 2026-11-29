"""Verify Mart wardrobe modal input, ownership, ack-only equip and restoration."""
from pathlib import Path
import re
import subprocess
import tempfile
from voxel_runtime_test import function

port = Path(__file__).resolve().parents[1]
source = (port / 'src/3ds_bottom_wardrobe.inc').read_text()
bottom = (port / 'src/3ds_bottom_ui.c').read_text()
options = (port / 'src/3ds_bottom_options.inc').read_text()
assert 'WARDROBE' not in options and 'Wardrobe' not in options
assert 'GROUP("ONLINE", sRowsOnline)' in options
assert '|| sWardrobeOpen ? 0 : held' in bottom
assert 'WardrobeClose();' in function(bottom, 'CtrBottom_SoftReset(void)\n{')
assert 'SnapshotWardrobe(s);' in function(bottom, 'Snapshot(ViewState *s, u8 mode, u8 pressed)')
assert 'WardrobeTap(in->touchX, in->touchY)' in bottom
assert 'probe.wardrobe = shown->wardrobe;' in bottom
assert 'memcmp(&now->wardrobe, &shown->wardrobe' in bottom
# The render path consumes copied art, never disk pointers or allocations.
draw = function(source, 'DrawWardrobe(const ViewState *s)')
assert 'CtrAvatarPalette_Apply' in draw
assert 'Ascii("WARDROBE")' in draw and 'POKEMART WARDROBE' not in draw
assert 'DrawWardrobeIcon(18, 6)' in draw
for forbidden in ('ResolveAsset', 'ResolveSprite', 'malloc(', 'ReadRomfs('):
    assert forbidden not in draw
assert all(';' not in text for text in re.findall(r'"([^"\n]*)"', draw))
fixture = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "3ds_cosmetics.h"
typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;
typedef int bool8;
#define TRUE 1
#define FALSE 0
#define SE_SELECT 1
#define ARRAY_COUNT(a) (sizeof(a) / sizeof((a)[0]))
#define MODE_FIELD 1
#define FOCUS_NONE 255
#define INSIDE_NONE 0
#define CTR_SOFT_RESET_KEYS 0xF00
#define CB2_Overworld ((void *)1)
#define HIT_NONE 255
#define B_BUTTON 1
#define A_BUTTON 2
#define DPAD_UP 4
#define DPAD_DOWN 8
#define L_BUTTON 16
#define R_BUTTON 32
typedef struct { u8 open, facing, status, choice, equipped; u32 owned, generation; char detail[128]; } WardrobeView;
typedef struct { WardrobeView wardrobe; } ViewState;
static u8 sWardrobeChoice, sWardrobeFacing;
static bool8 sWardrobeOpen, sWardrobeAwaitRelease;
static struct { u8 screen, focus, inside, optFocus; } sWardrobeReturn;
static struct { int ready; } sRes = {1};
static struct { void *callback2; int inBattle; } gMain = {CB2_Overworld, 0};
static struct { int active; } gPaletteFade, sSession;
static struct { int active, bag, pressed; } sTouch;
static int sBoxSearch, sFavoritesOpen, sMapFly, sDexNotes, gSoftResetDisabled;
static int scriptLocked = 1;
static u8 sScreen = 3, sFocus = 8, sInside = 2, sOptFocus = 1;
static int mode = MODE_FIELD, linked, unionRoom, native, whole, artOK = 1;
static int sForceRedraw, sSwallow, sounds, requests, iconPixels;
static u16 PackRgb(unsigned r, unsigned g, unsigned b) { return (r << 8) ^ (g << 4) ^ b; }
static void FillRect(int x, int y, int w, int h, u16 colour) {
    assert(x >= 18 && x + w <= 48 && y >= 6 && y + h <= 30);
    assert(w == 2 && h == 2 && colour);
    ++iconPixels;
}
static u8 status, equipped, display, requested;
static u32 owned, generation;
static const char *detail = "Profile offline";
static int CurrentMode(void) { return mode; }
static int MenuHelpers_IsLinkActive(void) { return linked; }
static int InUnionRoom(void) { return unionRoom; }
static int CtrVideo_BottomInUse(void) { return native; }
static int CtrVideo_BottomWhole(void) { return whole; }
static int WardrobeLoadArt(void) { return artOK; }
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
for name, kind in (('CtrBottom_OpenWardrobe', 'int'), ('CtrBottom_OpenWardrobeStyle', 'int'), ('CtrBottom_WardrobeIsOpen', 'int'),
                   ('WardrobeClose', 'void'), ('WardrobeCanEquip', 'bool8'), ('WardrobeSelect', 'void'),
                   ('WardrobeEquip', 'void'), ('WardrobeKeys', 'void'), ('WardrobeTap', 'void'),
                   ('SnapshotWardrobe', 'void'), ('DrawWardrobeIcon', 'void')):
    fixture += ('static ' if name.startswith('Wardrobe') or name in ('SnapshotWardrobe', 'DrawWardrobeIcon') else '') + kind + ' ' + function(source, name + '(') + '\n'
fixture += 'uint16_t ' + function(bottom, 'CtrBottom_FilterKeys(uint16_t held)') + '\n'
fixture += r'''
int main(void) {
    ViewState view = {0};
    DrawWardrobeIcon(18, 6);
    assert(iconPixels > 50);
    status = CTR_COSMETICS_OFFLINE; equipped = display = 2;
    assert(CtrBottom_OpenWardrobe() && CtrBottom_WardrobeIsOpen());
    assert(!CtrBottom_OpenWardrobe()); /* cannot nest */
    assert(sWardrobeChoice == 2 && !WardrobeCanEquip());
    WardrobeKeys(A_BUTTON, 0, A_BUTTON); assert(requests == 0); /* opening press swallowed */
    WardrobeKeys(0, 0, 0);
    WardrobeKeys(DPAD_DOWN, 0, DPAD_DOWN); assert(display == 3 && equipped == 2);
    WardrobeKeys(DPAD_DOWN, 0, DPAD_DOWN); assert(display == 0);
    WardrobeKeys(DPAD_UP, 0, DPAD_UP); assert(display == 3);
    WardrobeKeys(R_BUTTON, 0, R_BUTTON); assert(sWardrobeFacing == 1);
    WardrobeKeys(L_BUTTON, 0, L_BUTTON); assert(sWardrobeFacing == 0);
    WardrobeKeys(A_BUTTON, 0, A_BUTTON); assert(requests == 0);
    sScreen = 7; sFocus = sInside = sOptFocus = 0;
    WardrobeKeys(B_BUTTON, 0, B_BUTTON);
    assert(!CtrBottom_WardrobeIsOpen() && display == 2 && sSwallow);
    assert(sScreen == 3 && sFocus == 8 && sInside == 2 && sOptFocus == 1);
    linked = 1; assert(!CtrBottom_OpenWardrobe()); linked = 0;
    mode = 2; assert(!CtrBottom_OpenWardrobe()); mode = MODE_FIELD;
    native = 1; assert(!CtrBottom_OpenWardrobe()); native = 0;
    whole = 1; assert(!CtrBottom_OpenWardrobe()); whole = 0;
    sBoxSearch = 1; assert(!CtrBottom_OpenWardrobe()); sBoxSearch = 0;
    artOK = 0; assert(!CtrBottom_OpenWardrobe()); artOK = 1;
    /* No FieldIdle requirement: normal clerk script/control locks are allowed. */
    status = CTR_COSMETICS_READY; owned = 15; generation = 7;
    assert(CtrBottom_OpenWardrobe()); WardrobeKeys(0, 0, 0);
    assert(!WardrobeCanEquip()); /* already confirmed */
    WardrobeTap(180, 82); assert(display == 1 && equipped == 2);
    owned = 1; assert(!WardrobeCanEquip());
    owned = 15; assert(WardrobeCanEquip());
    WardrobeTap(190, 180);
    assert(requests == 1 && requested == 1 && status == CTR_COSMETICS_SAVING);
    assert(equipped == 2 && display == 2); /* no optimistic change */
    WardrobeKeys(DPAD_DOWN, 0, DPAD_DOWN); assert(sWardrobeChoice == 1);
    SnapshotWardrobe(&view);
    assert(view.wardrobe.open && view.wardrobe.choice == 1 && view.wardrobe.equipped == 2);
    assert(view.wardrobe.status == CTR_COSMETICS_SAVING && view.wardrobe.generation == 7);
    equipped = display = 1; status = CTR_COSMETICS_READY; generation = 8;
    SnapshotWardrobe(&view);
    assert(view.wardrobe.equipped == 1 && view.wardrobe.generation == 8 && !WardrobeCanEquip());
    WardrobeSelect(2); assert(display == 2);
    WardrobeKeys(0, 1, 0); assert(!sWardrobeOpen && display == 1);
    status = CTR_COSMETICS_ERROR; detail = "The server could not save your style. Try connecting again.";
    assert(CtrBottom_OpenWardrobe()); WardrobeKeys(0, 0, 0);
    SnapshotWardrobe(&view); assert(strcmp(view.wardrobe.detail, detail) == 0);
    WardrobeSelect(3); assert(display == 3 && !WardrobeCanEquip());
    WardrobeTap(40, 180); assert(!sWardrobeOpen && display == 1);
    /* A native shop modal is independent of the clerk's persistent lock.
     * It restores the prior HUD filter and only swallows the close key. */
    sFocus = FOCUS_NONE; sInside = 0; sSwallow = 0;
    assert(CtrBottom_FilterKeys(A_BUTTON) == A_BUTTON && scriptLocked);
    assert(CtrBottom_OpenWardrobe() && scriptLocked);
    assert(CtrBottom_FilterKeys(A_BUTTON) == 0);
    WardrobeClose();
    assert(scriptLocked && sFocus == FOCUS_NONE && !sInside);
    assert(CtrBottom_FilterKeys(B_BUTTON) == 0);
    sSwallow = 0; /* normal ProcessKeys release gate on the next released frame */
    assert(CtrBottom_FilterKeys(A_BUTTON) == A_BUTTON);
    /* Catalogue racks open their own style without requesting an equip. */
    status = CTR_COSMETICS_READY; equipped = display = 1;
    int priorRequests = requests;
    for (unsigned rack = 0; rack < CTR_COSMETICS_COUNT; ++rack) {
        assert(CtrBottom_OpenWardrobeStyle(rack));
        assert(sWardrobeChoice == rack && display == rack && equipped == 1);
        assert(requests == priorRequests);
        assert(!CtrBottom_OpenWardrobeStyle((rack + 1) % CTR_COSMETICS_COUNT));
        assert(sWardrobeChoice == rack && display == rack);
        WardrobeClose();
        assert(display == equipped && !sWardrobeOpen && requests == priorRequests);
    }
    assert(!CtrBottom_OpenWardrobeStyle(CTR_COSMETICS_COUNT));
    assert(!CtrBottom_OpenWardrobeStyle(256));
    assert(!CtrBottom_OpenWardrobeStyle(65535));
    assert(!sWardrobeOpen && display == equipped);
    artOK = 0; assert(!CtrBottom_OpenWardrobeStyle(2)); artOK = 1;
    assert(display == equipped && requests == priorRequests);
    assert(CtrBottom_OpenWardrobe()); /* attendant still defaults to confirmed */
    assert(sWardrobeChoice == equipped && display == equipped);
    WardrobeClose();
    assert(sForceRedraw && sounds > 0);
    puts("PASS: Mart modal input, real ownership gates, ack-only equip and prior-view restoration");
}
'''
with tempfile.TemporaryDirectory(prefix='cosmetics-ui-test-') as temporary:
    path = Path(temporary)
    (path / 'fixture.c').write_text(fixture)
    subprocess.run(['cc', '-std=c99', '-Wall', '-Wextra', '-Werror', '-I' + str(port / 'include'),
                    str(path / 'fixture.c'), '-o', str(path / 'fixture')], check=True)
    subprocess.run([str(path / 'fixture')], check=True)
