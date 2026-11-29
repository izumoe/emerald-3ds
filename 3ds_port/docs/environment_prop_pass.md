# Environment prop pass

This records the modelling and playtest pass over the candidates in the
[earlier spot-check](environment_prop_spotcheck.md). The
[before-and-after sheet](images/environment-prop-pass/before-after.png) uses
the same host-rendered viewpoints for each pair from that first pass. The
[stair and sofa follow-up](interior_stair_review.md) covers the subsequent
modelling of those details. The original views show the packed
world geometry, but omit people, changing event states, stereo and some
lighting. The pink outside the map is the preview background.
The later [Aqua B2F and Weather Institute follow-up](aqua_weather_interior_review.md)
models the remaining B2F cargo and consoles, the pool rim and the Institute chairs.

| Area | Changes | Playtest and remaining work |
|---|---|---|
| Magma Hideout 3F 2R | Added missing drills, housings, tanks and the central machine. Some pieces are reused on other floors. | Walked the room with a staged emulator save. The fullest checked chunk uses 8,088 of 9,344 vertices; check the confrontation, relief and stereo performance on hardware. Lava and stairs remain flat. |
| Aqua Hideout B1F | Raised the overlapping pods, central command table and side-facing sofa, retaining the existing screens and furniture. The sofa uses the original carpet patterns underneath it. | Walked the room with a staged emulator save. Some cargo, water, rock banks and steps are still flat; inspect the story states and hardware. |
| Rustboro School | Gave the individual desks and low, walkable seats depth. | Entered normally, walked among the students and spoke to one in the emulator. Check other positions and the 3DS. |
| Steven's Mossdeep house | Raised the central table and rock displays, with a conditional tabletop for the note and an actor-height support for the Beldum gift. | Checked note states and received Beldum in an isolated emulator save; the ball disappeared afterward. Check Steven's story scene and hardware. |
| Fortree shared house | Raised the tree trunk/base and cabinet in the layout used by three houses. | Entered and spoke to an NPC in the first house in an emulator. Check the other two houses and the small remaining texture discrepancy on the trunk. |
| Battle Tent lobby | Raised the rules board by the counter in the shared layout. | Entered Slateport's tent in an emulator; check the board interaction and the other two tents. An earlier 3DS report of corner blocks and flicker remains open. |
| Lilycove Contest Hall | Raised all three stage surfaces slightly, built shallow steps and lifted the trim, cushions and cases. Actor-height supports carry people on the stage and across its steps. | Entered a populated hall and walked onto one stage in an emulator. Check the other stages, contest event states, actor occlusion and stereo on hardware. The walkable seats remain flat. |
| Oceanic Museum | Added side walls, raised wall displays and physical stairs inside the framed openings on both floors. | Transferred between floors in both directions in an emulator. Check remaining shell and exhibits, the wall/display seam, Stern's encounter and hardware. |
| Mossdeep Space Center | Added physical stairs inside the framed openings on both floors, alongside the earlier workstation and window models. | Transferred between floors in both directions in an emulator. Portions of the shell remain unfinished; check the Steven/Magma scene and hardware. |

The emulator tests used copies of the save. Directly staged hideout saves do
not establish that the story NPCs or their scripted scenes are correct. No
physical 3DS or stereoscopic performance check has been performed for this
pass. The separate Battle Frontier lounge seating remains a later candidate.
Azahar ran these scenes but segfaulted when its window was closed; the same
exit fault also appears in older emulator logs, so it is still an emulator
test-environment issue to investigate rather than evidence about the 3DS.

## Asset checks

The final combined pack was checked using the console scene builder's
per-chunk vertex and static-model budgets for the changed rooms and the
Magma rooms that reuse the modified equipment. The stage and Steven's gift
support heights were exercised against the game's C lookup, including stage
approaches, adjacent floor, and the gift's elevation gate. Both note
metatile states are present in the pack.

The `buildings.bin` reviewed in the first pass had SHA-256
`f505304f6fe20896b19678574d0b02f8805c23cba23948e8adc85847c14a126b`.
The final Contest Hall recording uses this pack; the other emulator clips
were captured during the pass with the same models for their respective
rooms.

The stage's engine comparison has no missing floor or holes outside the
models. Its raised surface intentionally differs from the flat GBA drawing
at the comparison angle. The Fortree trunk and Oceanic Museum wall/display
also have small model-versus-art differences that still need visual review.
The full historical image verification is not clean: the previously raised
Victory Road bridge and Shipyard desk fragments already differed, in addition
to the new stage and the Fortree/Museum differences. This pass does not treat
that command as a full verification success.
