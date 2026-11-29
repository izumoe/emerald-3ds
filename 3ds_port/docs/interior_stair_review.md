# Stair and sofa follow-up

This follows the [environment prop pass](environment_prop_pass.md). It models
the details left flat in the Oceanic Museum, Mossdeep Space Center and Aqua
Hideout B1F. The [comparison sheet](images/interior-stairs/before-after.png)
shows the same engine viewpoint before and after each change; pink is the
preview background outside the loaded map.

| Place | Work | Checks and remaining review |
|---|---|---|
| Aqua Hideout B1F | Built the side-facing sofa with a seat, back and arms, sampling its original colours and restoring the two original carpet patterns. The two walkable sofa cells lift actors to the seat and arm. | Walked the area with a staged emulator save. Check the scene's story actors and console appearance. Other cargo, water and cave terrain remain separate work. |
| Oceanic Museum 1F/2F | Built an ascending flight on 1F and a shallow recessed descending flight on 2F, each with an enclosed, framed stairwell. | Walked the warp in both directions in an emulator. Recheck Stern's scene, remaining exhibits, and a physical 3DS. |
| Mossdeep Space Center 1F/2F | Built flights across the full three-cell opening, with the walkable warp in the middle and the original side cells still blocked. | Walked the warp in both directions. In a staged Magma story state, the three grunts appeared by the stairs and the refusal branch returned the player downstairs. Check the battles, Steven's scene, other unfinished shell details and a physical 3DS. |

The flights replace only their own flat ground cells; the original game keeps
control of collision, warp events and actor movement. The 2F flights sit just
below the surrounding floor, with signed support heights so sprites follow
the descent. Existing unsigned bridge heights keep their original meaning.
The sofa support is restricted to its two cushion cells and leaves adjacent
floor at its usual height. The Space Center treads end just inside the frame
to keep their light edges from showing through its side at oblique angles.

The emulator saves were copies. The checks do not establish correctness in
all story states, under stereoscopic rendering, or on hardware. Azahar also
continues to crash on exit in this environment, as it did before this pass.

An isolated room comparison found no discrepancies outside the intentionally
redrawn sofa and stairwell areas in Aqua B1F, Museum 1F or either Space Center
floor. Museum 2F still has 374 differing pixels at the previously noted
wall/display overlap. The new pieces passed the texture-density and interior
lint checks; the game-code lookup test covers the openings, signed ramps,
sofa supports and neighboring floor.

The combined pack's engine views had no missing pixels in these rooms. The
GBA-angle comparison reports 18 ground pixels at the reworked top corners of
each museum arch, in addition to the intentional model differences. All five
layouts stayed within the console scene-builder's vertex and static-model
budgets. The tested `buildings.bin` SHA-256 is
`b9f96762c992a1ca1d1577c0da68c622bc9952f7f322d8c09a9164bd6402ef85`.
