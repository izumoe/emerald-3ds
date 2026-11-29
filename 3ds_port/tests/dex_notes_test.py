"""Test the actual Pokédex notes paging and evolution wording on the host."""
import argparse
import subprocess
import tempfile
from pathlib import Path

from voxel_runtime_test import ROOT, function


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--cc', default='gcc')
    args = parser.parse_args()
    game = (ROOT / 'src/3ds_bottom_game.inc').read_text()
    source = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef uint8_t u8; typedef uint16_t u16;
#define NUM_SPECIES 4
#define LEVEL_UP_END 0xffff
#define ITEM_NAME_LENGTH 20
#define ITEM_NONE 0
#define ITEMS_COUNT 100
enum { EVO_FRIENDSHIP=1,EVO_FRIENDSHIP_DAY,EVO_FRIENDSHIP_NIGHT,EVO_LEVEL,EVO_TRADE,EVO_TRADE_ITEM,EVO_ITEM,
       EVO_LEVEL_ATK_GT_DEF,EVO_LEVEL_ATK_EQ_DEF,EVO_LEVEL_ATK_LT_DEF,EVO_LEVEL_SILCOON,EVO_LEVEL_CASCOON,
       EVO_LEVEL_NINJASK,EVO_LEVEL_SHEDINJA,EVO_BEAUTY };
struct Evolution { u16 method,param,targetSpecies; };
static const u16 empty[]={LEVEL_UP_END};
static const u16 learned[]={513,1025,1537,2049,2561,3073,3585,4097,4609,5121,5633,6145,6657,LEVEL_UP_END};
static const u16 *const gLevelUpLearnsets[NUM_SPECIES]={NULL,empty,learned,NULL};
static int tradeOn;
static int CtrExtras_Get(const char *key) { assert(!strcmp(key,"trade_evo")); return tradeOn; }
static const u8 *Ascii(const char *s) { return (const u8 *)s; }
static void StringCopy(u8 *d,const u8 *s) { strcpy((char *)d,(const char *)s); }
static void StringAppend(u8 *d,const u8 *s) { strcat((char *)d,(const char *)s); }
static void CopyItemName(u16 id,u8 *out) { assert(id==10); strcpy((char *)out,"METAL COAT"); }
'''
    source += function(game, 'static u8 DexNotesPages(')
    source += function(game, 'static void DexEvolutionMethod(')
    source += r'''
int main(void) {
    u8 text[96]; struct Evolution e={0};
    assert(DexNotesPages(0)==1 && DexNotesPages(4)==1 && DexNotesPages(1)==1 && DexNotesPages(2)==4);
    e.method=EVO_LEVEL; e.param=16; DexEvolutionMethod(&e,text); assert(!strcmp((char *)text,"LEVEL 16"));
    e.method=EVO_FRIENDSHIP_DAY; DexEvolutionMethod(&e,text); assert(strstr((char *)text,"DAY"));
    e.method=EVO_TRADE_ITEM; e.param=10; DexEvolutionMethod(&e,text);
    assert(!strcmp((char *)text,"TRADE, HOLD METAL COAT"));
    tradeOn=1; DexEvolutionMethod(&e,text); assert(!strcmp((char *)text,"TRADE OR LEVEL 40, HOLD METAL COAT"));
    e.method=EVO_LEVEL_SHEDINJA;e.param=20;DexEvolutionMethod(&e,text);assert(strstr((char *)text,"EMPTY SLOT"));
    return 0;
}
'''
    with tempfile.TemporaryDirectory(prefix='dex-notes-', dir=ROOT / 'build') as temp:
        cfile = Path(temp) / 'test.c'
        exe = Path(temp) / 'test'
        cfile.write_text(source)
        subprocess.run([args.cc, '-std=c99', '-Wall', '-Wextra', '-Werror', str(cfile), '-o', str(exe)], check=True)
        subprocess.run([str(exe)], check=True)
    print('PASS Pokédex notes paging and evolution methods, including optional trade evolution')


if __name__ == '__main__':
    main()
