"""Exercise the real PC service menu and event scripts with controlled results."""
import subprocess
import tempfile
from pathlib import Path

from voxel_runtime_test import ROOT, function


def run_menu_tests(added):
    source = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
typedef uint8_t u8; typedef uint16_t u16; typedef bool bool8;
#define LAYOUT_POKEMON_CENTER_1F 1
#define LAYOUT_LAVARIDGE_TOWN_POKEMON_CENTER_1F 2
'''
    source += function(added, 'static u8 CtrPcMoveServices(')
    source += function(added, 'static u8 CtrPcMoveServiceResult(')
    source += r'''
int main(void) {
    for (int r=0;r<2;r++) for (int d=0;d<2;d++) {
        int bits = r | (d << 1);
        assert(CtrPcMoveServices(1,r,d)==bits);
        assert(CtrPcMoveServices(2,r,d)==bits);
        assert(CtrPcMoveServices(3,r,d)==0);
        for (int champion=0;champion<2;champion++) {
            int index=0;
            assert(CtrPcMoveServiceResult(index++,champion,bits)==0);
            assert(CtrPcMoveServiceResult(index++,champion,bits)==1);
            if (champion) assert(CtrPcMoveServiceResult(index++,champion,bits)==2);
            assert(CtrPcMoveServiceResult(index++,champion,bits)==6);
            if (r) assert(CtrPcMoveServiceResult(index++,champion,bits)==4);
            if (d) assert(CtrPcMoveServiceResult(index++,champion,bits)==5);
            assert(CtrPcMoveServiceResult(index,champion,bits)==3);
        }
    }
}
'''
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        (path / 'test.c').write_text(source)
        subprocess.run(['gcc', '-std=c11', '-Wall', '-Werror', str(path / 'test.c'), '-o', str(path / 'test')], check=True)
        subprocess.run([str(path / 'test')], check=True)


def run_script(added, prefix, entry, *, accept=True, confirm=True, scales=1, choices=()):
    script = added[added.index(prefix + entry + '::'):]
    instructions, labels = [], {}
    for raw in script.splitlines():
        line = raw.strip()
        if line.endswith('::'):
            labels[line[:-2]] = len(instructions)
        elif line and not line.startswith(('@', '.string', '---', '+++')) and not line.endswith(':'):
            instructions.append(line)
    variables = {'VAR_RESULT': 0, 'VAR_0x8004': 0, 'VAR_0x8005': 0}
    choices = list(choices)
    i, paid, learned, deleted, prompts = labels[prefix + entry], 0, 0, 0, 0
    for _ in range(150):
        line = instructions[i]
        i += 1
        if line == 'goto EventScript_PCMainMenu':
            return paid, scales, learned, deleted
        if line in ('lockall', 'releaseall', 'end'):
            raise AssertionError(f'PC service exited or changed the PC session: {line}')
        if line.startswith('msgbox ') and line.endswith('MSGBOX_YESNO'):
            variables['VAR_RESULT'] = int(accept if prompts == 0 else confirm)
            prompts += 1
        elif line == 'checkitem ITEM_HEART_SCALE':
            variables['VAR_RESULT'] = int(scales > 0)
        elif line.startswith('goto_if_eq '):
            var, expected, target = (v.strip() for v in line[len('goto_if_eq '):].split(','))
            expected = {'NO': 0, 'FALSE': 0, 'TRUE': 1, 'PARTY_NOTHING_CHOSEN': 255, 'MAX_MON_MOVES': 4}.get(expected, expected)
            if variables[var] == int(expected):
                i = labels[target]
        elif line.startswith('goto '):
            i = labels[line[5:]]
        elif line in ('special ChooseMonForMoveRelearner', 'special ChoosePartyMon'):
            assert choices, 'fixture needs the next party choice'
            mon = choices.pop(0)
            variables['VAR_0x8004'] = mon.get('slot', 255)
            variables['VAR_0x8005'] = mon.get('moves', 0)
        elif line == 'special IsSelectedMonEgg':
            variables['VAR_RESULT'] = int(mon.get('egg', False))
        elif line == 'special GetNumMovesSelectedMonHas':
            variables['VAR_RESULT'] = mon.get('moves', 0)
        elif line == 'special TeachMoveRelearnerMove':
            learned += int(mon.get('success', False))
            variables['VAR_0x8004'] = int(mon.get('success', False))
        elif line == 'special MoveDeleterChooseMoveToForget':
            variables['VAR_0x8005'] = mon.get('move_slot', 0)
        elif line == 'special IsLastMonThatKnowsSurf':
            variables['VAR_RESULT'] = int(mon.get('last_surf', False))
        elif line == 'special MoveDeleterForgetMove':
            deleted += 1
        elif line == 'removeitem ITEM_HEART_SCALE':
            assert scales > 0
            scales -= 1
            paid += 1
    raise AssertionError('script did not finish')


def main():
    patch = (ROOT.parent / 'patches/pokeemerald/0160-field-quality-of-life.patch').read_text()
    added = '\n'.join(line[1:] for line in patch.splitlines()
                      if line.startswith('+') and not line.startswith('+++'))
    assert 'setflag FLAG_UNUSED_0x919' in added
    assert 'setflag FLAG_UNUSED_0x91A' in added
    assert 'case 4, FallarborTown_MoveRelearnersHouse_EventScript_PortPCTutor' in added
    assert 'case 5, LilycoveCity_MoveDeletersHouse_EventScript_PortPCDeleter' in added
    run_menu_tests(added)
    reminder = lambda **kw: run_script(added, 'FallarborTown_MoveRelearnersHouse_EventScript_PortPC', 'Tutor', **kw)
    deleter = lambda **kw: run_script(added, 'LilycoveCity_MoveDeletersHouse_EventScript_PortPC', 'Deleter', **kw)
    cancel = {'slot': 255}
    assert reminder(accept=False) == (0, 1, 0, 0)
    assert reminder(scales=0) == (0, 0, 0, 0)
    assert reminder(choices=[cancel]) == (0, 1, 0, 0)
    assert reminder(choices=[{'slot': 0, 'egg': True}, cancel]) == (0, 1, 0, 0)
    assert reminder(choices=[{'slot': 0, 'moves': 0}, cancel]) == (0, 1, 0, 0)
    assert reminder(choices=[{'slot': 0, 'moves': 1, 'success': False}, cancel]) == (0, 1, 0, 0)
    assert reminder(choices=[{'slot': 0, 'moves': 1, 'success': True}]) == (1, 0, 1, 0)
    assert deleter(accept=False) == (0, 1, 0, 0)
    assert deleter(choices=[cancel]) == (0, 1, 0, 0)
    assert deleter(choices=[{'slot': 0, 'egg': True}]) == (0, 1, 0, 0)
    assert deleter(choices=[{'slot': 0, 'moves': 1}]) == (0, 1, 0, 0)
    assert deleter(choices=[{'slot': 0, 'moves': 2, 'move_slot': 4}, cancel]) == (0, 1, 0, 0)
    assert deleter(choices=[{'slot': 0, 'moves': 2}], confirm=False) == (0, 1, 0, 0)
    assert deleter(choices=[{'slot': 0, 'moves': 2, 'last_surf': True}]) == (0, 1, 0, 0)
    assert deleter(choices=[{'slot': 0, 'moves': 2}]) == (0, 1, 0, 1)
    print('PASS PC services: independent unlocks, menu mapping, payment, cancellation and Surf safeguard')


if __name__ == '__main__':
    main()
