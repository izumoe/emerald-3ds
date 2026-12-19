"""Exercise the production Fly, berry and type-hint logic with game-state mocks."""
import argparse
import subprocess
import tempfile
from pathlib import Path

from voxel_runtime_test import ROOT, function


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--cc', default='gcc')
    args = parser.parse_args()
    from bottom_text import read_bottom
    bottom = read_bottom()
    source = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
typedef uint8_t u8; typedef uint16_t u16; typedef bool bool8;
#define TRUE true
#define FALSE false
#define PARTY_SIZE 6
#define FLAG_SYS_POKENAV_GET 7
#define MON_DATA_SPECIES 1
#define MON_DATA_IS_EGG 2
#define MON_DATA_FRIENDSHIP 3
#define SPECIES_NONE 0
#define MOVE_NONE 0
#define MOVE_STRUGGLE 2
#define MOVE_HIDDEN_POWER 3
#define MOVE_WEATHER_BALL 4
#define MOVE_FUTURE_SIGHT 5
#define MOVE_DOOM_DESIRE 6
#define MOVES_COUNT 16
#define BERRY_TREES_COUNT 128
#define BERRY_NOTES_SHOWN 5
#define LAST_BERRY_INDEX 40
#define ITEM_TO_BERRY(item) (item)
#define BERRY_STAGE_BERRIES 5
#define MAPSEC_NONE 213
#define TYPE_ENDTABLE 255
#define TYPE_FORESIGHT 254
#define TYPE_MUL_NORMAL 10
#define STATUS2_FORESIGHT 1
#define TYPE_EFFECT_ATK_TYPE(i) (chart[(i)])
#define TYPE_EFFECT_DEF_TYPE(i) (chart[(i)+1])
#define TYPE_EFFECT_MULTIPLIER(i) (chart[(i)+2])
enum { TYPE_HINT_NONE, TYPE_HINT_EVEN, TYPE_HINT_STRONG, TYPE_HINT_WEAK, TYPE_HINT_IMMUNE };
typedef struct { u8 mapsec, berry, ready, count; } BerryNote;
typedef struct {
    u8 berryAvailable, berryView, berryPage, berryPages, berryCount, daycare, eggStage, mapTools;
    BerryNote berries[BERRY_NOTES_SHOWN];
} ViewState;
struct BerryTree { u8 berry, stage, stopGrowth; };
struct Pokemon { u8 species, egg, friendship; u16 moves[4]; } gPlayerParty[PARTY_SIZE];
static u8 gPlayerPartyCount=1;
static struct { struct BerryTree berryTrees[BERRY_TREES_COUNT]; } save, *gSaveBlock1Ptr = &save;
static u8 sBerryLocation[BERRY_TREES_COUNT] = {[1]=11,[2]=11,[3]=11,[4]=12,[5]=13,[6]=14,[7]=15,[8]=16,[9]=17};
static u8 flags[8], daycare, sBerryPage;
static bool8 sBerryView, sMapTools;
static bool8 FlagGet(int flag) { return flags[flag]; }
static int GetMonData(struct Pokemon *m, int field) {
    return field==MON_DATA_SPECIES ? m->species : field==MON_DATA_FRIENDSHIP ? m->friendship : m->egg;
}
static u8 GetDaycareState(void) { return daycare; }
static const u8 chart[] = {1,1,20, 1,2,20, 1,3,5, 1,4,0, TYPE_FORESIGHT,TYPE_FORESIGHT,0, 1,5,0, TYPE_ENDTABLE};
static struct { u8 type,power; } gBattleMoves[MOVES_COUNT];
static struct { u8 types[2]; unsigned status2; } gBattleMons[4];
'''
    for signature in ('static u8 BattleTypeHint(', 'static void SnapshotBerryNotes('):
        source += function(bottom, signature)
    source += r'''
