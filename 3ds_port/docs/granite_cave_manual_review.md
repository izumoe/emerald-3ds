# Granite Cave manual terrain pass

The automatic blocked-rock relief is a starting point. The first manual pass
focuses on two connected problems that were visible in the normal camera:

- **1F border:** a one-tile border and six supporting blocked cells close the
  observed back-edge seam. One of those cells carries an existing boulder model;
  the model rises with its support. This does not alter game collision.
- **B1F slide and shelves:** the two-tile muddy slide climbs 32 pixels to the
  northern floor; the rock on that floor reaches 48 pixels. A map-specific
  border follows the terrain's changing height and depth. An inaccessible
  floor tile surrounded by rock is included in the rock profile to smooth
  the distorted junction beside the slide. The three northern ladders and
  two modeled boulders rise with the floor. Map events and collision retain
  their original tile positions.
- **B2F landing:** the small Everstone landing and its original staircase now
  have physical height, with treads on the approach and surrounding rock
  blended into the platform. A follow-up flattened the top, reduced the
  bulging front corners and separated tread and riser texture samples. The
  original tile positions, collision and hidden item event remain in place.
  The raised surface intentionally differs from the flat original projection.

The hand-authored 1F and B2F cells and their expected map and generator inputs
live in `3ds_port/assets/voxel/caves/granite_manual.json`. B1F's guarded slide
and rock levels are in `3ds_port/assets/voxel/caves/granite_b1_terraces.json`.
The cave authoring script
checks the map hash and each old cell before applying them, then emits the
normal `relief_fixes.json` data. Height and depth grids are independent so the
walking surface can rise without shifting the tile's original map position.

## Checks and remaining work

A staged emulator walk reached the B2F landing and collected its Everstone;
the 1F back border and the southern boulder area were also viewed in the
emulator. Automated checks verify the reviewed walkable cells, event location,
shared height and depth edges, and both layouts' runtime mesh budgets. The
saved source data regenerates the exact relief used for the emulator footage.

The back and side views still need art review, especially stretched textures.
This pass handles only one landing; the other flat stairs and ledges across the
cave have not been modelled. Full cave traversal, story cameras, stereo and
performance need checking on a physical 3DS.

## Comparison with Rusturf Tunnel and Victory Road

Granite Cave and Victory Road both use `gTileset_General` and
`gTileset_Cave`. Their original stair metatile `0x204` and rock-face metatile
`0x219` have identical rendered pixels in both maps. Rusturf Tunnel uses
`gTileset_RusturfTunnel` as its secondary tileset: the same numeric IDs refer
to different artwork there. Its authored, repeating wall bands are a useful
shape reference, but its terrain cells cannot simply be copied to Granite.

The first Granite B2F landing added a one-tile rise on top of the generated
rock grids. The original rock-face art was draped over the resulting slopes,
and the front corners appeared stretched and bulbous in host views. The
follow-up caps the raised surface and reshapes those corners and the front
face. Victory Road's separately built bridge shows its own joins and stretched
surrounding rock; it is not a clean reference for every face.

The landing's `0x204` stair has four physical treads. Its earlier texture
mapping repeated each painted stripe on both the tread and riser; it now
samples the light and dark rows separately. A staged emulator walk reached
the platform and collected the Everstone after the revision. The comparison
used unlit host renders at the same camera settings; it is a geometry/art
diagnostic rather than a hardware or final-lighting check.
