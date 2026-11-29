# Muddy slide geometry

The original game has six two-tile muddy slides: two on Route 111 and one
each on Routes 115 and 119, in the Safari Zone southwest, and in Granite
Cave B1F. Route 111 also has an alternate layout after Mirage Tower vanishes.

| Location | Slide tiles | Terrain treatment |
| --- | --- | --- |
| Route 111 | `(29,6)` and `(17,36)` | Keep the upper ledges straight and open both ramps into their lower landings; apply the same correction to the alternate layout. |
| Route 115 | `(28,8)` | Keep the upper cliff straight and ease the ramp into its lower landing near the stairs. |
| Route 119 | `(6,54)` | Keep the upper cliff straight; end the landing transition before the nearby pond. |
| Safari Zone southwest | `(8,2)` | Keep the upper ledge and connected northern edge unchanged. |
| Granite Cave B1F | `(9,9)` | Raise the northern floor two levels, give the slide a matching run, and smooth the adjoining three-level rock. |

The outdoor slides previously had height and depth increasing together:
their endpoints occupied the same world depth, so the surface was vertical.
The correction keeps every existing height and the entire upper ledge in place.
It gives the ramp a three-quarter-tile run by easing a depth offset into its
lower landing, returning to the original ground in the next tile. The shorter
transition avoids deforming Route 119's pond and the next ledge on Route 115.
It is guarded by the slide metatiles and existing height profiles. Collision,
game events, and the original Mach Bike and sliding rules are unchanged.

Granite's layout is separately guarded by its map hash and slide cells in
`assets/voxel/caves/granite_b1_terraces.json`. Its raised floor, ladders,
rocks and variable border share the same height and depth profile. Automated
checks cover all slide locations, the alternate layout, both ends of every
ramp, the Safari connection, ladder support and runtime border joins. Staged
emulator tests show the character slide back on foot and climb with the Mach
Bike in Granite Cave and on Route 111. Console stereoscopic rendering and
performance still need a physical 3DS review.
