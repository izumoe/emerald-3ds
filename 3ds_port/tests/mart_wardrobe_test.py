"""Run the real Mart entry and modal task lifecycle with host window/task mocks.

--tree exercises full applied shop.c, including original Buy/Sell/Quit paths.
A source-only checkout still runs the new gate, actions, open/poll/failure flow.
"""
import argparse
from pathlib import Path
import subprocess
import tempfile

from voxel_runtime_test import ROOT, function


def block(source, name):
    start = source.index(name)
    return source[start:source.index('\n};', start) + 3] + '\n'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--cc', default='gcc')
    parser.add_argument('--tree', type=Path)
    parser.add_argument('--patch-only', action='store_true')
    args = parser.parse_args()
    patch = (ROOT.parent / 'patches/pokeemerald/0162-mart-wardrobe.patch').read_text()
    added = '\n'.join(line[1:] for line in patch.splitlines()
                      if line.startswith('+') and not line.startswith('+++'))
    tree = args.tree
    if not args.patch_only and tree is None and (ROOT.parent / 'build/production/src/shop.c').is_file():
        tree = ROOT.parent / 'build/production'
    full = tree is not None
    shop = (tree / 'src/shop.c').read_text() if full else added
    source = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
typedef uint8_t u8; typedef uint16_t u16; typedef int8_t s8; typedef bool bool8;
#define TRUE true
#define FALSE false
#define _(text) text
#define ARRAY_COUNT(array) (sizeof(array)/sizeof((array)[0]))
#define LAYOUT_MART 63
#define WINDOW_NONE 255
#define COPYWIN_MAP 2
#define SE_SELECT 1
#define MENU_NOTHING_CHOSEN -2
#define MENU_B_PRESSED -1
enum { MART_TYPE_NORMAL, MART_TYPE_DECOR, MART_TYPE_DECOR2 };
enum { WIN_BUY_SELL_QUIT, WIN_BUY_QUIT, WIN_BUY_SELL_WARDROBE_QUIT };
struct WindowTemplate { unsigned bg,tilemapLeft,tilemapTop,width,height,paletteNum,baseBlock; };
struct MenuAction { const u8 *text; union { void (*void_u8)(u8); } func; };
static struct { void (*func)(u8); bool active; } gTasks[16];
static struct { void (*callback)(void); const struct MenuAction *menuActions;
    const u16 *itemList; u16 itemCount; u8 windowId,martType; } sMartInfo;
static struct { u16 mapLayoutId; } gMapHeader;
static bool fieldLocked,scriptLocked=true,wardrobe,openSucceeds=true;
static unsigned windows,clearMenus,clearDialogs,restores,callbacks,buyCalls,sellCalls,lastRows,lastHeight;
static int input=MENU_NOTHING_CHOSEN;
static const u8 gText_ShopBuy[]="BUY",gText_ShopSell[]="SELL",gText_ShopQuit[]="QUIT";
static void Task_ShopMenu(u8);
static void Task_HandleShopMenuWardrobe(u8);
static void Task_CtrWaitWardrobe(u8);
static void Task_HandleShopMenuQuit(u8);
static void ShowShopMenuAfterExitingBuyOrSellMenu(u8);
static void Task_HandleShopMenuBuy(u8 id) { (void)id; ++buyCalls; }
static void Task_HandleShopMenuSell(u8 id) { (void)id; ++sellCalls; }
static void LockPlayerFieldControls(void) { fieldLocked=true; }
static void UnlockPlayerFieldControls(void) { fieldLocked=false; }
static void DestroyTask(u8 id) { assert(gTasks[id].active); gTasks[id].active=false; }
static void PlaySE(int sound) { assert(sound==SE_SELECT); }
static void ClearStdWindowAndFrame(u8 id,bool copy) { assert(id!=WINDOW_NONE&&copy&&windows==1);++clearMenus; }
static void ClearDialogWindowAndFrame(u8 id,bool copy) { assert(id==0&&copy);++clearDialogs; }
static void ClearStdWindowAndFrameToTransparent(u8 id,int copy) { assert(id!=WINDOW_NONE&&copy==2); }
static void RemoveWindow(u8 id) { assert(id!=WINDOW_NONE&&windows==1);--windows; }
static void TryPutSmartShopperOnAir(void) {}
static int CtrBottom_OpenWardrobe(void) {
    assert(fieldLocked&&scriptLocked&&windows==0&&clearMenus&&clearDialogs);
    wardrobe=openSucceeds; return wardrobe;
}
static int CtrBottom_WardrobeIsOpen(void) { return wardrobe; }
static void finishScript(void) { assert(!fieldLocked);scriptLocked=false;++callbacks; }
static unsigned taskCount(void) { unsigned n=0;for(unsigned i=0;i<16;i++)n+=gTasks[i].active;return n; }
static u8 firstTask(void) { for(u8 i=0;i<16;i++)if(gTasks[i].active)return i;assert(0);return 0; }
static int Menu_ProcessInputNoWrap(void) { int result=input;input=MENU_NOTHING_CHOSEN;return result; }
'''
    source += function(shop, 'static bool8 CtrShop_HasWardrobe(')
    source += 'static const u8 sText_ShopWardrobe[] = _("WARDROBE");\n'
    source += block(shop, 'static const struct MenuAction sShopMenuActions_BuySellWardrobeQuit[]')
    if full:
        source += block(shop, 'static const struct MenuAction sShopMenuActions_BuySellQuit[]')
        source += block(shop, 'static const struct MenuAction sShopMenuActions_BuyQuit[]')
        source += block(shop, 'static const struct WindowTemplate sShopMenuWindowTemplates[]')
        source += r'''
