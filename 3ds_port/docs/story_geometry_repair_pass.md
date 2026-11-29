# Story geometry: repair pass

This follows the [pre-playtest review](story_geometry_playtest_review.md).
The older review is a snapshot of the previous pack; this page tracks the
subsequent work and its remaining checks.

| Location | Changes in this pass | Still to check |
|---|---|---|
| Mt. Chimney | A freestanding meteorite machine uses a pedestal and rounded vessel. Guarded terrain records use clean rock behind it. Shallow rock backings fill the sampled openings beneath the crater ledge; a lattice check keeps them below walkable surfaces. A drawn rock border replaces the streaked default border visible behind the crater. | Some cliff faces still look stretched. Check Maxie and Archie, the meteorite interaction, crater edges and the battle camera on hardware. |
| Mt. Pyre exterior | The connected climb has explicitly assigned physical levels, 39 stair cells with treads and a continuous shared height lattice. The original collision and event tiles are unchanged; independent depth keeps actors aligned with their cells. | Inspect every route, the fog transitions and the summit warp in-game. The host scene has about 63,000 vertices for this layout versus 39,000 previously, so check frame rate on New 3DS, especially with stereo and depth of field enabled. |
| Mt. Pyre summit | The three central flights have shallow physical treads, with separate tread and riser sampling from the original stair art. The two lower flights share the existing 16-pixel rise. The altar has taller, closed-backed stones and a lower table; all 34 white, ochre and blue summit markers are dimensional and keep their ground layer. A collapsed eastern middle-terrace corner is rejoined. An earlier staged emulator walk reached Archie's departure and the Magma Emblem handoff. | Other terrace and cliff shapes are still rough, especially from side and reverse angles. Review the current grunts, full orb scene, fog and camera paths, plus stereo and performance on hardware. The earlier staged take hid the grunts. |
| Cave of Origin | Entrance, 1F and B1F now have first-pass relief on blocked rock. B1F's small rocks and crystal-bearing tiles rise with the surrounding rock. Walkable cells and event positions are preserved. A staged emulator walk used the 1F ladder, reached Wallace, tried a wrong answer and the Sky Pillar answer, then regained control. The two inner floors use a drawn rock border, removing the dark streak seen in the sampled dialogue and ladder views. The entrance retains its original border, since the same change exposed its corners. | The crystals are still part of the terrain rather than independent objects. Review lighting, ladders, room boundaries and border performance on hardware. |
| Sootopolis and Route 128 | A staged emulator entry from the Pokémon Center played the Sootopolis Groudon and Kyogre confrontation in rain and returned to the player. Matching staged saves in the original GBA game and current port show the pale ring during Archie's initial Route 128 dialogue in rain. The staged port scene continued through Maxie's departure and Steven's visit. | Check the natural transition out of Seafloor Cavern and compare the rest of the crisis, and review Sootopolis weather, crater and fences in stereo on hardware. |
| Victory Road | All five 1F spans, both B1F spans and both B2F spans have physical raised decks and approaches. The existing north B1F bridge retains its two-tile height. Shared underpass cells use the original actor elevation to distinguish the two levels; B2F water remains unchanged. | Walk every crossing in-game, including Wally's approach and battle transition. Check stereo, sprite occlusion and performance on hardware; the 1F terrain is denser. |
| Sky Pillar summit | Both summit states have a raised upper floor and a two-cell stair flight; the doorway, story trigger and Rayquaza retain their original x/z positions. A staged emulator walk from 5F reached the trigger, played the awakening and departure, and returned from the message. | Check the awakening in stereo and on hardware. The physical 3DS wall-flicker report on floors 1–5 is still open. |
| Stern's Shipyard | The workshop visible through the 2F balcony now has dimensional machinery, console and girders; the two 1F crane hooks have shallow extruded models. The office no longer draws three redundant desk strips; the same strips remain where other rooms need them. | Check the 1F machinery, hooks and girders in stereo. |

