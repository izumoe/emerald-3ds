# Weather and atmosphere passes

Work through these in pairs and review each pair before starting the next.
"First pass" means implemented for review, not verified throughout the game
or on physical hardware.

- [ ] **Sootopolis weather crisis** — first pass: heavier downpour, corrected
  downpour lightning, a separate drought grade and an animated edge light leak.
  Staged saves now exercise the actual Pokémon Center entrance event, the
  alternating weather, and a separate Rayquaza entrance through the weather
  clearing. Review the underwater entrance, continuous story progression,
  stereo and the extra rain's performance on hardware.
- [ ] **Volcanic ash** — first pass: smaller 3D flakes kept away from the
  lens, a smoky distance grade and brief terrain contacts for a sample of the
  flakes. The Route 113 preview was accepted; review Mt. Chimney, original
  ash and Soot Sack behavior, and stereo on hardware.
- [ ] **Route 111 sandstorm** — first pass: stronger low blowing sand,
  denser streaks and a deeper amber distance grade. A staged emulator preview
  was accepted; review visibility, map crossings, and the New 3DS with stereo
  and depth of field.
- [ ] **Underwater** — blue distance lighting, moving caustics, open-water
  light shafts, subtle drifting screen grain, rising 3D bubbles and sediment.
  The initial pass was approved with a request for softer caustics; the
  revised texture is preblurred and retains some contrast. Staged Route 124
  and enclosed-ship previews and a stereo message smoke check exist; check
  transitions, diving and surfacing, fallback sprites and hardware performance.
- [x] **Mt. Pyre summit fog preview** — the revised staged walk is approved
  for now: its banks are spaced further apart and follow changes in the
  player's elevation independently and gradually. Cinematic camera changes
  do not pull them upwards. Actual story scenes, the triggered exterior fog,
  map crossings and stereo on hardware still need checking.
- [ ] **Cave of Origin fog** — first pass: darker, low-lying mist using the
  game's weather trigger and fade. In a staged emulator save, walking through
  the actual entrance loaded the normal fog and Wallace; the opening dialogue
  and scripted camera movements were recorded. Awaiting visual review; the
  rest of the story scene and stereo on hardware still need checking.
- [ ] **Sun and forest atmosphere** — an approved preview gives open areas broader
  sunlight patterns, Petalburg Woods a finer optional canopy pattern, and both
  a slowly varying breeze. The existing shafts continue to sway and pulse.
  The 16 KiB forest texture falls back to the open pattern if memory is tight;
  each eye still uses one pattern sample. The next review pass warms lit
  surfaces at golden hour, gives daylight highlights a little more existing
  bloom, and eases the pattern through changes in sun direction without
  moving it with the camera. A follow-up softens the orange cast in clear
  outdoor evenings; review the revised woods and Route 101 previews. Weather
  transitions and stereo with depth of field still need hardware checks.
- [ ] **Outdoor sunbeams** — first pass: Petalburg Woods and the new Route 104
  and Route 119 placements follow the eased outdoor sun direction and fade
  with the game's weather; the cave shafts retain their authored angle. The
  two route placements were checked against walkable ground and nearby trees.
  Review the staged captures, full-route coverage, the Route 119 rain cycle,
  connected-map crossings, and hardware stereo with depth of field. During
  the staged rain transition the depth-of-field surface initially could not
  be allocated in fragmented VRAM; it recovered on retry. The allocator now
  retries once after releasing unused menu surfaces, without taking visible
  world or stereo resources. The same staged emulator transition reproduced
  the fragmentation and allocated successfully on that immediate retry. A
  stereo emulator run also exposed a separate atlas shortage that kept the
  field flat; temporarily drawing its 2D layers directly freed room for the
  voxel field to return. A staged stereo walk then reached the rain transition
  with depth of field active. Review crossings and New 3DS hardware.
- [ ] **Cave Flash light** — first pass: without Flash, a narrow, soft-edged
  beam with a gradual, rounded end leads the player's facing. The 1.5-times
  larger mask preview was approved for now; Flash opens it into a broader,
  warm lantern. The game's animated radius drives the change, and a staged
  Granite Cave emulator save was used to activate the real Flash field move,
  including with the new dust active. The light reveals a few slow world-space
  dust motes; a staged Victory Road walk covers the B1F bridge. Check other
  caves and transitions, different camera angles, and New 3DS performance
  with stereo and depth of field.

For every pass, check the original weather fade and scene timing, map
crossings, 2D fallback, and the New 3DS with stereo and depth of field. The
Rusturf fog and rain impacts have emulator previews; their combined hardware
performance still needs a console check.