int main(void) {
    /* A type hint is chart-only, including dual types and Foresight; moves
       with variable or nonstandard damage receive no prediction. */
    gBattleMoves[7].type=1; gBattleMoves[7].power=60;
    gBattleMons[0].types[0]=1; gBattleMons[0].types[1]=2;
    assert(BattleTypeHint(7,0)==TYPE_HINT_STRONG);
    gBattleMons[0].types[1]=3; assert(BattleTypeHint(7,0)==TYPE_HINT_EVEN);
    gBattleMons[0].types[0]=3; assert(BattleTypeHint(7,0)==TYPE_HINT_WEAK);
    gBattleMons[0].types[1]=4; assert(BattleTypeHint(7,0)==TYPE_HINT_IMMUNE);
    gBattleMons[0].types[0]=5; gBattleMons[0].types[1]=5;
    assert(BattleTypeHint(7,0)==TYPE_HINT_IMMUNE);
    gBattleMons[0].status2=STATUS2_FORESIGHT; assert(BattleTypeHint(7,0)==TYPE_HINT_EVEN);
    gBattleMoves[MOVE_WEATHER_BALL].power=50; assert(BattleTypeHint(MOVE_WEATHER_BALL,0)==TYPE_HINT_NONE);
    gBattleMoves[8].power=1; assert(BattleTypeHint(8,0)==TYPE_HINT_NONE);

    /* An untouched wild tree remains hidden; seeing or planting it makes it
       visible, and equal route/species/stage rows group without changing save. */
    gPlayerParty[0].species=1;
    ViewState v={0}; flags[FLAG_SYS_POKENAV_GET]=1; sBerryView=true; daycare=1;
    save.berryTrees[1]=(struct BerryTree){1,5,1};
    save.berryTrees[2]=(struct BerryTree){1,5,0};
    save.berryTrees[3]=(struct BerryTree){1,5,0};
    save.berryTrees[4]=(struct BerryTree){2,1,0};
    SnapshotBerryNotes(&v);
    assert(v.berryCount==2 && v.berries[0].count==2 && v.berries[0].ready && !v.berries[1].ready && v.daycare==1);
    assert(save.berryTrees[1].stopGrowth);
    save.berryTrees[1].stopGrowth=0; memset(&v,0,sizeof(v)); SnapshotBerryNotes(&v);
    assert(v.berries[0].count==3);
    for(int i=5;i<=9;i++) save.berryTrees[i]=(struct BerryTree){(u8)i,1,0};
    sBerryPage=1; memset(&v,0,sizeof(v)); SnapshotBerryNotes(&v);
    assert(v.berryPages==2 && v.berryPage==1 && v.berryCount==2);
    gPlayerParty[0].egg=1; gPlayerParty[0].friendship=5;
    memset(&v,0,sizeof(v)); SnapshotBerryNotes(&v); assert(v.eggStage==1);
    gPlayerParty[0].friendship=10; memset(&v,0,sizeof(v)); SnapshotBerryNotes(&v); assert(v.eggStage==2);
    gPlayerParty[0].friendship=40; memset(&v,0,sizeof(v)); SnapshotBerryNotes(&v); assert(v.eggStage==3);
    flags[FLAG_SYS_POKENAV_GET]=0; memset(&v,0,sizeof(v)); SnapshotBerryNotes(&v);
    assert(!v.berryView && !v.berryCount);
    return 0;
}
'''
    with tempfile.TemporaryDirectory(prefix='field-qol-', dir=ROOT / 'build') as temp:
        cfile = Path(temp) / 'test.c'
        exe = Path(temp) / 'test'
        cfile.write_text(source)
        subprocess.run([args.cc, '-std=c99', '-Wall', '-Wextra', '-Werror', str(cfile), '-o', str(exe)], check=True)
        subprocess.run([str(exe)], check=True)
    print('PASS berry privacy, grouping and pagination; type chart hints')


if __name__ == '__main__':
    main()
