# Weather Institute exterior

The Route 119 landmark has a first-pass 3D model using the original building
art: two curved glass wings, a front entrance and columns, a roof with two
domes, and smaller roof instruments. The unseen rear and the parts hidden by
the west-side tree are reconstructed from the building's own art. Its roof
uses repeated courses from the original rather than a stretched texture.
The [before-and-after view](images/weather-institute/before-after.png) uses
the same host camera and terrain in both images; magenta beyond the map edge
is the viewer's background.

The original drawing overlaps the map's cliff, trees, sign and walkable
entrance. The model owns only cells containing the building; it keeps the
cliff's relief behind the roof and retains the nearby map artwork as patches.
The building is shifted 24 pixels north of the drawing to clear the
approach. Three shallow, solid steps restore the stripes in the original
entrance artwork. The steps extend into the doorway tile, stopping at the
player's normal grounded anchor, so the approach remains at floor level.
They do not change map collision or the warp. The generator checks the
original cells and artwork before applying its hand-authored mask; changes
to either require review. A [close comparison](images/weather-institute/steps-before-after.png)
shows the old and new steps in the host renderer.

`tests/weather_institute_model_test.py` checks the art guard, walkable cell
clearance, the three tread heights, the original door warp, the sloping cliff
cells, the facade texture and opaque backs of the domes. In an emulator with
the steps installed, the player approached from Route 119, entered, exited,
and entered again. The full-pack host check
passed the Route 119, Route 118 and Fortree chunk budgets. A targeted Route
119 terrace regeneration produced no semantic change in that group. The
model still needs review on 3DS hardware, including stereo and frame rate.

The host previewer now reads the same `VOXEL_RELIEF` and `VOXEL_BUILDINGS`
packs as the scene dump when trial paths are set. Previously the viewer could
draw the correct geometry using textures indexed from the installed pack.
`tests/voxel_preview_asset_overrides_test.py` covers both overrides. The
[previous terrain comparison](images/bridge-review/terrain-comparison.png)
was regenerated with the corrected viewer.
