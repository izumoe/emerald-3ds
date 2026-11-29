# Offline Mystery Gift and Mirage Island

On the 3DS port, a save file adds **Mystery Gift** to the title menu without a
wireless adapter or the original questionnaire. A dedicated catalog shows a
scrolling gift list alongside the selected gift's event description and
in-game item or Pokémon icon. Use left and right or L/R to switch between historical distribution regions: Americas,
Europe, and Japan. The catalog is a curated first pass, not a complete history
of every distribution.

`X` beside a gift and `CLAIMED` in its details mean it was collected; `!` and
`WAITING` mean it is queued for pickup. Already-owned event tickets and their
original event flags are also recognized. For promotional Pokémon, claim
history records gifts collected through this port; the original game did not
retain a general receipt history for Pokémon traded or distributed elsewhere.
Different regional distributions of the same Pokémon have separate claim
history; region entries for the same ticket share its item and claim state.

Choosing a gift continues the save with it queued. Save normally, then speak to
the delivery man upstairs in a Pokémon Center to collect it. If already
upstairs when it is queued, leave and re-enter that floor so he appears.
Multiple different gifts can be queued. If the key-items pocket or party is
full, the corresponding gift remains queued until there is space. Save again
after collecting it.

AuroraTicket enables Birth Island, MysticTicket enables Navel Rock, and Eon
Ticket enables Southern Island. The Japanese Old Sea Map enables Faraway
Island; it is offered as an explicitly labeled cross-region recreation on the
English game. The ferry still follows the normal story requirements. These are
local unlocks, not original Wonder Cards.

The Americas Pokémon collection contains the 21 Journey Across America 2006
`10 ANIV` Pokémon, MYSTRY Mew, SPACE C Deoxys, and ROCKS Metang. The Europe
section includes Aura Mew, the ten English-language 10ANNIV Top 10 Pokémon,
and Doel Deoxys; the same AuroraTicket is also listed there. Japan has
MysticTicket, the Old Sea Map, Jungle Tour Celebi, 2006 Tanabata Jirachi,
the three Hadō Regis, Hadō Mew, Festa Metang, Yokohama Surf Pikachu and
Sapporo Fly Pikachu. These Pokémon are locally generated **recreations**,
not original distribution files. The Japanese events originally targeted
Japanese games: these recreations retain their Japanese-language names and
original trainer names when delivered to the English build. Their moves,
levels, trainer IDs, origin metadata and event personality/IV generation are
reproduced. The English-build Old Sea Map still creates a cross-region Mew
encounter, which is not equivalent to the Japanese-only original event.

For a representative audit, the 3DS runtime generated one Pokémon from each
of the 45 catalog entries in an isolated emulator save. PKTool's Gen III
event checker (commit `dbb6db01486287ebde05aa1ead803aa9279f5a87`) recognized
all 45 as valid events, including their PID/IV relationships, language and
trainer data. `tests/promo_event_legality_check.cpp` reads the resulting 100-byte
party records with PKTool. This samples the generator, not every possible
random seed, and is not a guarantee of acceptance by every service or of
original distribution provenance. Gifts already collected with older builds
are not changed by this update. Many other distributions, including PCNY,
are not included yet.

Historical references: [Journey Across America](https://bulbapedia.bulbagarden.net/wiki/List_of_Journey_Across_America_event_Pok%C3%A9mon_distributions),
[English Generation III distributions](https://bulbapedia.bulbagarden.net/wiki/List_of_English_event_Pok%C3%A9mon_distributions_in_Generation_III),
[Japanese Generation III distributions](https://bulbapedia.bulbagarden.net/wiki/List_of_Japanese_event_Pok%C3%A9mon_distributions_in_Generation_III),
and [Old Sea Map](https://bulbapedia.bulbagarden.net/wiki/Old_Sea_Map).

The Pacifidlog lookout and Route 130 share the saved daily Mirage value. In the
3DS port, approximately one in five values makes Mirage Island visible that
day. Asking repeatedly, reloading, or changing the party does not reroll it;
the normal game clock advances the value. Non-port builds keep the original
personality comparison. A clock that does not advance cannot provide new days.
