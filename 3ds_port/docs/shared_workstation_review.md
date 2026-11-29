# Shared workstation review

The Devon research desk's monitor was drawn flat on the raised tabletop.
The workstation is now one model with an eight-pixel-high screen above its
eight-pixel-high desk; the keyboard stays on the desk. A separate texture
band fills the tabletop underneath the screen, so there is no second screen
printed behind it. Reused copies clear the original room's floor marks from
both texture bands.

The full asset export places six in Devon Corporation 2F, five in Mossdeep
Space Center, six in Stern's Shipyard, and five in Aqua Hideout B1F/B2F.
The full-pack placement records retain their previous map positions and
ground ownership. Other computer designs, including the larger Aqua Hideout
monitor corner and separate consoles, need their own review.

The [before-and-after sheet](images/workstation-review/workstations-before-after.png)
shows host renders of four rooms. Magenta is the background outside the
loaded map; the host images do not show actors or the game's lighting.
The Devon and Space Center rooms were walked in a 3DS emulator. Seated NPCs,
story staging, stereoscopic output and physical 3DS hardware still need a
check; the game collision was not changed.

The six source desks and their room pass the exact 45-degree drawing proof,
texture-density check and interior lint. Full-pack engine views of all seven
affected layouts have no new ground or hole flags.
The deeper screens add a narrow row of visible model pixels at the original
viewing angle. A comparison with the previous pack found changes only in the
affected screen cells. The seven affected layouts also pass the host chunk
and static-model budget check.

The full `gen_voxel_buildings.py --verify` run is not clean. Its room proof
compares Victory Road B1F's intentionally raised bridge against the flat map
art, and the interior lint reports a flat fragment and two backdrop pixels
on each of three Shipyard 1F desk pieces. The bridge and those three pieces
have unchanged geometry in the previous asset pack; a focused lint run gives
the same six Shipyard findings with and without this workstation change.
The dedicated Victory Road deck and physical-walk tests pass. The Shipyard
fragments and the bridge's whole-room proof remain follow-up work.