static unsigned GetMaxWidthInMenuTable(const struct MenuAction *actions,unsigned count) { assert(actions&&count);return 11; }
static u8 AddWindow(const struct WindowTemplate *w) { assert(!windows);++windows;lastHeight=w->height;return 7; }
static void SetStandardWindowBorderStyle(u8 id,bool copy) { assert(id==7&&!copy); }
static void PrintMenuTable(u8 id,unsigned rows,const struct MenuAction *actions) { assert(id==7&&actions);lastRows=rows; }
static void InitMenuInUpperLeftCornerNormal(u8 id,unsigned rows,unsigned cursor) { assert(id==7&&rows==lastRows&&!cursor); }
static void PutWindowTilemap(u8 id) { assert(id==7); }
static void CopyWindowToVram(u8 id,int mode) { assert(id==7&&mode==COPYWIN_MAP); }
static u8 CreateTask(void (*func)(u8),unsigned priority) {
    assert(priority==8);for(u8 i=0;i<16;i++)if(!gTasks[i].active){gTasks[i].active=true;gTasks[i].func=func;return i;}assert(0);return 0;
}
'''
        for signature in ('static u8 CreateShopMenu(u8 martType)\n{',
                          'static void SetShopMenuCallback(void (*callback)(void))\n{',
                          'static void Task_ShopMenu(u8 taskId)\n{',
                          'static void Task_HandleShopMenuQuit(u8 taskId)\n{',
                          'static void ShowShopMenuAfterExitingBuyOrSellMenu(u8 taskId)\n{'):
            source += function(shop, signature)
    else:
        # The existing shop API is external to this source-only patch. Observe
        # the new task handing control back to it without emulating its internals.
        source += r'''
static void Task_ShopMenu(u8 id) { (void)id; }
static void Task_HandleShopMenuQuit(u8 id) { (void)id; }
static void ShowShopMenuAfterExitingBuyOrSellMenu(u8 id) {
    assert(fieldLocked&&scriptLocked&&!windows);++restores;windows=1;
    sMartInfo.windowId=7;gTasks[id].func=Task_ShopMenu;
}
'''
    for signature in ('static void Task_HandleShopMenuWardrobe(u8 taskId)\n{',
                      'static void Task_CtrWaitWardrobe(u8 taskId)\n{'):
        source += function(shop, signature)
    source += r'''
