"""Test real box-search matching against boxed Pokémon without changing them."""
import re
import subprocess
import tempfile
from pathlib import Path

from voxel_runtime_test import ROOT, function


def main():
    impl = (ROOT / 'src/3ds_bottom_box_search.inc').read_text()
    names = set(re.findall(r'\bCHAR_[A-Za-z_0-9]+', impl))
    fixed = {'CHAR_SPACE': 0, 'CHAR_A': 0xbb, 'CHAR_Z': 0xd4,
             'CHAR_a': 0xd5, 'CHAR_z': 0xee, 'CHAR_0': 0xa1, 'CHAR_9': 0xaa}
    for name in sorted(names - fixed.keys()):
        fixed[name] = len(fixed) - 6
    definitions = '\n'.join(f'#define {name} {value}' for name, value in fixed.items())
    source = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
typedef uint8_t u8; typedef uint16_t u16; typedef bool bool8;
#define TRUE true
#define FALSE false
#define EOS 255
#define POKEMON_NAME_LENGTH 10
#define TOTAL_BOXES_COUNT 14
#define IN_BOX_COUNT 30
#define NUMBER_OF_MON_TYPES 4
#define NUM_SPECIES 4
#define SPECIES_NONE 0
#define ITEM_NONE 0
#define ITEMS_COUNT 10
#define BOX_SEARCH_PER_PAGE 5
#define SE_SELECT 1
enum { MON_DATA_SANITY_HAS_SPECIES, MON_DATA_SANITY_IS_EGG,
       MON_DATA_SANITY_IS_BAD_EGG, MON_DATA_SPECIES, MON_DATA_HELD_ITEM };
typedef struct { u8 nick[11], species, egg, bad, item; } Mon;
static Mon boxes[TOTAL_BOXES_COUNT][IN_BOX_COUNT];
static u8 gSpeciesNames[NUM_SPECIES][11], gTypeNames[NUMBER_OF_MON_TYPES][11], items[ITEMS_COUNT][11];
static struct { u8 types[2]; } gSpeciesInfo[NUM_SPECIES];
static u16 sBoxSearchMatches[TOTAL_BOXES_COUNT * IN_BOX_COUNT], sBoxSearchCount;
static u8 sBoxSearchPage;
static bool8 sBoxSearchResults, sForceRedraw;
static char sBoxSearchQuery[21];
static void PlaySE(int s) { assert(s == SE_SELECT); }
static int GetBoxMonDataAt(u8 box,u8 slot,int field) {
    Mon *m=&boxes[box][slot];
    switch(field) {
        case MON_DATA_SANITY_HAS_SPECIES: return m->species != 0;
        case MON_DATA_SANITY_IS_EGG: return m->egg;
        case MON_DATA_SANITY_IS_BAD_EGG: return m->bad;
        case MON_DATA_SPECIES: return m->species;
        case MON_DATA_HELD_ITEM: return m->item;
    }
    assert(0); return 0;
}
static void GetBoxMonNickAt(u8 box,u8 slot,u8 *out) { memcpy(out,boxes[box][slot].nick,11); }
static const u8 *GetItemName(u16 item) { return items[item]; }
'''
    source += definitions + '\n'
    for signature in ('static char BoxSearchCharacter(', 'static bool8 BoxSearchContains(',
                      'static bool8 BoxSearchMonMatches(', 'static void BoxSearchRun('):
        source += function(impl, signature)
    source += r'''
static void encode(u8 *out,const char *in) {
    for (;*in;in++,out++) {
        if (*in>='A'&&*in<='Z') *out=CHAR_A+*in-'A';
        else if (*in>='a'&&*in<='z') *out=CHAR_a+*in-'a';
        else if (*in>='0'&&*in<='9') *out=CHAR_0+*in-'0';
        else if (*in==' ') *out=CHAR_SPACE;
        else assert(0);
    }
    *out=EOS;
}
int main(void) {
    encode(gSpeciesNames[1],"TREECKO"); encode(gSpeciesNames[2],"MUDKIP");
    encode(gTypeNames[1],"GRASS"); encode(gTypeNames[2],"WATER");
    encode(items[1],"SILK SCARF"); encode(items[2],"ORAN BERRY");
    gSpeciesInfo[1].types[0]=gSpeciesInfo[1].types[1]=1;
    gSpeciesInfo[2].types[0]=gSpeciesInfo[2].types[1]=2;
    Mon *a=&boxes[0][0], *b=&boxes[1][29], *egg=&boxes[2][0];
    a->species=1; a->item=1; encode(a->nick,"BuDdy");
    b->species=1; b->item=2; encode(b->nick,"LEAF");
    egg->species=2; egg->egg=1; egg->item=1; encode(egg->nick,"EGG");
    assert(BoxSearchMonMatches(0,0,"BUD"));
    assert(BoxSearchMonMatches(0,0,"TREE"));
    assert(BoxSearchMonMatches(0,0,"GRASS"));
    assert(BoxSearchMonMatches(0,0,"SILK"));
    assert(BoxSearchMonMatches(1,29,"ORAN"));
    assert(!BoxSearchMonMatches(0,1,"GRASS"));
    assert(BoxSearchMonMatches(2,0,"EGG"));
    assert(!BoxSearchMonMatches(2,0,"MUDKIP"));
    assert(!BoxSearchMonMatches(2,0,"WATER"));
    assert(!BoxSearchMonMatches(2,0,"SILK"));
    u8 accent[] = { CHAR_E_ACUTE, CHAR_A, EOS };
    assert(BoxSearchContains(accent,"EA"));
    assert(!BoxSearchContains(accent,"EB"));
    assert(!BoxSearchContains(accent,""));
    Mon before[14][30]; memcpy(before,boxes,sizeof(boxes));
    strcpy(sBoxSearchQuery,"GRASS"); BoxSearchRun();
    assert(sBoxSearchCount==2 && sBoxSearchMatches[0]==0 && sBoxSearchMatches[1]==59);
    assert(sBoxSearchResults && sBoxSearchPage==0 && sForceRedraw);
    assert(!memcmp(before,boxes,sizeof(boxes)));
}
'''
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        (path / 'test.c').write_text(source)
        subprocess.run(['gcc', '-std=c11', '-Wall', '-Werror', str(path / 'test.c'), '-o', str(path / 'test')], check=True)
        subprocess.run([str(path / 'test')], check=True)
    print('PASS box search: names, types, held items, Eggs, no duplicates and read-only storage')


if __name__ == '__main__':
    main()