The repair data is guarded by the original map and, for the Pyre climb, the
previous terrain. Its heights and stair cuts are installed by the normal
terrain generator. The machine is in the normal building generator, not a
replacement partial pack. The original game save and collision data do not
need editing.

## Checks and limits

- The machine passed its pixel-exact model proof. Host views were inspected
  from both sides; its backing records are tested separately. A targeted
  scan of the central crater at pitches 34, 40 and 46 reported 4,427 hole
  pixels before the rock backings and none after them across its sampled views.
  Those aggregate counts do not establish that the whole crater is gap-free.
  A staged emulator view showed the drawn border without the long black
  streaks, and a walk into the cable-car station completed its warp.
- The three Origin layouts match their original map drawings in the host's
  original-projection check. Their new relief is restricted to blocked cells,
  with shared edges and map events checked by `story_cave_relief_test.py`.
  The drawn borders on 1F and B1F were also inspected in an emulator; the
  entrance keeps its old border after the alternative produced corner gaps.
- Host checks verify the Pyre route's shared height edges, all stair cuts,
  and selected physical levels. A C test loads the same relief data as the
  game and samples actor height and depth at fractional points on the climb
  and summit. A targeted summit scan at pitch 34 and nearby follow-camera
  positions reported 8,254 hole pixels before the corner fix and 545 after;
  that count is a diagnostic across views, not a claim that the entire map
  is gap-free.
- Whole-game host chunk, static-model, and connected-map page-arena budget
  checks pass for this pack. The machine passed its individual model proof,
  but the full model library's `--verify` reports room-drawing differences
  in Aqua Hideout B2F, a Fortree house, Lilycove Contest Hall, the Weather
  Institute, Oceanic Museum 2F and Victory Road 1F and B1F. The raised
  Victory Road spans intentionally change the original projection, but the
  differences have not been individually classified. The six Shipyard 1F
  desk lint reports are addressed by removing the duplicate origin placements;
  shared furniture placements in 2F and Aqua Hideout were retained and checked.
  The other room-drawing failures remain open rather than being waived.
- All five Sky Pillar floors and their clean variants have no overlapping
  coplanar axis-aligned wall triangles in the finite host scenes, including
  terrain-to-terrain and model-to-terrain pairs. A brief stereo emulator
  walk did not reproduce the reported side-wall flicker. Neither test proves
  the physical 3DS problem fixed: the host scenes omit the map border and
  hardware depth behavior can differ.
- The playtest terrain was built by applying guarded changes to the previous
  complete relief pack. A semantic diff checks which layouts changed; this
  avoids taking unrelated terrain changes from a fresh whole-world solve.
  The selected terrain was also checked against a targeted regeneration.

An emulator using copied, repositioned saves walked the Pyre exterior and
three central summit flights, reached the summit story handoff, showed the
machine in place, and played Wallace's Cave of Origin conversation. These
are not complete story playthroughs or a physical 3DS performance test.
Keep the affected voxel status entries open until the actual story scenes,
all approaches and stereo behavior have been reviewed.

The summit follow-up was also checked with a staged walk from the lower
approach to the upper landing. A targeted terrain regeneration matches the
repaired summit heights, depths and cut masks; the regenerated complete model
pack changes placements and texture pages only for the summit. The marker
models and altar each pass their individual artwork proofs, and the summit's
sampled chunks stay under the renderer's vertex budget. These checks do not
establish that every terrace is complete or that stereo performance is safe on
hardware.

## Remaining from the original review

- Finish the crater seams outside the machine.
- Review Sootopolis crater heights and fences. The initial rainy Route 128
  shot was compared live against the original using staged actors, weather,
  and a reconstructed GBA viewport; check the natural scene transition and
  remaining crisis as well.
- Investigate the Sky Pillar wall flicker and check the awakening in stereo
  on hardware.
- Inspect Stern's Shipyard's downstairs machine, girders and hooks in stereo.
