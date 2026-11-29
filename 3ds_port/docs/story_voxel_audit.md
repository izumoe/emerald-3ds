# Story environment voxel audit

Use this alongside the [story camera checklist](story_camera_checklist.md)
and the map-by-map [voxel status](../../docs/VOXEL_STATUS.md). A camera
recorded with the voxel renderer is not evidence that its environment is
modelled: an unmodelled wall or object can still be drawn flat. The status
document is itself under review; these entries are a triage of its existing
evidence, not a completed visual inspection of every map.

The status inventory scores 656 building and terrain items; 78 are marked
reviewed on a console. The remaining items range from unstarted to modelled
with known faults. Shared layouts and connected map seams need to be checked
as a group. Do not treat a checked camera scene as geometry sign-off.

The [programmatic mesh inventory](mesh_inventory.md) compares the status rows
with the locally generated building and relief binaries. It flags partial
coverage and mismatches for inspection; a placement count does not establish
that a room or particular prop is complete.

The [environment prop pass](environment_prop_pass.md) follows up the
[spot-check](environment_prop_spotcheck.md) with new models, emulator checks
and remaining work. It does not replace the console review below.

The [pre-playtest story geometry review](story_geometry_playtest_review.md)
adds current-pack views of Mt. Chimney, Mt. Pyre, the weather-crisis areas,
Sky Pillar, Victory Road and Stern's Shipyard, plus staged transition checks.
Its Route 128 comparison shows that the pale ring at Seafloor's entrance is
present in the original map art. The subsequent
[repair pass](story_geometry_repair_pass.md) covers those maps and records
the changes, staged scene checks and remaining verification limits.

## Main-story environment priorities

