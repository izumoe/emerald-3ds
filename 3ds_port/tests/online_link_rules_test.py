"""Run the real link-battle enhancement and presentation guards on the host.

Use --tree to test an applied game tree. A source-only checkout takes the
functions from their port patches, as the existing host tests do. Networking
is mocked here: the test checks that an active link retains the original
battle rules and normal presentation speed, whichever transport carries it.
"""
import argparse
from pathlib import Path
import subprocess
import tempfile

from voxel_runtime_test import ROOT, function


def added(patch):
    return '\n'.join(line[1:] for line in patch.read_text().splitlines()
                     if line.startswith('+') and not line.startswith('+++'))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--cc', default='gcc')
    parser.add_argument('--tree', type=Path)
    args = parser.parse_args()
    tree = args.tree
    if tree is None and (ROOT.parent / 'src/pokemon.c').is_file():
        tree = ROOT.parent
    if tree:
        pokemon = (tree / 'src/pokemon.c').read_text()
        battle = (tree / 'src/battle_main.c').read_text()
    else:
        patches = ROOT.parent / 'patches/pokeemerald'
        pokemon = added(patches / '0046-physical-special-split.patch')
        battle = added(patches / '0024-instant-victory.patch')
    platform = (ROOT / 'src/3ds_platform.c').read_text()
    source = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
typedef uint8_t u8;
typedef bool bool8;
#define TRUE true
#define FALSE false
#define BATTLE_TYPE_LINK 1u
#define BATTLE_TYPE_RECORDED_LINK 2u
#define BATTLE_TYPE_RECORDED 4u
#define BATTLE_TYPE_SAFARI 8u
#define BATTLE_TYPE_WALLY_TUTORIAL 16u
#define STATE_TURN_START_RECORD 3
#define B_SIDE_OPPONENT 1
#define B_POSITION_PLAYER_LEFT 0
static struct { bool inBattle; } gMain;
static unsigned gBattleTypeFlags, gBattleControllerExecFlags;
static int splitOn, victoryOn;
static int CtrExtras_Get(const char *key) {
    if (!strcmp(key, "move_split")) return splitOn;
    assert(!strcmp(key, "instant_victory"));
    return victoryOn;
}
static u8 gBattlersCount = 2, gAbsentBattlerFlags;
static u8 gBattleCommunication[4];
static const u8 gBitTable[4] = {1, 2, 4, 8};
static struct { int hp; } gBattleMons[4];
static u8 gBattlerAttacker, gBattlerTarget;
static int gBattleMoveDamage, scriptsRun;
static void (*gBattleMainFunc)(void);
static const u8 BattleScript_CheatFaintTarget[] = {0};
static void CheatAfterFaint(void) {}
static int GetBattlerSide(int battler) { return battler & 1; }
static int GetBattlerAtPosition(int pos) { return pos; }
static void BattleScriptExecute(const u8 *script) {
    assert(script == BattleScript_CheatFaintTarget);
    ++scriptsRun;
}
static bool sBattleScene, linkActive, scenarioActive;
static bool sPace, sPaceMenus, sPacedFrame;
static unsigned sEarned, sHidden;
static uint64_t sShownTick = 1000;
static float sPresentMs;
static struct { float gameMs; } sTiming;
#define FRAME_MS (1000.0f/60.0f)
#define SYSCLOCK_ARM11 268123480.0
static bool LocalLink_InSession(void) { return linkActive; }
static bool CtrScenario_Active(void) { return scenarioActive; }
static int CtrSettings_BattleSpeedHalves(void) { return 8; }
static int CtrSettings_SpeedHalves(void) { return 8; }
static bool PaceBehind(uint64_t now) { (void)now; return false; }
'''
    source += function(pokemon, 'bool8 MoveSplitEnabled(void)\n{')
    source += function(battle, 'static bool8 TryCheatFaintOpponent(void)')
    source += function(platform, 'bool CtrPlatform_BattleSpeedKeys(void)')
    source += function(platform, 'static bool FrameShown(uint64_t now)')
    source += r'''
int main(void) {
    /* The enhancement still works off-link, so a permanently disabled mock
       cannot make this test pass. Link and recorded-link use Gen III rules. */
    gMain.inBattle = true;
    splitOn = 1;
    gBattleTypeFlags = 0;
    assert(MoveSplitEnabled());
    gBattleTypeFlags = BATTLE_TYPE_LINK;
    assert(!MoveSplitEnabled());
    gBattleTypeFlags = BATTLE_TYPE_RECORDED_LINK;
    assert(!MoveSplitEnabled());
    splitOn = 0;
    gBattleTypeFlags = 0;
    assert(!MoveSplitEnabled());

    victoryOn = 1;
    gBattleCommunication[0] = gBattleCommunication[1] = STATE_TURN_START_RECORD;
    gBattleMons[1].hp = 25;
    gBattleTypeFlags = BATTLE_TYPE_LINK;
    assert(!TryCheatFaintOpponent() && scriptsRun == 0);
    gBattleTypeFlags = BATTLE_TYPE_LINK | BATTLE_TYPE_RECORDED_LINK;
    assert(!TryCheatFaintOpponent() && scriptsRun == 0);
    gBattleTypeFlags = BATTLE_TYPE_RECORDED;
    assert(!TryCheatFaintOpponent() && scriptsRun == 0);
    gBattleTypeFlags = 0;
    assert(TryCheatFaintOpponent() && scriptsRun == 1);
    assert(gBattlerTarget == 1 && gBattleMoveDamage == 25);
    assert(gBattleMainFunc == CheatAfterFaint);

    /* Both nearby and online transport sessions reach the same guard. The
       transport tests establish when linkActive is true; here no active
       session may expose the speed keys or skip frames for fast-forward. */
    sBattleScene = true;
    linkActive = false;
    assert(CtrPlatform_BattleSpeedKeys());
    sEarned = 0;
    assert(!FrameShown(sShownTick));
    assert(!FrameShown(sShownTick));
    assert(!FrameShown(sShownTick));
    assert(FrameShown(sShownTick));
    linkActive = true;
    assert(!CtrPlatform_BattleSpeedKeys());
    for (int i = 0; i < 16; ++i) assert(FrameShown(sShownTick));
    sBattleScene = false;
    for (int i = 0; i < 16; ++i) assert(FrameShown(sShownTick));
    return 0;
}
'''
    with tempfile.TemporaryDirectory(prefix='online-link-rules-') as directory:
        c = Path(directory) / 'rules.c'
        executable = Path(directory) / 'rules'
        c.write_text(source)
        subprocess.run([args.cc, '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror',
                        str(c), '-o', str(executable)], check=True)
        subprocess.run([str(executable)], check=True)
    print('PASS: actual link rules reject split and victory cheats; active links retain 1X speed')


if __name__ == '__main__':
    main()
