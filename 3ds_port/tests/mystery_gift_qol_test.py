"""Guard the offline event selection and daily Mirage Island behavior."""
from pathlib import Path
import re

root = Path(__file__).resolve().parents[2]
game = root / 'build/production'
menu = (game / 'src/main_menu.c').read_text()
time = (game / 'src/time_events.c').read_text()
scripts = (game / 'data/scripts/cable_club.inc').read_text()
bridge = (root / '3ds_port/src/3ds_game_full.c').read_text()
watcher = (game / 'data/maps/PacifidlogTown_House5/scripts.inc').read_text()
route = (game / 'data/maps/Route130/scripts.inc').read_text()
assert 'IsMirageIslandPresent' in watcher and 'IsMirageIslandPresent' in route
branch = time.split('bool8 IsMirageIslandPresent(void)', 1)[1].split('#else', 1)[0]
assert '(GetMirageRnd() >> 16) % 5 == 0' in branch
assert 'Random()' not in branch
assert sum(v % 5 == 0 for v in range(65536)) == 13108
assert all(name in menu for name in ('sPortGiftAurora', 'sPortGiftMystic', 'sPortGiftEon'))
assert 'Task_PortGiftCancel' in menu and 'CB2_ContinueSavedGame' in menu
assert 'ScriptContext_IsEnabled()' in bridge and 'PortMysteryGift_EventScript_Queued' in bridge
for key in ('AURORA', 'MYSTIC', 'EON'):
    assert f'FLAG_PORT_PENDING_{key}' in bridge
    assert f'goto_if_set FLAG_PORT_PENDING_{key}, CableClub_EventScript_ShowMysteryGiftMan' in scripts
    assert f'clearflag FLAG_PORT_PENDING_{key}' in scripts
for scene, item, flag in (
    ('Aurora', 'ITEM_AURORA_TICKET', 'FLAG_ENABLE_SHIP_BIRTH_ISLAND'),
    ('Mystic', 'ITEM_MYSTIC_TICKET', 'FLAG_ENABLE_SHIP_NAVEL_ROCK'),
    ('Eon', 'ITEM_EON_TICKET', 'FLAG_ENABLE_SHIP_SOUTHERN_ISLAND'),
):
    part = scripts.split(f'PortMysteryGift_EventScript_{scene}::', 1)[1].split('releaseall', 1)[0]
    assert part.index('checkitem ' + item) < part.index('checkitemspace ' + item) < part.index('giveitem ' + item)
    assert part.index('giveitem ' + item) < part.index('setflag ' + flag)
    assert 'PortMysteryGift_EventScript_BagFull' in part
    assert f'PortMysteryGift_EventScript_{scene}Already' in part
print('PASS offline ticket guards, ferry flags and daily Mirage odds')

# The UI index, delivery table and permanent claim bits must stay in lockstep.
promo_header = (root / '3ds_port/include/port_event_promos.h').read_text()
promo_species = re.findall(r'\{SPECIES_([A-Z0-9_]+), \{MOVE_', promo_header)
ui_rows = re.findall(r'\{sPortPromoName(\d+), 0, PORT_PROMO_CLAIM_FLAG_BASE \+ (\d+), 0, 0, PORT_PROMO_FIRST_SELECTION \+ (\d+)\}', menu)
assert len(promo_species) == 45 and len(ui_rows) == 25
new_rows = re.findall(r"\{sPortPromoName(\d+), 0, 0, 0, 0, PORT_PROMO_SELECTION\((\d+)\)\}", menu)
assert [tuple(map(int, row)) for row in new_rows] == [(i, i) for i in range(25, 45)]
assert all(tuple(map(int, row)) == (i, i, i) for i, row in enumerate(ui_rows))
assert promo_species.count('MEW') == 3 # MYSTRY, Aura, and Hado have independent claim IDs
assert 'PORT_CATALOG_ROWS' in menu and 'PortGiftIsPending' in menu and 'PortGiftIsClaimed' in menu
assert all(x in menu for x in ('PORT_REGION_AMERICAS', 'PORT_REGION_EUROPE', 'PORT_REGION_JAPAN'))
assert 'FLAG_UNUSED_0x04C' in bridge and 'PortMysteryGift_EventScript_OldSeaMap' in scripts
assert 'PortMysteryGift_EventScript_PartyFull' in scripts
print('PASS catalog indexing, scrolling and one-time gift statuses')

# Region-specific duplicates are separate Pokemon but the same ticket remains shared.
assert 'gift->selection == 1' in menu and 'PORT_REGION_EUROPE' in menu
assert 'gift->selection == 28' in menu and 'gift->selection == 29' in menu
assert 0x33 + 24 == 0x4B < 0x4C
assert 4 + 24 == 28 and 25 + 5 == 30 # selection 29 stays with the Old Sea Map
assert len(promo_species) <= 48 # three 16-bit pending variables
sea = scripts.split('PortMysteryGift_EventScript_OldSeaMap::', 1)[1].split('PortMysteryGift_EventScript_OldSeaMapAlready::', 1)[0]
assert sea.index('checkitemspace ITEM_OLD_SEA_MAP') < sea.index('giveitem ITEM_OLD_SEA_MAP')
assert 'FLAG_ENABLE_SHIP_FARAWAY_ISLAND' in sea and 'clearflag FLAG_UNUSED_0x04C' in sea
assert 'sDescMovedStory' in menu and 'sDescStoryEvent' in menu and 'sDescAura' in menu
print('PASS regional filters, independent Mew gifts and Old Sea Map handoff')

# Icons are released without using the temporary item sprite template.
assert 'AddItemIconSprite' in menu and 'CreateMonIconNoPersonality' in menu
assert 'FreeSpriteTilesByTag(PORT_CATALOG_ICON_TAG)' in menu
assert 'FreeAndDestroyMonIconSprite' in menu and 'FreeMonIconPalettes' in menu
print('PASS catalog icon setup and cleanup hooks')

# Dedicated catalog: 11 visible entries, filtered by region, with text and icons.
assert '#define PORT_CATALOG_ROWS 11' in menu
assert 'PortGiftForRegion' in menu and 'PortGiftRegionCount' in menu
assert 'sPortCatalogWindows' in menu and 'sRegionNames' in menu
assert 'sDescFaraway' in menu and 'sPortGiftInGame' in menu and 'sCatalogMarkStory' in menu
assert 'PortGiftIsStoryEvent(gift)' in menu
assert all(flag in menu for flag in (
    'FLAG_AURORA_TICKET_GIVEN',
    'FLAG_MYSTIC_TICKET_GIVEN',
    'FLAG_EON_TICKET_GIVEN',
    'FLAG_ITEM_ABANDONED_SHIP_OLD_SEA_MAP',
))
assert all(x in menu for x in ('sDescJaa', 'sDescMystery', 'sDescSpace', 'sDescRocks', 'sDescAura'))
print('PASS dedicated regional catalog descriptions and layout')

# The enlarged stage is scoped to the catalog and released when it closes.
assert 'gPortGiftCatalogActive = TRUE' in menu
assert menu.count('gPortGiftCatalogActive = FALSE') >= 3
assert 'sCentred.screen == CTR_CENTRED_MAIN_MENU' in bridge
assert 'CtrVideo_SetStageZoomed(!caughtMonPage && (catalog' in bridge
print('PASS catalog-only enlarged presentation and reset paths')
