# Architecture

Emerald 3DS runs the pokeemerald game code natively on the 3DS's ARM11. The
game keeps its own main loop (`AgbMain`), its GBA register model and its data;
the port supplies what the GBA hardware did, through a small bridge.

```
            game translation units                     native translation units
   (pokeemerald src/, data/ + port bridge files)        (3ds_port/src, libctru)
 ┌──────────────────────────────────────────────┐    ┌──────────────────────────────┐
 │ AgbMain, tasks, sprites, scripts, battles    │    │ main_3ds.c   process, heaps   │
 │   │ GBA registers, VRAM, OAM, palettes (RAM) │───▶│ 3ds_video.c  GPU compositor   │
 │   │ m4a / MP2K mixer (portable float path)   │───▶│ 3ds_audio.c  NDSP queue       │
 │   │ #ifdef PORT_BRIDGE hooks                 │    │ 3ds_input.c  HID, touch       │
 │   ▼                                          │    │ 3ds_data.c   romfs/loose/pak  │
 │ 3ds_assets.c  3ds_map_loader.c               │───▶│ 3ds_log.c    SD log (thread)  │
 │ 3ds_script_loader.c  3ds_compat.c (saves)    │    │ ctr_voxel.c  Citro3D voxel    │
 │ 3ds_bottom_ui.c  voxel/*.c (game side)       │    │ 3ds_bottom_screen.c           │
 └──────────────────────────────────────────────┘    └──────────────────────────────┘
```

## Two kinds of translation unit

- **Game units** (`build/root/**`, `build/bridge/**`, `build/voxel/**`) are the
  decompilation plus the port's bridge files. They compile with
  `-DPORT_BRIDGE -DPLATFORM_3DS -DPORTABLE -DMODERN=1` and see the headers in
  `3ds_port/compat/` (`port_platform.h`, `port_log.h`). They never include
  libctru.
- **Native units** (`build/*.o`) are the backend: libctru, Citro2D/Citro3D,
  threads, files. They compile with `-Werror` and never see game headers.

The boundary is plain C calls declared in `3ds_port/include/`.

Everything builds in **ARM state**: GCC has no Thumb-1 hard-float ABI on
ARMv6K and libctru is hard-float. The places where the game sets bit 0 on
function pointers (callbacks, native script commands) are guarded for
`PLATFORM_3DS`.

## Frame

`AgbMain` runs forever. Every iteration ends in `WaitForVBlank` →
`VBlankIntrWait`, where the backend:

1. runs the VBlank handler (m4a mixes one frame; the frame goes to NDSP;
   with OPTIONS' REAL-TIME PACING the worker mixes on the DSP's clock
   instead, whenever NDSP has fewer than three frames queued, and
   `FrameShown` in `3ds_platform.c` runs a hidden frame when the game has
   fallen a frame behind the display - in the field only: a battle keeps
   its frames as on the GBA, save under its party menu, summary and bag,
   where hidden frames keep real time; the sound engine stays on the DSP's
   clock in a battle too, except a link battle's, so a late frame costs no
   click; without a DSP the clock mode mixes once per frame as before);
2. latches the GBA registers, OAM and palettes and presents: the compositor
   decodes changed tiles into an RGBA5551 atlas and draws BG/OBJ layers with
   the PICA200 at native 400x240 on the top screen; the voxel overworld, when
   active, draws the field in 3D from the live map state;
3. scans HID and touch; the bottom-screen UI draws and turns touches into
   game input.

The logical display stays GBA-sized for game logic; the field of view is
widened (`FIELD_VIEW_*`) and screens staged as one GBA picture (title,
intro, credits, battle, region map, title menu and professor's speech, naming
screen, clock) are composed centred with margins from their own art
(`3ds_port/compat/ctr_gba_*.h`): a still picture carries its edge out and
fades it into black, a scrolling one wraps, and a menu screen carries its
plain or patterned background out to the edges. The intro's leaves scene has
margins of new art instead (`3ds_port/scripts/gen_intro_margins.py`): the
shapes its edge cuts carried on from the edge's own pixels, and grass, bushes,
plants and hills drawn for it. Because it carries those pixels on, the builder
makes it from the player's ROM (`stage/leaves.bin`), as it does the voxel data.