| Story area | Known state | Work before approving wider shots |
|---|---|---|
| Petalburg Woods | The local data has six reused fence placements at the entrances and 28 relief cells; generic trees and signs also render in the host view. | Inspect the story encounter path, canopy, other borders and remaining flat features in-game. |
| Granite Cave, including Steven | Steven's room has first-pass stepped walls and shelves, an upright entrance and two rock-cluster models. The approach floors have 41 rock-cluster models, generated rock relief and three-dimensional ladder tiles. B1F's muddy slide now joins the raised northern floor to the lower cave, with a third rock level and a repaired corner beside the slide. A manual 1F border repair and a revised B2F landing and four-step staircase have staged emulator checks, including the landing's original hidden Everstone. | Inspect ladder placement, wall and landing side textures and borders; model the other flat ledges and stairs; check traversal, Steven's conversation and stereo on hardware. |
| Rusturf Tunnel | Three existing stair drawings have physical treads; the surrounding rock faces and border use the same slope. All 39 static yellow and gray rock-cluster tiles have first-pass models; the Rock Smash events remain separate. | Check the rescue scene, surrounding rock, camera angles and stereo on hardware. |
| Oceanic Museum | Both floors have freestanding displays, back and side walls and physical flights inside framed stairwells; 1F has reception counters and 2F has terminals, ship exhibits and raised wall cases. Both stair warps were crossed in an emulator. | Check the remaining shell and displays, the Stern confrontation, battle transition and NPC paths in-game and on hardware. Stern starts immediately north of the ship display, so check both conversation angles. |
| Meteor Falls | The first story room retains reported height and texture faults. A separate first-pass blocked-rock relief now covers 1F 2R, both B1F rooms and Steven's Cave; water and stairs remain flat. | Repair the story approach and waterfall; inspect the new relief, adjacent rooms, transitions and the Steven encounter in-game. |
| Mt. Chimney | Station and meteorite machine have models. Guarded rock backings close the sampled central crater openings, and a revised border removes streaks in the sampled view. | Refine stretched cliff faces; check the full crater, machine interaction, story cameras and hardware. |
| Weather Institute | The exterior has a first-pass 3D model with physical entrance steps. Both floors now have complete walkable office chairs with actor-height supports; 2F's partition side no longer samples the floor-shadow grid. A staged takeover, chair walk and both stair transitions were viewed in an emulator. | Recheck the reported floating character, the full takeover and camera paths, wall appearance, exterior steps, neighboring terrain and stereo on hardware. |
| Mt. Pyre | The Route 122 entrance has a recessed rock model and bounded first-pass relief. All six indoor floors have first-pass grave models and wall runs. The exterior has physical levels and 39 stair cells. At the summit, the central stair materials, altar and individual markers have been revised and one eastern terrace join repaired. The summit geometry and revised fog preview were accepted for now. An earlier staged walk reached Archie's departure and the Emblem handoff. | Some summit terrace slopes and cliffs remain rough and can be revisited later. Review the Route 122 entrance, shore and Surf, graves and passages, the full summit staging and exterior fog; check New 3DS stereo performance. |
| Magma Hideout | The 3F 2R machine room now has raised drills, housings, tanks and its central console; matching drills also appear on 2F 3R. All eight rooms have first-pass blocked rock. Lava and stairs remain flat, and sampled terrain has deformation flags. | Inspect and correct rock shapes and the Groudon chamber; recheck reused machines, actors, camera paths and hardware performance. |
| Aqua Hideout | Partitions and equipment include the B1F blue pods, command table and sofa; five shared workstations have raised screens. B2F now has the previously flat short cargo, two small consoles and a low textured pool lip over the original animated water. One nearby teleporter was crossed both ways in a staged emulator save. A first pass raises some entrance rock. | Finish other floors' cargo, pool banks and steps; check Matt, the submarine's movement, camera paths, warp states and hardware. |
| Mossdeep Space Center | Reused desks and stools include five workstations with raised screens, joined by first-pass rear window walls, the upstairs railing and physical stairs in both framed openings. Both stair warps and the grunts' refusal/exit branch were checked in an emulator with a staged story save. | Complete the remaining shell; check the Steven and team battles and hardware. |
| Seafloor Cavern | Entrance and all nine rooms have first-pass blocked-rock relief, preserving water, current tiles and walkable ground. The Kyogre chamber scan flags deformed surfaces; stairs, some rock and the underwater approach remain flat. | Inspect and hand-correct the cave terrain; test currents, boulders, transitions and the Kyogre/Archie staging in-game and on hardware. |
| Sootopolis and Route 128 | A staged Sootopolis entry played the Groudon and Kyogre confrontation. Matching staged Route 128 scenes in the original and port show the pale water ring during rain. | Review the natural crisis transition, water animation, legendary actors and crater on hardware. |
| Cave of Origin | Entrance, 1F and B1F have first-pass relief on blocked walls. B1F's small rocks and crystal-bearing tiles rise with that terrain; crystals are not separate objects. A staged ladder-to-Wallace walk and conversation returned control, and the two inner floors have a revised rock border. | Inspect lighting, ladders, boundaries and performance on hardware; refine the crystals. |
| Sky Pillar | Both summit states have raised paving and stairs; a staged 5F-to-summit walk played Rayquaza's awakening and departure. Floors have models with reported physical-console side-wall flicker. | Investigate the flicker and check awakening, floor states and the summit's rendering budget on hardware. |
| Victory Road | All five 1F spans, two B1F spans and two B2F spans have physical decks and stair approaches. Runtime tests cover both levels; an emulator walk crossed and went beneath the entrance bridge. | Check every crossing, Wally's encounter, the League approach, terrain and performance in-game and on hardware. |
| Stern's Shipyard | The 1F machine and hooks are raised; 2F's lower workshop now has dimensional machinery and girders. Shared desks retain the placements used by other rooms. | Inspect the machine, hooks and workshop in stereo on hardware. |

Also review the remaining Gym, city, League and area-reveal locations against
their individual rows in the status inventory. A row can move to reviewed only
after checking the actual game on a console, including entrances, actor
occlusion, collision, stereo, story states and the camera paths used there.
