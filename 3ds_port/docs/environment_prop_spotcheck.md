# Environment and prop spot-check

This records the targeted review before the subsequent modelling pass, not a
complete map audit. For the current models, test results and remaining work,
see the [environment prop pass](environment_prop_pass.md). The original
[picture sheet](images/prop-spotcheck/prop-spotcheck.png) shows the candidates
as they appeared before that work.

## Candidates identified in the original review

| Priority | Room | What the current host view shows | Work and checks |
|---|---|---|---|
| High | Rustboro Pokémon School | The blackboard and walls stand, but the rows of desks and chairs are flat on the floor from both inspected angles. | Model the desks and seats as separate pieces; check the students, talking positions and navigation before reusing any matching art elsewhere. |
| High | Magma Hideout 3F 2R | Some machines and drills are raised, while other drill artwork and machinery still lie on the ground. | Identify the remaining placements and their source tiles; preserve the existing models, and check the other hideout floors that reuse the same equipment. Review alongside the cave relief and Groudon scene. |
| High | Aqua Hideout B1F | The two overlapping blue pods are split between wall and floor; the large central equipment and neighboring long dark piece also look flat. Other screens, desks and props already have models. | Give the overlapping pods and remaining monitor/equipment art their own pieces. Check each original tile, the surrounding room and story-state interactions rather than raising all its screens. |
| High | Steven's Mossdeep house | The central table and two blue display surfaces look flat. The chair and several cabinets already have depth. This is Steven's house, not his Granite Cave room. | Raise the table and investigate the display surfaces while preserving the paper and the existing chair. Check the visit and character positions. |
| High | Fortree house 1 | The large tree trunk and a cabinet continue from the back wall onto the floor. Three Fortree houses share this layout. | Build an upright trunk/base and correct the cabinet while respecting the room entrance and existing character placements. Inspect the other Fortree house layout separately. |
| Medium | Battle Tent lobby | The C-shaped counters have shallow 3D geometry, but the ticket machine remains painted across the front/top rather than standing on the counter. The layout is shared by the Slateport, Verdanturf and Fallarbor tents. | Give the machine depth without obscuring the counter or attendant; check all three entrances and interactions. Recheck earlier reports of corner blocks and flicker on hardware. |
| Medium | Lilycove Contest Hall | The stage surface and its staircase read as flat despite the modeled edging and trophy. | Investigate a raised stage and physical steps, including performer/player heights and movement. This is a larger change than a decorative prop because the stage is walked on. |
| Medium | Oceanic Museum 2F | The displays, terminals and rear wall have models; the stairwell and portions of the shell remain drawn flat. | Complete the shell and remaining exhibits, then check Stern's encounter, NPC paths and shots from both sides. |
| Medium | Mossdeep Space Center 2F | The upstairs railing and workstations stand, while the stair opening and surrounding shell remain unfinished. | Model the stairwell/shell and recheck the Steven/team battle staging and actor occlusion. |
| Later | Battle Frontier lounge 2 | The red chairs/sofas look flat; the plants and TV have depth. This layout is shared by seven lounges. | Determine which seats are walkable before raising them, and check actor positioning and all shared uses. |

## Checks still needed

- **Weather Institute:** an earlier New 3DS review reported a floating seated
  woman on 1F and a floor shadow incorporated into a wall on 2F. The current
  host view shows raised furniture, but cannot show that actor or establish
  whether either report still reproduces.
- **Hall of Fame:** an earlier console review reported the player reflection
  too low. Recheck with current player positioning; the host view has no actor
  or reflection to verify it.
- **Sky Pillar and department store rooftop:** older console notes report
  flickering side walls and see-through elevator housing respectively. The
  stills in this pass cannot verify intermittent or view-dependent hardware
  faults.
- **Stage and seating changes:** check collision, walking, character anchoring,
  sprite occlusion and the scripted camera from both sides in the actual game.
  A flat walkable drawing should not automatically become a solid obstacle.

## Scope and method

The host engine view uses the packed production models and scene builder. It
does not show actors, some dynamic map states, map connections, actual game
lighting, or stereoscopic output. Magenta is the preview background, including
outside the loaded map; its presence alone does not establish an in-game hole.
No new emulator or physical 3DS review was performed for this spot-check.

Nineteen layouts were sampled: the nine on the picture sheet; Magma Hideout
4F; both Weather Institute floors; the Lilycove department store rooftop;
Petalburg Gym; Hall of Fame; the shared `HOUSE3` layout; Battle Frontier
`LOUNGE2`; Mauville Game Corner; and the Cable Car Station. The school,
Steven's house, Aqua B1F, Magma 3F 2R and Battle Tent were also viewed from
another angle. Other portions of these maps remain unchecked.

The inspected production packs had SHA-256 values:

- `buildings.bin`: `f7262ce605eba32f4d97eab2ebdd1b36dcac54e227d429755dd8f2411149ebaf`
- `relief.bin`: `5a1d9c2db405beae1dcba7e2b9e278fb8de33cfff5c9fdbff8ddaed00ec272cb`

For example, from `build/production`, the school reverse view can be repeated
with:

```sh
python3 3ds_port/scripts/voxel_engine_view.py view \
  LAYOUT_RUSTBORO_CITY_POKEMON_SCHOOL 6,6 /tmp/school.png \
  --pitch 28 --yaw -45 --dist 9 --scale 2
```