int main(void) {
    for(unsigned type=0;type<3;type++)for(unsigned layout=0;layout<512;layout++)
        assert(CtrShop_HasWardrobe(type,layout)==(type==MART_TYPE_NORMAL&&layout==LAYOUT_MART));
    assert(ARRAY_COUNT(sShopMenuActions_BuySellWardrobeQuit)==4);
    assert(sShopMenuActions_BuySellWardrobeQuit[0].func.void_u8==Task_HandleShopMenuBuy);
    assert(sShopMenuActions_BuySellWardrobeQuit[1].func.void_u8==Task_HandleShopMenuSell);
    assert(sShopMenuActions_BuySellWardrobeQuit[2].func.void_u8==Task_HandleShopMenuWardrobe);
    assert(sShopMenuActions_BuySellWardrobeQuit[3].func.void_u8==Task_HandleShopMenuQuit);
'''
    if full:
        source += r'''
    assert(ARRAY_COUNT(sShopMenuActions_BuySellQuit)==3&&ARRAY_COUNT(sShopMenuActions_BuyQuit)==2);
    for(unsigned type=0;type<3;type++)for(unsigned mart=0;mart<2;mart++) {
        scriptLocked=true;gMapHeader.mapLayoutId=mart?LAYOUT_MART:500;
        u8 id=CreateShopMenu(type);SetShopMenuCallback(finishScript);
#ifdef PLATFORM_3DS
        unsigned rows=type==MART_TYPE_NORMAL?(mart?4:3):2;
#else
        unsigned rows=type==MART_TYPE_NORMAL?3:2;
#endif
        assert(lastRows==rows&&lastHeight==rows*2&&taskCount()==1&&windows==1);
        input=MENU_B_PRESSED;Task_ShopMenu(id);
        assert(!fieldLocked&&!scriptLocked&&!taskCount()&&!windows);
    }
#ifdef PLATFORM_3DS
    unsigned callbacksBefore=callbacks;
    const u16 stock[]={1,4,0};sMartInfo.itemList=stock;sMartInfo.itemCount=2;
    gMapHeader.mapLayoutId=LAYOUT_MART;scriptLocked=true;
    CreateShopMenu(MART_TYPE_NORMAL);SetShopMenuCallback(finishScript);
    for(unsigned repeat=0;repeat<10;repeat++) {
        u8 id=firstTask();openSucceeds=repeat%2==0;
        sMartInfo.menuActions[2].func.void_u8(id);
        if(openSucceeds) {
            assert(wardrobe&&!windows&&taskCount()==1&&gTasks[id].func==Task_CtrWaitWardrobe);
            for(unsigned frame=0;frame<30;frame++)gTasks[id].func(id);
            assert(!windows&&fieldLocked&&scriptLocked&&taskCount()==1);
            wardrobe=false;gTasks[id].func(id);
        }
        assert(windows==1&&taskCount()==1&&lastRows==4&&lastHeight==8);
        assert(fieldLocked&&scriptLocked&&callbacks==callbacksBefore);
        assert(sMartInfo.callback==finishScript&&sMartInfo.itemList==stock&&sMartInfo.itemCount==2);
        assert(gTasks[firstTask()].func==Task_ShopMenu);
    }
    sMartInfo.menuActions[0].func.void_u8(firstTask());sMartInfo.menuActions[1].func.void_u8(firstTask());
    assert(buyCalls==1&&sellCalls==1);
    input=3;Task_ShopMenu(firstTask());
    assert(callbacks==callbacksBefore+1&&!fieldLocked&&!scriptLocked&&!windows&&!taskCount());
#endif
'''
    else:
        source += r'''
    fieldLocked=true;scriptLocked=true;windows=1;sMartInfo.windowId=7;
    gTasks[0].active=true;gTasks[0].func=Task_ShopMenu;
    for(unsigned repeat=0;repeat<10;repeat++) {
        openSucceeds=repeat%2==0;Task_HandleShopMenuWardrobe(0);
        if(openSucceeds){assert(gTasks[0].func==Task_CtrWaitWardrobe);Task_CtrWaitWardrobe(0);assert(!windows);wardrobe=false;Task_CtrWaitWardrobe(0);}
        assert(restores==repeat+1&&windows==1&&taskCount()==1&&fieldLocked&&scriptLocked);
    }
'''
    source += '\n}\n'
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        (path / 'test.c').write_text(source)
        for platform in (True, False) if full else (True,):
            flags = ['-DPLATFORM_3DS'] if platform else []
            subprocess.run([args.cc, '-std=c11', '-Wall', '-Werror', '-Wno-unused-function',
                            '-Wno-unused-variable', '-Wno-unused-const-variable', *flags,
                            str(path / 'test.c'), '-o', str(path / 'test')], check=True)
            subprocess.run([str(path / 'test')], check=True)
    print('PASS Mart wardrobe: entry gate, 4/3/2 choices, cancel/re-entry, failed open, task/window/control restoration'
          if full else 'PASS Mart wardrobe patch: entry gate, actions, modal wait, cancel/re-entry and failed open')


if __name__ == '__main__':
    main()
