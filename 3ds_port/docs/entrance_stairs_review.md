# Entrance and stair review

This is a targeted pass on prominent entrances, not a complete audit of
Hoenn. The [earlier comparison sheet](images/entrance-review/staircase-audit.png)
shows the original map art above the pre-pass engine geometry. Host views do
not show actors or prove that a staircase is walkable; magenta is the
background beyond the edge of the loaded map. The [before-and-after sheet](images/entrance-review/landmarks-before-after.png)
uses the same camera settings for each pair; its target can move as the
terrain height changes.

| Location | Finding | Next work |
|---|---|---|
| Weather Institute, Route 119 | Three shallow physical steps now pick up the original doorway's stair colors. The stairs reach the edge of the player's approach to the unchanged warp; emulator entry and exit work. | Recheck stereo, appearance and entry on 3DS hardware. |
| Lilycove Museum, `(11–12, 6–8)` | The front flight now has individual treads, sloping side rails and a continuous actor-height path. The nearby depth transition blends back into the existing terrace. Entry and exit work in the emulator, including visibility after exiting. | Check the story cameras and the entrance on 3DS hardware. |
| Mossdeep Space Center approach, around `(63–65, 18–22)` | Both flights have treads and a landing; the walkable height and depth follow the slopes between terraces. Both flights and the doorway were walked in both directions in the emulator. | Check appearance and the nearby terrain on 3DS hardware. |
| Slateport Oceanic Museum entrance, `(30–31, 26–27)` | The two steps in the source drawing now have solid treads and risers, with a shallow matching actor-height ramp. The existing building model is named `contest_hall` in the exporter. Emulator entry and exit work at the western doorway. | Check both doorway positions on 3DS hardware. |
| Lilycove Department Store | The store's entrance is modelled; the nearby terrace stairs have the same striped-face appearance. | Review the wider terrace and player height along the stairs before changing it. |
| Rustboro Devon Corporation and Gym | Both entrances have 3D building geometry in the host view. No comparable front staircase is evident in the original art. | Keep their existing geometry; the rest of Rustboro still has recorded faults. |
| Ever Grande Pokémon League and Sootopolis Gym | Their building facades are already modelled in the host view. | Review their surrounding terrain and story cameras separately. |
| Mt. Pyre entrance from Route 122, `(22, 29)` | The formerly flat opening has a recessed rock model. A bounded first-pass height field raises 495 blocked island cells around it, leaving the shore, the entrance approach and water at their original levels. Emulator entry and exit work. | Review the entrance, surf route and full island on hardware; this is not a finished manual terrain pass. |

Other already recorded stair work includes the Elite Four corridors, Mt. Pyre,
Seafloor Cavern and Victory Road. Those involve walkable levels or passages,
so a decorative stair mesh alone would not finish them. See the
[story voxel audit](story_voxel_audit.md) and [bridge review](bridge_terrain_review.md)
for the existing priorities and limitations.

The two larger flights use an authored depth lattice so their terrain has
space to slope instead of collapsing into the old vertical striped face.
The renderer emits four treads per tile around the smooth actor-height
lattice; at most half a riser separates the feet from the tread while moving.
The exported terrain guard checks source tiles, height joins and depth folds.
The Slateport model is checked against its original drawing pixel for pixel.
The complete terrain generation accepts these guarded patches. A trial that
regenerated only the three city layouts produced different Lilycove terrace
heights, so the guard rejected it; use a complete generation or review that
partial solve before changing the authored stairs.

In the headless test environment, Azahar segfaulted when closed after the
walkthroughs. The same shutdown error occurred with an earlier camera build
and its original data pack; the entry and exit checks completed beforehand.
This does not establish the cause or how the build behaves on 3DS hardware.
