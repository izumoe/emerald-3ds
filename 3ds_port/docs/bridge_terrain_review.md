# Bridge and terrain review

These are review findings, not a claim that every crossing has been fixed.
The [eight remaining Victory Road spans](images/bridge-review/victory-remaining-spans.png)
and [both Shoal Cave spans in each tide](images/bridge-review/shoal-both-spans.png)
use the actual engine's scene builder and the current model pack. They do not
show actors, real game lighting, or both sides of a crossing at once. The
entrance view shows the current game geometry; its separate study is not
integrated. Magenta beyond a map edge is the host viewer's background.

| Location | What the review found | What to do next |
|---|---|---|
| Victory Road 1F, Wally approach `(4,25)`–`(11,26)` | The long bridge and connected platform are still essentially flat. This is also a scripted story approach. | Model the landings and an independent deck; verify the lower route, Wally's movement and the battle camera. |
| Victory Road B1F east `(35,15)`–`(40,16)` | The other B1F span remains flat, alongside raised rock and stairs. An emulator walk crossed its upper route, but did not test the lower route. The two-tile north bridge was already converted, but this is a separate crossing. | Author the deck and both approaches against the actual map cells, then check movement above and below and the adjoining stair and ladder routes. |
| Victory Road 1F and B2F, other spans | The other 1F spans and the two B2F spans are also visible in the review sheet. B2F's spans sit beside the water; 1F's north-center span has no shared-elevation bridge cells identified in the map. | Treat each landing, stair and underpass individually; check what is actually accessible under north-center and test Surf and waterfalls on B2F. |
| Shoal Cave inner room, both tides | Two physical spans appear in both low- and high-tide versions. The host views show the same deck drawn flat, with water under the high-tide variant. | Check the original game's elevation labels and access before assigning a height; model for both map variants and verify walking, Surf, water animation and camera clearance. |
| Routes 119 and 120 | A fresh terrain build improves Route 119's cliff and waterfall around the north bridge. The bridges and their approaches still need visual and in-game review; an earlier Route 120 host view flagged a possible jagged rock tip, which should be rechecked with the corrected previewer. | Check both sides, abutments and any route beneath before calling either complete. |
| Weather Institute exterior | The [earlier Route 119 shot](images/bridge-review/weather-institute-flat.png) showed the building as flat map artwork. It now has a [first-pass 3D exterior](weather_institute_exterior.md) with front steps. | Check the doorway, neighboring waterfall, camera views and stereo on hardware. |

The full list of Victory Road's nine spans and the completed B1F crossing is
in [Victory Road manual review](victory_road_manual_review.md). The other
eight still need reviewed playable models. The terrain comparison below does
not turn their existing flat artwork into bridges.

## Regenerated terrain

The [before/after sheet](images/bridge-review/terrain-comparison.png) compares
the previous playtest terrain with a fresh full build, using the same camera
for each pair. The rebuilt Route 119 has a clearer north bridge and waterfall;
the western Lilycove stairs no longer sit behind a large cliff slab. The
magenta at Lilycove's map boundary is the host viewer's
clear color; adjacent maps are not loaded in that still.

An earlier version of this sheet used a previewer that read cut-mask textures
from the installed pack even when a different terrain pack was selected.
The viewer now reads the selected pack, and this sheet has been regenerated;
the earlier Route 120 stills should be rechecked before relying on them.

Compared by meaning rather than by raw texture-table indices, the stored
rebuild changes terrain on Route 119, Route 120, Route 121 and Lilycove.
Some other maps' cut records were merely renumbered: their tilesets, masks,
and remaining cut fields are the same. Victory Road B1F's physical bridge
and terrain patch are present in both. The regenerated pack is installed in
the local review build; the prior playtest archive is retained.

An emulator walk also crossed the Route 119 north bridge in this build. The
runtime can raise a connected map to meet its neighbor. Tests against
the actual runtime seam code check 55 walkable crossing cells from Route 119
through Fortree, Routes 120–121, Lilycove and Route 124. Both the old and new
packs align those tested cell centers after the runtime adjustment. This does
not prove every triangle edge or bridge can be traversed, and a console
playthrough is still needed. Sampled host chunk budgets passed for the
reviewed routes and Lilycove.

To repeat the data and runtime checks, with `build/production` prepared:

```sh
python3 3ds_port/scripts/voxel_relief_diff.py OLD.bin NEW.bin --json /tmp/relief-diff.json
python3 3ds_port/tests/voxel_relief_diff_test.py
python3 3ds_port/tests/fortree_terrain_seams_test.py NEW.bin
```

The diff resolves cut variants to their source tilesets, metatiles and masks;
it still reports raw record churn separately. It is a data comparison, not a
visual or collision test.

A separate raw terrain generation followed by a targeted Route 111/Lavaridge
terrace solve differed from this stored full build on that group. The exact
cause has not been isolated, and a targeted solve is not the same as a second
whole-game build. Do not assume that another full regeneration reproduces
this pack: compare the resulting data and review meaningful changes first.
