#!/usr/bin/env python3
"""Append the hand-authored Oldale boutique without distributing ROM assets.

The two small block maps are created from numeric metatile placements and the
player's existing Mart border/map. Original IDs and all other Mart maps stay
unchanged. Safe to rerun on an already generated tree.
"""
from __future__ import annotations
import argparse
import copy
import json
from pathlib import Path
import struct

MART_LAYOUT = 'LAYOUT_OLDALE_TOWN_MART_BOUTIQUE'
BOUTIQUE_LAYOUT = 'LAYOUT_OLDALE_TOWN_BOUTIQUE'
GENERATED_LAYOUTS = {MART_LAYOUT, BOUTIQUE_LAYOUT}
MAP = 'OldaleTown_Boutique'
GROUP = 'gMapGroup_IndoorBoutiques'
LAYOUT_COUNT_BEFORE = 441
RACK_STYLES = ((8, 3, 'ORIGINAL'), (9, 3, 'OCEAN'), (8, 5, 'SUNSET'), (9, 5, 'PLUM'))

SCRIPT = '''OldaleTown_Boutique_MapScripts::
\t.byte 0

OldaleTown_Boutique_EventScript_Stylist::
\tlock
\tfaceplayer
\tmsgbox OldaleTown_Boutique_Text_Welcome, MSGBOX_DEFAULT
\tclosemessage
#ifdef PORT_BRIDGE
\tspecialvar VAR_RESULT, Port_OpenBoutiqueWardrobe
\tgoto_if_eq VAR_RESULT, FALSE, OldaleTown_Boutique_EventScript_Goodbye
\twaitstate
#endif
OldaleTown_Boutique_EventScript_Goodbye::
\tmsgbox OldaleTown_Boutique_Text_Goodbye, MSGBOX_DEFAULT
\trelease
\tend

OldaleTown_Boutique_Text_Welcome:
\t.string "Welcome to our little BOUTIQUE!\\n"
\t.string "Let's find a style that suits you.$"

OldaleTown_Boutique_Text_Goodbye:
\t.string "Come back whenever you'd like\\n"
\t.string "to try a different look!$"
'''

for palette, (x, y, name) in enumerate(RACK_STYLES):
    SCRIPT += f'''
OldaleTown_Boutique_EventScript_Rack{name.title()}::
\tlockall
\tmsgbox OldaleTown_Boutique_Text_Rack{name.title()}, MSGBOX_DEFAULT
\tclosemessage
\tsetvar VAR_0x8004, {palette}
\tgoto OldaleTown_Boutique_EventScript_RackPreview

OldaleTown_Boutique_Text_Rack{name.title()}:
\t.string "Try on the {name} style.$"
'''
SCRIPT += '''
OldaleTown_Boutique_EventScript_RackPreview::
#ifdef PORT_BRIDGE
\tspecialvar VAR_RESULT, Port_PreviewBoutiqueStyle
\tgoto_if_eq VAR_RESULT, FALSE, OldaleTown_Boutique_EventScript_RackDone
\twaitstate
#endif
OldaleTown_Boutique_EventScript_RackDone::
\treleaseall
\tend
'''


def write(path: Path, data: bytes | str) -> None:
    data = data.encode('utf-8') if isinstance(data, str) else data
    if not path.is_file() or path.read_bytes() != data:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def json_write(path: Path, value) -> None:
    write(path, json.dumps(value, indent=2) + '\n')


def boutique_blocks() -> list[int]:
    rows = [[0x3201] * 11 for _ in range(10)]
    rows[0] = [0x0610] + [0x0613] * 9 + [0x0615]
    rows[1] = [0x0618] + [0x061C] * 9 + [0x061D]
    for y in range(2, 10):
        rows[y][0], rows[y][10] = 0x0618, 0x061D
    rows[9] = [0x0618] + [0x061C] * 9 + [0x061D]
    rows[9][5] = 0x0216  # Existing Shop south-arrow exit, collision0/elevation0.
    rows[3][1:3] = [0x0639, 0x063A]
    # The authored model paints these racks. Original Shop shelf metatiles
    # would also trigger the ordinary Poke Mart stock message on unused sides.
    for y in (3, 5):
        rows[y][8:10] = [0x0601, 0x0601]
    rows[2][9] = 0x062D
    rows[7][7:9] = [0x0639, 0x063A]
    return [value for row in rows for value in row]


def layout(base: dict, ident: str, name: str, folder: str, height: int) -> dict:
    out = copy.deepcopy(base)
    out.update(id=ident, name=name, width=11, height=height,
               border_filepath=f'data/layouts/{folder}/border.bin',
               blockdata_filepath=f'data/layouts/{folder}/map.bin')
    return out


