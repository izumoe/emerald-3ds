# Story geometry: pre-playtest review

This is a targeted review of the current local production pack, not a sign-off
for these maps. See the [visual review sheet](images/story-geometry-review/story-geometry-contact.png)
and the [Route 128 water comparison](images/story-geometry-review/route128-water-comparison.png).
This page records the earlier snapshot; subsequent changes are tracked in the
[repair pass](story_geometry_repair_pass.md).

## Findings and next work

| Priority | Location | What was checked and what remains |
|---|---|---|
| High | Mt. Chimney, machine and crater | Current engine views around `(14,6)` and `(15,11)` show the machine still painted flat on the ledge and stretched, discontinuous crater faces at oblique views. A staged emulator view also shows the flat machine and layered dark faces below its ledge. The magenta outside the host map alone is not an in-game hole. Repair terrain and machine together; the earlier isolated machine trial exposed new gaps. Recheck Maxie, Archie, the meteorite and the battle transition on the scripted cameras. |
| High | Mt. Pyre exterior and summit | Current views show raised blocked-rock borders, but the climb's stairs and walkable levels and the summit orb platform still read flat. A staged emulator walk crossed from exterior `(20,10)` to the summit: fog and Aqua grunts appeared, and the player reached a grunt's dialogue. This is not a complete summit/orb scene test. Model the walkable tiers, stairs and summit without blocking the original routes, then check the orb event, fog and cameras. |
| High | Cave of Origin B1F | The current view around Wallace `(9,13)` shows a largely flat floor and rock-ring artwork. The entrance, route and Wallace staging need an authored cave pass, with darkness, character visibility and the scripted camera checked in game. |
| High | Sky Pillar | Both summit layouts show upright rock objects, but the surrounding paving and approach remain mostly flat; this is not a finished summit model. The sheet shows the clean layout used before Rayquaza leaves, not the later damaged layout. A staged emulator transition from 5F reached the summit and displayed Rayquaza. Inspect the actual awakening and departure, different floor states and camera angles. The existing report of flickering side walls is a **physical 3DS** report; static host images cannot confirm that it is fixed. The clean summit's busiest host chunk is already at 7,938 of 9,344 vertices, so budget-check new geometry carefully. |
| High | Sootopolis and Route 128 | The Origin entrance approach has some modeled pieces, but stairs, crater heights, weather and the legendary confrontation still need in-game review. The pale ring at Route 128's Seafloor entrance exists in the original map artwork, as well as the current static voxel preview; this does not rule out an additional water-animation or weather mismatch in the previously recorded crisis. Compare the whole crisis live, including surfacing and actors, before deciding what needs correction. |
| Medium | Victory Road | The Wally approach bridge `(4,25)`–`(11,26)` and its landing are still flat in the current view. B1F's north span has a first-pass raised model, but eight other spans remain for review and modelling. Preserve the original movement and explicitly test both levels, stairs, Wally's approach and the battle camera; current images do not establish that the underpass works. |
| Medium | Stern's Shipyard | The 1F main machine has a raised model; this is not a missing model. The earlier console report that it looks wrong in 3D, plus thin girders and painted hooks, remains open. On 2F the workshop inside the railing is still a picture on the floor. Inspect the machine in stereo and design the upstairs view before calling the room complete. |

Priority describes visual/story impact for the next modelling pass, not a
verified progression blocker. A normal playtest can still expose useful
problems in these areas, but should not be treated as final cinematic review.

## What was run

- Rendered current-pack host views at the story locations and nearby oblique
  angles. They use the game's scene builder, but omit actors, scripted map
  changes, in-game weather and lighting, connected-map streaming and stereo.
- Compared Route 128's original map artwork to the current static scene
  around the Seafloor entrance. This is a static comparison, not a full GBA
  versus 3DS playback comparison.
- Ran staged emulator checks at the Mt. Chimney ledge, the Mt. Pyre
  exterior-to-summit warp and the Sky Pillar 5F-to-summit warp. These use a
  copied, repositioned save and are not complete story playthroughs. The
  original save was not modified.
- Ran `voxel_engine_view.py check --verbose` on 22 layouts: Mt. Chimney,
  Mt. Pyre exterior and summit, Sootopolis City, Route 128, Cave of Origin
  B1F, both Sky Pillar floor states from 1F through the summit, Victory Road
  1F and B1F, and both Stern's Shipyard floors. All passed the host per-chunk
  and static-model checks; the clean summit had the least chunk headroom.
  This does not test connected-map allocation, visual quality, performance,
  animated states or hardware memory.

No map geometry or game binary was changed during this review. The reviewed
production build and packs have these SHA-256 hashes:

```text
emerald3ds.3dsx  4859583c163d7d6bb4b9f685e3874c6d30c2fc887c8bc5f208ff380868d53fe8
buildings.bin    4c951e92ea66bc657d0eb815f60163dde1be7318a138fcc544361535710eeb50
relief.bin       5a1d9c2db405beae1dcba7e2b9e278fb8de33cfff5c9fdbff8ddaed00ec272cb
```

On New 3DS, review with the 3D slider both up and down and check frame rate,
sprite occlusion, camera moves, water and fog, map transitions, and return of
control. The map status stays open until the relevant console checks pass.
