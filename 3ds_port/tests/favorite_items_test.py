"""Test that registered key-item shortcuts stay save-local and safe."""
import subprocess
import tempfile
from pathlib import Path

from voxel_runtime_test import ROOT, function


def main():
    impl = (ROOT / 'src/3ds_bottom_favorites.inc').read_text()
    source = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
typedef uint8_t u8; typedef uint16_t u16; typedef bool bool8;
#define TRUE true
#define FALSE false
#define ITEM_NONE 0
#define ITEMS_COUNT 20
#define FAVORITE_COUNT 4
static struct { u8 unused_3D5A[10]; u16 registeredItem; } save, *gSaveBlock1Ptr=&save;
static bool bag[ITEMS_COUNT];
static bool8 CheckBagHasItem(u16 item, int n) { assert(n==1); return bag[item]; }
'''
    for signature in ('static u16 FavoriteStored(', 'static bool8 FavoriteUsable(',
                      'static void FavoriteStore(', 'u16 CtrFavorites_Register(',
                      'static u8 FavoriteItems(', 'static bool8 FavoriteSelect('):
        source += function(impl, signature)
    source += r'''
static void reg(u16 item) { save.registeredItem=CtrFavorites_Register(save.registeredItem,item); }
static void list(u8 n,u16 a,u16 b,u16 c,u16 d) {
    u16 out[4]={0}; assert(FavoriteItems(out)==n);
    u16 expected[4]={a,b,c,d};
    for(int i=0;i<n;i++) assert(out[i]==expected[i]);
}
int main(void) {
    memset(save.unused_3D5A,0x7c,sizeof(save.unused_3D5A));
    memset(bag,1,sizeof(bag)); bag[0]=0;
    assert(FavoriteStored(0)==0);
    reg(1); list(1,1,0,0,0); assert(save.unused_3D5A[0]==0x7c);
    reg(2); list(2,2,1,0,0);
    reg(3); list(3,3,2,1,0);
    reg(4); list(4,4,3,2,1);
    reg(5); list(4,5,4,3,2);
    assert(FavoriteSelect(2)); list(4,3,5,4,2);
    assert(!FavoriteSelect(4)); list(4,3,5,4,2);
    reg(0); list(3,5,4,2,0);
    bag[4]=0; list(2,5,2,0,0);
    assert(FavoriteSelect(1)); list(2,2,5,0,0);
    reg(0); list(1,5,0,0,0);
    reg(0); list(0,0,0,0,0);
    assert(!FavoriteSelect(0));
}
'''
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        (path / 'test.c').write_text(source)
        subprocess.run(['gcc', '-std=c11', '-Wall', '-Werror', str(path / 'test.c'), '-o', str(path / 'test')], check=True)
        subprocess.run([str(path / 'test')], check=True)
    print('PASS item shortcuts: registration, ordering, deselection, missing items and old saves')


if __name__ == '__main__':
    main()