def generate(root: Path, *, builder: bool = False) -> None:
    path = root / 'data/layouts/layouts.json'
    document = json.loads(path.read_text())
    layouts = document['layouts']
    ids = [entry['id'] for entry in layouts]
    # Old builder recipes are not silently upgraded to a different engine ABI.
    if builder and MART_LAYOUT not in ids:
        return
    if ids.index('LAYOUT_MART') != 62:
        raise ValueError('Pinned Mart layout ID changed; refusing to shift IDs')
    base = layouts[62]
    wanted = [layout(base, MART_LAYOUT, 'OldaleTown_MartBoutique_Layout', 'OldaleTown_MartBoutique', 8),
              layout(base, BOUTIQUE_LAYOUT, 'OldaleTown_Boutique_Layout', MAP, 10)]
    if MART_LAYOUT not in ids:
        if len(layouts) != LAYOUT_COUNT_BEFORE:
            raise ValueError('Append-only boutique layouts require the pinned441-layout table')
        layouts.extend(wanted)
    else:
        for index, entry in enumerate(wanted, LAYOUT_COUNT_BEFORE):
            if index >= len(layouts) or layouts[index]['id'] != entry['id']:
                raise ValueError('Boutique layout IDs must remain442/443')
            layouts[index] = entry
    json_write(path, document)

    mart = root / base['blockdata_filepath']
    values = list(struct.unpack('<88H', mart.read_bytes()))
    values[5], values[11 + 5] = 0x067D, 0x0685
    # Shop0x285 already has MB_ANIMATED_DOOR and a field_door.c animation.
    for entry, blocks in zip(wanted, (values, boutique_blocks())):
        write(root / entry['blockdata_filepath'], struct.pack('<' + 'H' * len(blocks), *blocks))
        write(root / entry['border_filepath'], (root / base['border_filepath']).read_bytes())

    oldale = root / 'data/maps/OldaleTown_Mart/map.json'
    record = json.loads(oldale.read_text())
    record['layout'] = MART_LAYOUT
    door = dict(x=5, y=1, elevation=0, dest_map='MAP_OLDALE_TOWN_BOUTIQUE', dest_warp_id='0')
    if len(record['warp_events']) == 2:
        record['warp_events'].append(door)
    elif len(record['warp_events']) == 3 and record['warp_events'][2]['dest_map'] == door['dest_map']:
        record['warp_events'][2] = door
    else:
        raise ValueError('Unexpected Oldale Mart warp table; refusing to change existing warp IDs')
    json_write(oldale, record)

    boutique = dict(id='MAP_OLDALE_TOWN_BOUTIQUE', name=MAP, layout=BOUTIQUE_LAYOUT,
                    music='MUS_POKE_MART', region_map_section='MAPSEC_OLDALE_TOWN',
                    requires_flash=False, weather='WEATHER_NONE', map_type='MAP_TYPE_INDOOR',
                    allow_cycling=False, allow_escaping=False, allow_running=False,
                    show_map_name=False, battle_scene='MAP_BATTLE_SCENE_NORMAL', connections=None,
                    object_events=[dict(graphics_id='OBJ_EVENT_GFX_BEAUTY', x=3, y=3, elevation=3,
                        movement_type='MOVEMENT_TYPE_FACE_DOWN', movement_range_x=0, movement_range_y=0,
                        trainer_type='TRAINER_TYPE_NONE', trainer_sight_or_berry_tree_id='0',
                        script='OldaleTown_Boutique_EventScript_Stylist', flag='0')],
                    warp_events=[dict(x=5, y=9, elevation=0, dest_map='MAP_OLDALE_TOWN_MART', dest_warp_id='2')],
                    coord_events=[], bg_events=[dict(type='sign', x=x, y=y, elevation=0,
                        player_facing_dir='BG_EVENT_PLAYER_FACING_NORTH',
                        script=f'OldaleTown_Boutique_EventScript_Rack{name.title()}')
                        for x,y,name in RACK_STYLES])
    json_write(root / f'data/maps/{MAP}/map.json', boutique)
    write(root / f'data/maps/{MAP}/scripts.inc', SCRIPT)
    groups_path = root / 'data/maps/map_groups.json'
    if groups_path.exists():
        groups = json.loads(groups_path.read_text())
        if GROUP not in groups['group_order']:
            if len(groups['group_order']) != 34:
                raise ValueError('Append-only boutique map requires the pinned34-group table')
            groups['group_order'].append(GROUP)
            groups[GROUP] = [MAP]
        elif groups['group_order'].index(GROUP) != 34 or groups[GROUP] != [MAP]:
            raise ValueError('Boutique map ID must remain34,0')
        json_write(groups_path, groups)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tree', type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument('--builder', action='store_true')
    args = parser.parse_args()
    generate(args.tree.resolve(), builder=args.builder)


if __name__ == '__main__':
    main()
