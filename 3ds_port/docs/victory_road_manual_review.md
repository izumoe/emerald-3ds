# Victory Road: manual geometry review

Most crossings still have blocked-rock relief with flat walkable landings,
stairs and bridges. The B1F north crossing now has a physical bridge and
landings in the normal asset generator. Its [above/below host illustration](images/victory-road-manual/basement-physical-routes.png)
shows the same map cell from the two levels; the character is placed for
illustration, not captured in gameplay. The remaining early studies are
isolated host composites; see the [study instructions and limitations](../experiments/victory_road_manual_pass/README.md).

| Floor | Manual review | Remaining work |
|---|---|---|
| 1F | The entrance bridge `(12,34)` now has a study with raised landings, sloped stairs, a separate deck and manually shaped corners. Its [before/after](images/victory-road-manual/entrance-comparison.png) and [sweep](images/victory-road-manual/entrance-sweep.gif) retain the surrounding cave in the preview. | Finish cliff side/texture cleanup and validate the deck, stairs and passage beneath it. The [Wally approach](images/victory-road-manual/wally-approach-current.png), including the span `(4,25)`–`(11,26)` and the large upper platform, is still flat. Check Wally's movement and battle camera. The other three spans and their stairs also need individual passes. |
| B1F | The bridge `(23,8)` is two tiles high and aligned directly over its lower route. Its landings and stairs meet the deck, and the full asset generator includes it. Host checks exercise fractional steps on both levels and stairs; an emulator walk reached the deck and passed underneath it. | Test on a 3DS, including occlusion, collisions and the cave camera. Review stretched rock, the other span `(35,15)`–`(40,16)`, boulder and breakable-rock routes, and ladder entrances. |
| B2F | Inspected the [west](images/victory-road-manual/b2f-west-current.png) and [east](images/victory-road-manual/b2f-east-current.png) crossings beside the water. Both have flat bridges and visibly stretched rock. | The spans `(9,19)`–`(18,20)` and `(30,18)`–`(38,19)` share raised walkable areas. Water uses label 1, and two stair flights `(34,9)` and `(40,23)` have unresolved levels. The label-0 transitions at the span approaches also need explicit modelling; do not infer their physical heights. Check Surf, waterfalls and both passage levels. |

## Bridge checklist

The current map data contains **nine distinct spans** across the three floors.
The [numbered map](images/victory-road-manual/victory-bridge-inventory.png)
shows their locations: blue outlines indicate the original two studies;
yellow outlines indicate spans without a study. The generator includes the
B1F north model; the other eight still lack a reviewed playable model. Eight have shared
elevation-15 cells and neighboring level-3 ground, suggesting routes over
and under; actual traversal still needs checking. Elevation values are labels,
so they do not establish that every span should be the same physical height.

| Map # | Location | Study status | Particular review |
|---:|---|---|---|
| 1 | 1F entrance `(12,34)`–`(19,35)` | One-tile host study | Rework height if appropriate; align and test both levels and stairs. |
| 2 | 1F Wally approach `(4,25)`–`(11,26)` | No study | Large connected upper platform; check Wally's walk and battle camera. |
| 3 | 1F east `(24,27)`–`(32,28)` | No study | Landings, two stair flights and the lower route. |
| 4 | 1F north-center `(18,17)`–`(23,18)` | No study | No shared-elevation bridge cells were found; inspect what lies beneath rather than assuming an underpass. |
| 5 | 1F north-east `(27,17)`–`(35,18)` | No study | Elevated endpoints and lower route. |
| 6 | B1F north `(23,8)`–`(28,9)` | Integrated, host and emulator tested | Check gameplay, sprite visibility and clearance on hardware; refine adjacent rock. |
| 7 | B1F east `(35,15)`–`(40,16)` | No study | Lower route and nearby stair/ladder access. |
| 8 | B2F west `(9,19)`–`(18,20)` | No study | Shared landing area, transition cells, water and Surf. |
| 9 | B2F east `(30,18)`–`(38,19)` | No study | Shared landing area, transition cells, water and Surf. |

## Related bridge work elsewhere

- **Shoal Cave inner room:** two long flat spans, `(7,5)`–`(36,6)` and
  `(5,21)`–`(20,22)`, appear in both low- and high-tide layouts. These are
  two physical crossings with two map variants, not four bridges. A
  [side-by-side host view](images/shoal-bridge-tides.png) shows one in each
  state. The high-tide middle sections use water-backed metatiles `0x393`,
  `0x394`, `0x395`, `0x39B`, `0x39C` and `0x39D`, so searching only for
  Victory Road's bridge tiles misses them. Check over/under passage, Surf,
  water animation and both tides before reuse.
- **Route 119 and Route 120:** the maintained
  [voxel status](../../docs/VOXEL_STATUS.md) records faults under the
  bridges and dark abutments. These are existing issues, not newly verified
  fixes.
- **Fortree:** the lowered bridge-over-trees tile now retains the same 3D
  trees underneath as the raised tile. This addresses one likely source of
  the stepping glitch; an emulator walk did not show the tree flicker, but
  hardware review is still needed. The modeled planks themselves currently
  remain static when stepped on. The Cycling Road on Route 110 is also
  modeled, though its bridge and curbs are marked for improvement.

The cave search covered maps using `gTileset_Cave` and the two known bridge
tile sets in the prepared production tree; it is not an exhaustive inventory
of every bridge in Hoenn. The checks above compare the current map data and
packed model rectangles with host views; console behavior and later source
changes may differ.

The guarded B1F patch also survives a fresh whole-game terrain export. A
[separate terrain review](bridge_terrain_review.md) compared that export to
the previous playtest: meaningful changes are confined to Routes 119–121 and
Lilycove; some other raw cut changes are table reordering. The reviewed build
uses the fresh terrain. Its tested walkable map seams align, but the cave
bridges listed above still need their own modelling and traversal checks.

The full-map host scan sampled every six cells and reported zero possible-hole
cells on each current floor, but substantial side/deformed-surface candidates
(1F 49/215, B1F 56/205, B2F 30/143). These are leads, not a count of proven
faults. The two studies' more focused composite scans also found zero sampled
possible-hole cells, but still flagged many side/deformed surfaces. Neither
scan tests a character walking or the actual 3DS renderer. Angled scans of the
two-tile B1F study found no sampled holes within its working box; a reverse
view still showed six possible holes elsewhere in the existing cave.

Before marking each crossing complete, verify upper and lower traversal and
map events on every affected cell, then check the camera, sprite clearance,
hardware memory and frame rate. Wally's scene needs its own check on 1F.