## Memory

The linear heap is 8 MiB (`__ctru_linear_heap_size`): the 1024x1024 tile atlas,
Citro3D command buffers, the voxel staging VBO and one metatile atlas. VRAM is
claimed as fixed arenas at start-up (`voxel_arena.c`) because variable-size
allocation fragmented it. The CPU never writes VRAM on hardware; textures are
filled from linear buffers with `C3D_SyncTextureCopy`.

## Data outside the executable

The 3DSX carries code and engine files only; game data comes from
`CtrData_*` (`3ds_port/src/3ds_data.c`): the RomFS of a development build, loose
files under `sdmc:/3ds/emerald3ds/devdata/`, or `sdmc:/3ds/emerald3ds/emerald3ds.pak`.
How each kind of data reaches the game (INCBIN stubs, map descriptors, bundled
regions, the `.gamedata` section) is described in
[ASSET_PIPELINE.md](ASSET_PIPELINE.md).

## Bottom screen

The bottom screen replaces the START menu (`3ds_bottom_ui.c`,
`3ds_bottom_screen.c`): map, party, bag, trainer card, Pokédex, PokéNav, save
and options. Actions that need the game's own logic (switching a Pokémon,
giving an item, field moves) run the original menu hidden while the top screen
holds its last frame, driven by injected key presses; what that menu shows is
read back and drawn as buttons. The PokéNav is the game's own, run as it is:
its screens are composed as a centred GBA screen and drawn into the 240x240
area left of the column instead of the top screen, laid out for its 240 lines
(the header on the top edge, the help bar on the bottom edge, the rest in the
middle), and a tap on them becomes the buttons they read. The PC's boxes and
the summary opened from them are the game's own screens too, composed the same
way but over the whole bottom screen (the picture 1:1 in the middle, the
boxes' scrolling pattern around it); a tap on them acts in the game directly
(`pokemon_storage_system.c`, `pokemon_summary_screen.c`, under
`PLATFORM_3DS`), without key presses. The bag is the game's own as well
(`item_menu.c`): opened from the field it sits left of the column, opened
from a battle, a shop or the PC it takes the whole screen, its stripes carried
on around it, and taps act on it directly too. So is the Pokédex
(`pokedex.c`), left of the column, the tile behind each of its screens carried
out to its edges. While it is open the top screen shows the device itself
(`3ds_dex_top.c`): the red shell, lens and lights around a screen window
with the Pokémon of the info page, or under the list's cursor, at 2x over
the battle terrain of the place it is met. The game side
(`3ds_dex_top_game.c`, patch 0058's `CtrPokedex_InfoDexNum`) decodes the
front picture and the terrain from the game's own tables into plain buffers;
the native side writes them into its two textures inside the frame, after
`C3D_FrameBegin` has waited for the GPU, and gives the textures back when the
Pokédex closes. In battle the column gives way
to the action and move menus.

## Voxel overworld

`3ds_port/src/voxel/`: the map, camera, atlas and mesh modules are game units
(they read `gMapHeader` and the metatiles); `ctr_voxel.c` owns the Citro3D
objects. Chunks are built in slices across frames, uploads per frame are
capped by the GX queue (32 entries), building textures stream from a worker
thread, and a fixed sun with baked shade and cast sprite shadows grades the
scene (`VOXEL_LIGHTING`); OPTIONS' SHADOW QUALITY HIGH (the New 3DS default)
casts the sun's shadows from a PICA200 shadow map drawn once a frame
instead. Buildings, trees, signposts and drawn terrain relief
are modelled on the host from each map's own art (`3ds_port/scripts/gen_voxel_*.py`)
and read at runtime from `voxel/*.bin`. How to work on them:
[VOXEL_GUIDE.md](VOXEL_GUIDE.md).

Object-event sprites use an experimental visual foot anchor three-quarters of
a tile south from its north edge. The quarter-tile south shift is applied to
their interpolated positions, keeping cameras, shadows, reflections and
relief/deck queries aligned; game movement and collision coordinates do not
change. Short encounter-grass rustle stands the camera-facing artwork patches
at their matching ground patches. Other camera angles, cutscenes, bridges and
sloped terrain still need visual review with this anchor.

With the 3D slider up the world is drawn once per eye, each from a camera
moved half an interocular distance sideways with the asymmetric frustum of a
stereo pair (`Mtx_PerspStereo`); the chunk cache, atlases and billboards are
shared, so the second eye costs its draw calls and fill. The plane of zero
parallax stands just in front of the player; weather is composed on that plane.
Field text is kept in front of bounded near scenery. During field dialogue and
directed camera shots its stereo separation stays small and fixed for the slider setting, and the world
separation is limited as needed to avoid crossing the text plane. This prevents
close camera moves from making the textbox appear to change depth or size.
A New 3DS has the frame for the second
pass; on an Old 3DS the world stays flat unless OPTIONS' 3D WORLD says ON
(`sVoxelStereo` in `src/video/frame.inc`), and 3D DEPTH scales the slider. Both are
extras on the SETTINGS tab's second screen (`3ds_extras.c`).

The optional 3D blur is depth of field. After each voxel eye is drawn, a
second colour surface borrows that eye's depth buffer. Depth-tested blur
passes soften scenery in front of or behind the camera's aim, leaving a
sharp focus range. Three bands on each side build the blur gradually. The
nearest band uses the full-size picture; the two farther bands sample a
quarter-size image prepared once per eye, reusing the bloom surface before
bloom is drawn. If that surface is unavailable, all bands use the full-size
picture. Sampling avoids padding at the screen edges, and UI and weather are
composed afterwards. The depth-of-field surface is allocated only when needed
and released when VRAM is needed for the world. On an overworld allocation
failure, the renderer can release idle menu and layer surfaces and retry once;
it leaves active world and stereo resources alone. If that still fails, the
frame stays sharp and allocation is retried later. When a visible voxel atlas
cannot fit, the flat field temporarily draws its ordinary backgrounds tile by
tile rather than keeping their optional layer textures; the layer cache resumes
when the voxel field returns or the player leaves it. This prevents the 2D
fallback from holding the memory that its own recovery needs. The downsample
and additional target switch need performance checks on hardware.

Authored sunlight shafts in Steven's room, Rusturf Tunnel, Petalburg Woods,
and selected tree-lined clearings on Routes 104 and 119 use small map-local
profiles (`voxel_shaft_profiles.h`). Feathered ribbons are
anchored in the world, prepared once for both eyes and depth-tested against
opaque scenery. Their brightness follows daylight; the woods' shafts are also
suppressed in unsuitable weather. Cave dust uses the existing world-space mote
renderer. These are art-directed approximations, not shadow-traced volumes:
their apparent source and occlusion need review from the supported camera
angles. Small glints drift within the beams, and an area grade slightly
darkens the woods and underground maps; neither effect is a physically
simulated light. In suitable clear or shaded forest weather, the shafts sway
and pulse gently. Outdoor shafts lean with the same eased sun direction as the
dapples and smoothly fade with weather; cave shafts retain their authored
direction. Their sway and glints wrap smoothly after one hour. The added route
profiles reuse the existing 14-shaft buffer and do not apply the woods grade
or canopy texture to an entire route. A nearby world-space origin keeps their
packed vertex coordinates in range even on long or connected maps. Sun dapples
use a broad open-area texture, with a finer
canopy pattern in Petalburg Woods and a smoothly varying, shared-frame breeze.
The day/night grade adds a little warmth to lit surfaces and a cooler contrast
to shade at golden hour, with a daylight-scaled increase to the existing bloom;
rain, fog, ash, sand and crisis drought fade out that extra accent. Clear
outdoor sunsets use a slightly less orange version of the clock's grade;
morning, night, interiors and the game's actual clock are unchanged. Projected
sunlight eases between the clock's 15-minute sun-direction steps around a fixed
world anchor. Geometry shadows still update at those steps to bound rebuilds.
The optional 16 KiB forest texture is allocated after other weather and building
animation resources and falls back to the open pattern on low memory. Only one
pattern is sampled per draw; underwater keeps its separate caustics. Sunny
weather also gets a little more contrast and motion. `voxel_shafts=0` in
settings disables the authored effects and the woods grade; the underground
grade remains active.

In voxel caves, the game's Flash radius drives a feathered darkness mask.
Without Flash, a narrow light points ahead of the player, with a small soft
glow around them. Its edges and rounded far end fade gradually. The flashlight
mask is 1.5 times the previous size; using Flash steadily expands it into a
wider, warmer lantern around the player as the game's radius opens. The facing
eases once per frame and is shared by both stereo eyes. The mask is updated
only when its quantized direction or Flash state changes, reusing two small
textures and the existing overlay; there is no additional full-screen pass.
When this cave light is active, a few slow, depth-tested dust motes drift in
world space and are dimmed by the same mask. Their geometry is built once per
frame and shared by both eyes. The light is a screen-space approximation
rather than a light that casts physical shadows. Game flags,
Flash mechanics and the original 2D cave effect remain unchanged.

The game's weather still chooses the effect and controls its fade. The voxel
renderer interprets that state as world-space rain, ash and sand particles or
depth-tested fog banks, with the original sprites as a fallback when the 3D
effects are unavailable. `voxel_weather_profiles.h` supplies local visual
profiles without changing map scripts. Rusturf's profile softens the distance
haze and vignette and uses low, separately drifting mist at three heights.
Mt. Pyre's fog uses a cool outdoor palette and Cave of Origin uses darker,
low-lying cave mist, only while the game's fog weather is active. The two
lowest slices share one draw, and both eyes use the same animation time.
Rain, sand and ash add a small continuous wind drift to their
existing particle groups. Rain also fades towards a darker neutral overcast
grade and adds short falling drops and expanding ground impacts. These are
generated once per frame into a small, bounded shared buffer, then depth-tested
in each eye. Placement uses known flat terrain and visible water, skipping
slopes and modelled structures; it is a visual approximation rather than
collision with every falling streak. This is layered geometry, not simulated
volumetric fog. The effects' combined cost with stereo and depth of field
still needs physical 3DS performance and visual testing.

The Sootopolis crisis still uses the game's own alternating downpour and
drought. Its downpour now drives the same world-lightning response as a
thunderstorm. Drought supplies a separate warm, hazy grade; its initial
strength follows the game's drought setup and the renderer eases it once per
frame, including as the next weather arrives. Both eyes share that state.
A slow amber film-like light leak reuses the cave vignette's texture and adds
one blended quad per eye after bloom, below the UI. It fades with the screen
and the camera's neutral transition. Downpour can draw twice the previous
rain streak count; normal rain and sand keep their previous counts. If the
larger linear buffer does not fit, weather falls back to its former capacity.
Volcanic ash uses the existing three 3D particle groups with a muted distance
grade. Smaller flakes fade in further from the camera. A bounded sample of
the same GPU flakes leaves short-lived flecks at the terrain where they land;
the renderer skips uncertain, sloped, occupied and water cells. Rain and ash
share the existing ground-effect buffer, and both eyes use the same positions
and animation time. This does not simulate collision for every flake or leave
permanent deposits. No additional render target is needed, and the game's
weather, ash tiles and Soot Sack logic are unchanged.

Route 111's sandstorm uses the same depth-tested weather and drifting banks:
denser streaks when the larger weather buffer fits, a pair of low sand slices,
and an amber distance grade that follows the game's blend. If only the former
buffer fits, sand keeps its original density. Underwater is distinguished
from ordinary fog and uses the game's weaker fog blend for its own blue depth
grade, slowly moving filtered light and sparse banks of sediment. The bubble
weather also draws rising, hollow 3D bubbles and finer drifting particles in
three shared-time layers. Their optional static buffer costs about 46 KiB;
if it cannot be allocated, the original screen-space bubbles remain. The
unused underwater weather variant without bubbles stays bubble-free. Weather
state, fade timing, map scripts and diving gameplay remain game-controlled.

The underwater light can use an optional 16 KiB tileable caustic texture in
the existing dapple pass. Its pattern is blurred at generation time using a
temporary CPU workspace, so the softer light adds no per-frame blur passes;
if either allocation fails, the land dapple texture remains. Open dive routes
also reuse the authored shaft buffer for a few
world-anchored, depth-tested ribbons and glints, shared between eyes and
faded with the game's weather and daylight. Enclosed submerged rooms receive
no procedural shafts. A separate optional 16 KiB grain texture adds one
low-opacity screen quad per eye under the interface; its animation is shared
between eyes and fades with the scene. This is atmospheric texture, not a
refraction simulation, and requires no new render target.

## The camera at a map's edge

The 400x240 screen shows more of a map than the GBA's, and past a map's edge
there is only its border tiled over and over. On the edges chosen map by map
(`sCameraEdgeMaps` in `field_camera.c`; none by default) the camera stops at
that edge and only the player walks on. In front of a map joined to part of
such an edge, and in dark caves, whose circle of light is the middle of the
picture, the camera stays on the player. In 2D (`field_camera.c`) the game's
camera still follows the player, as the scripts expect of it; the
picture, backgrounds and sprites alike, is held back from it by a shift, and
the tilemap's ring follows the picture rather than the camera. A map narrower
than the screen, stopped at both ends, is centred on it. In voxel
(`voxel_camera.c`) the point the camera looks at stops a limited distance short
of the player instead. Both ease to a new place when the edges
change under them, as on a crossing, and the people spawned move with the
view (`3ds_field_view.c`).

## Saves and logs

The 128 KiB flash image is mirrored in RAM and written range by range to
`sdmc:/3ds/emerald3ds/emerald3ds.sav`. The log is off by default; if
`sdmc:/3ds/emerald3ds/debug.txt` exists, it goes to
`sdmc:/3ds/emerald3ds/port.log` (the previous session is kept as
`port-prev.log`) from a background thread, because SD writes on the render
thread cost 50–500 ms on hardware.

## ROM profiles and other games

`builder/emerald3ds_builder/rom.py` keeps verified input identities in
`SUPPORTED_PROFILES`: game, cartridge code, fingerprint, name, region and
original language. The validator's `ROM_PROFILES` fingerprint mapping and
web release metadata use these records. `KNOWN_CODES` also names unsupported
games for error messages; a recognised header alone never enables a build.
`UNSUPPORTED_PROFILES` separately records the verified English Ruby/Sapphire
revisions 0, 1 and 2 from pret/pokeruby's checksum files at
[`5784633`](https://github.com/pret/pokeruby/tree/5784633ce4ef7ade1a7f2d2d0c288e3d5e6cdd7f).
These fingerprints produce a "recognised but not supported" error for ROM
input and release recipes. They never enter the build allowlist, even if passed
explicitly to the validator. The English GBA FireRed/LeafGreen revisions 0 and 1 are also recorded, from
[`pret/pokefirered ce6406d`](https://github.com/pret/pokefirered/tree/ce6406d8c2eaf46d543c8a2606de0c3cb1951982).
Their ROM and recipe errors say the same "not supported", as does regional
FRLG header recognition. Other regions remain header-only recognition.
Web payload publication also rejects an unregistered recipe fingerprint.
Translations can keep one input profile while choosing another output language.

Emerald 3DS is an Emerald-only port: these profiles only exist so the error
names the game the player gave, and a recognised profile never makes another
game buildable.
