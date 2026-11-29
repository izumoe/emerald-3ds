# Main story camera checklist

Working inventory for Pokémon Emerald's main story, from moving to Littleroot
through the Hall of Fame. A checked story-scene box means its core camera pass
has been scripted and recorded, or its creative prototype was accepted. It is
a progress marker, not final sign-off: alternate approaches, scene branches,
transitions, updated geometry and hardware still need the review listed below.
Unchecked entries may still contain partial scripts or recordings. Area-reveal
boxes separately track a usable arrival sequence, including its trigger.

The later composition refinement is still in progress. Notes in individual
entries identify the opening shots checked in staged takes; a checked story
box alone does not mean every dialogue, reverse angle or departure has had
that refinement. Review remaining shots scene by scene with the textbox shown.

A [script-level direction pass](camera_direction_pass.md) inventories all 50
maps with camera cues, including the reasons for retained and revised shots.
It does not replace staged and hardware review, particularly after the change
to character anchors.

**Environment** is tracked independently of camera work:

- **Captured 3D**: the named scene or location was recorded with the voxel
  renderer; its exact coverage and alternate angles still need review.
- **Assets exist**: model definitions exist for at least some features in the
  area. This does not establish that the specific shot, interior or whole map
  is modelled or complete.
- **Check**: scene-specific 3D coverage has not yet been established here.
  Inspect the actual map and its relevant story state before planning a shot.

Many towns, routes and interiors are only partly modelled; consult the
map-by-map [voxel status](../../docs/VOXEL_STATUS.md) for known coverage and
faults. A flat or partly modelled scene may still support a useful composition.
Record what is missing before assigning art work. Proposed treatments are
ideas, not final direction. Consult the
[camera lookbook](camera_lookbook.md) and [script reference](cutscene_scripts.md).

## Integration and verification

The camera branch and the selected upstream geometry fixes are on the fork's
`main`. Their inclusion does not by itself approve a shot or prove the updated
models in game. Recordings made before the geometry merge describe the earlier
model state and should be revisited where the scenery changed.

- [x] Integrate the camera work and the selected upstream interior and
  underground-border fixes into the fork's `main`. See the
  [upstream PR review](../../docs/UPSTREAM_PR_REVIEW.md) for included and
  deferred work.
- [x] Run the fork's voxel runtime, draft, ground, sign, tree and lighting
  host checks on the integration branch.
- [ ] Complete the full 3DS build and scenery generation/verification after
  the geometry merge. The long-running generator was still in progress at
  the last check; record its final result before treating it as a pass.
- [ ] Recheck affected camera shots with the updated geometry, especially
  the Elite Four rooms, Weather Institute and underground locations. Confirm
  battle returns, dynamic doors, actor visibility and safe orbit paths.
- [ ] Review representative scenes on console, including stereo and the
  player's adjustable camera settings. Emulator captures do not establish
  hardware acceptance.
- [ ] Fix the existing web-builder fixture failure involving missing generated
  region data, then rerun the builder suite. It also reproduces before the
  upstream PR integration.

## Littleroot to Rustboro

First-pass direction approved for now. Checked boxes mark that creative pass;
the modelling, alternate-branch and hardware notes remain open follow-ups.

- [x] **Move to Littleroot and meet Mom** — Player's house / Littleroot. Camera:
  moving-in conversation prototype recorded for Brendan's house; remaining intro
  beats and May's house need review. Environment: Littleroot building **assets
  exist**; Brendan's house **captured 3D**, with exposed room edges. Establish home and the journey's start.
- [x] **Birch's rescue and starter choice** — Route 101 / Birch's lab. Camera:
  Route 101 rescue and lab starter handover prototypes recorded; starter selection
  UI remains original. Environment: rescue and the shown lab setup **captured
  3D**; other views **check**. Give the cry for help, chase
  and first partner choice distinct beats.
- [x] **Oldale Mart employee and Potion** — Oldale Town / Mart exterior.
  Camera: greeting, walk, static Mart reveal and promotion orbit scripted and
  recorded. Environment: shown street and Mart **captured 3D**. Recheck sprite
  facing, quick dialogue advancement and the inventory-full branch.
- [x] **First rival battle and Pokédex** — Route 103 / Birch's lab. Camera:
  Route 103 rival and lab Pokédex exchange prototypes recorded. Environment:
  Route 103 and the shown lab setup **captured 3D**. Hold the player's view
  for the rival's departure; use the shared battle push.
- [x] **Norman, Wally and the catching lesson** — Petalburg Gym / Route 102.
  Camera: introduction, walk and lesson prototype recorded. Environment:
  **captured 3D** for the shown setup. Review all entrance branches and the
  handoff into and out of the tutorial.
- [x] **Devon researcher and Aqua grunt** — Petalburg Woods. Camera: prototype
  recorded, including battle and departures. Environment: **captured 3D**.
  Check both approach paths and the hidden-then-revealed grunt.
- [x] **Roxanne** — Rustboro Gym. Camera: greeting, battle transition and
  rewards prototype recorded. The opening aim was adjusted and its existing
  fade and side change checked in a staged take. Environment: **captured 3D** for the shown
  approach. Review alternate approaches and fade/return.
- [x] **Rusturf rescue** — Rusturf Tunnel. Camera: confrontation, battle
  return, Peeko reunion and departures prototype recorded. A reverse of the
  initial grunt shot passed visibility checks but showed the speaker's back;
  retain the original side and review its framing. Environment:
  **captured 3D**. Review alternate approaches and all exits.
- [x] **Mr. Stone's first meeting** — Devon Corp 3F. Camera: employee escort,
  desk orbit and PokéNav push prototype recorded. The escort opening was
  rechecked in a staged take; the complete meeting remains to be rechecked.
  Environment: **captured 3D**.
  Review the complete meeting and healing fade.
- [x] **Rustboro city introduction** — Rustboro. Camera: multi-shot city
  prototype recorded. Environment: **captured 3D**; building assets exist.
  This is the same prototype tracked in Area reveals below; the checked box
  records its approved creative pass. A first-south-arrival trigger exists;
  test a connected arrival, alternate entrances, revisits and skipping.
  Establishing orbit, static Mart, Gym/Devon and return flyover.

## Dewford, Slateport and Mauville

The core encounters below have staged emulator recordings. Alternate shots,
branches and transitions remain open review work even where a core pass is
checked.

- [x] **Mr. Briney's first voyage** — coast / boat / Dewford. Camera: the
  offer, boarding, boat-follow and scenic dock arrival are scripted and recorded,
  including Norman's call. The offer now settles into a steady, gently angled
  portrait; the voyage and arrival were not recaptured for this change. Tracking crossed a connected-map seam in the staged
  run, and the arrival returned to gameplay. The close actor shot was rejected
  by dock visibility checks; the recorded arrival uses a scenic cut instead.
  Review the no-call and repeat-travel branches, other camera settings, water
  edges, and Dewford building coverage. Boat route and dock **captured 3D**.

- [x] **Steven and the Letter** — Granite Cave, Steven's room. Camera: exchange
  and exit prototype recorded. A revised opening holds on the letter handoff,
  then pushes in for the gift; review its transition into the gift
  and the held departure. Environment: the shown approach was captured with
  the voxel renderer; two rock clusters now have a first model, but the cave
  walls and remaining rocks stay flat. See the
  [story environment audit](story_voxel_audit.md). Model the room and review
  alternate approaches and the return to the cave camera.

- [x] **Brawly** — Dewford Gym. Camera: introduction and battle return recorded.
  A reverse-side opening and its visual light pool were checked in a staged
  take. Review the battle return after the change and alternate darkness states.
  Environment: **captured 3D** for the shown darkness state; check others. Frame
  the introduction and shared battle transition.

- [x] **Captain Stern and the Oceanic Museum** — Slateport harbor / museum.
  Camera: museum confrontation and battle returns recorded. A trial reverse
  of the opening reveals black beyond the room edges, so the existing shot is
  retained pending environment work; harbor and alternate
  states need review. Environment: museum **captured 3D** for the shown setup;
  harbor **check**. Stage the delivery, Aqua confrontation and Archie's
  introduction.

- [x] **Rival on Route 110** — Route 110. Camera: staged encounter and departure
  recorded; the opening now pushes in on a fixed heading toward the battle
  lead-in. Review the other approaches and the return and
  departure after the change. Environment: **captured 3D** for
  the shown approach. Give the meeting and battle a clear two-shot and
  transition.

- [x] **Wally challenges the Gym** — Mauville Gym exterior. Camera: staged
  encounter and departures recorded. A held, reverse-side opening group shot keeps
  Wally, his uncle and the player visible in a staged take; later shots and
  alternate branches still need review. Environment: **assets exist** for some
  Mauville buildings; exact scene **check**. Stage Wally, his uncle and the
  player, including the battle and farewell. Wally's uncle is present here;
  Norman is not part of this scene.

- [x] **Wattson** — Mauville Gym. Camera: first battle and reward recorded;
  the opening aim was adjusted and checked in a staged take. The room edge and
  black beyond it are visible from that angle; alternate approaches and the
  environment need review. Environment: **check** interior and puzzle
  state. Introduce Wattson and the battle.

## Meteor Falls to Fortree

First-pass scripts include battle handoffs and character departures. The
Meteor Falls/Mt. Chimney, Flannery/gift, Weather Institute and Route 119 rival
entries remain open because an important shot is rejected, obscured or needs
recomposition. Checked scenes still need branch and transition review.

- [ ] **Meteor Falls and Mt. Chimney** — Meteor Falls / cable car / Mt. Chimney.
  Camera: Meteor Falls confrontation recorded. Its opening uses the opposite
  side in a staged take, then moves toward Archie as he arrives; review the
  full transition and other branches. A revised Mt. Chimney pass cuts
  between two scenic angles for Maxie, returns to the crater after the battle,
  and cuts to Archie; one staged approach was recorded. A closer, more angled
  pass uses 50–55% scenic distance, 34° pitch and headings up to 50° to either
  side; its scenic views play in the staged approach. The Archie shot targets
  the pair's shared framing above the dialogue box; the staged north approach
  has been reviewed. Mountain seams remain visible and
  the shared battle push and queued actor-focused reveal are rejected by
  visibility checks. The summit uses hand-marked terraces, but the engine mesh
  scan still finds crater holes; the meteorite machine remains flat. Test both approaches,
  rapid dialogue, other camera settings, stereo and hardware; investigate the
  terrain. Cable car still needs direction. Environment: summit **captured 3D**
  for the staged view; **check** other maps and villain-team states.

- [ ] **Flannery and the Go-Goggles** — Lavaridge Gym / town. Camera: first
  battle recorded, but heavy steam obscures the shot; this persists in a staged
  retest. The rival gift completes
  in gameplay view after the terrain check rejects the close camera. Both a
  normal scenic anchor and a closer scenic test were rejected as well; the
  experiments were discarded and the safe fallback remains. Environment:
  **assets exist** for the shared Gym exterior;
  Gym interior and rival scene **check**. Separate the victory from the gift.

- [x] **Norman's Gym battle and Surf** — Petalburg Gym / Wally's house. Camera:
  battle, post-battle exchange and Surf gift recorded. A reverse-side opening
  frames Norman over the player's shoulder and pushes in on a fixed heading.
  The Surf gift holds a steady two-shot. Both openings were checked in staged
  takes; review the post-battle shot separately. Environment: both
  rooms **captured 3D** for the shown setups; review alternate entrances and
  the transition to the house.

- [ ] **Weather Institute takeover** — Route 119 / Weather Institute. Camera:
  administrator and rescue scripted; battle transition and return recorded.
  The administrator's opening pair was reframed and checked in a staged
  emulator take; the rescue pair uses the same revised aim but needs a retest.
  A staged retest after the interior fixes shows a black floor gap beneath the
  player on the battle return and throughout the rescue dialogue. Investigate
  the room's floor geometry before approving the shots. Environment: interior
  **captured 3D** after the geometry merge; the exterior building remains flat.
  **Check** weather and alternate approaches.

- [ ] **Route 119 rival battle** — bridge south of Fortree. Camera: opening
  angle and revised battle return recorded. The opening pair was reframed and
  checked in a staged emulator take; the Scott exchange uses the same revised
  aim but needs a retest. The battle push is rejected by the
  terrain check, and alternate approaches need review. Environment: **captured
  3D** for the shown approach. Keep the player framed as the rival departs.

- [x] **Steven and the unseen obstacle** — Route 120. Camera: encounter
  recorded through the Kecleon reveal, battle return and departure. The opening
  pair's revised framing was checked in a staged emulator take; the post-battle
  exchange uses the same revised aim but needs a retest. Environment:
  **captured 3D** for the shown setup; review alternate approaches and choices.
  The 3D renderer suppresses the bridge shadow to preserve the surprise.

- [x] **Winona** — Fortree Gym. Camera: first battle and reward recorded;
  the opening holds on a two-shot. A trial lateral move was rejected by the
  visibility check; the hold was checked in a staged take. Alternate approaches,
  battle return and puzzle state need review. Environment: **check**
  exterior, interior and puzzle state. Establish her introduction and battle.

## Lilycove to the weather crisis

Lilycove, Mt. Pyre and the twins have staged emulator captures. Several
other encounters have partial scripts but still need major story beats;
checked captures also need branch, model and hardware review.

- [x] **Lilycove rival farewell** — Lilycove Department Store exterior. Camera:
  conversation, battle return and held departure recorded; the opening uses a
  straight push, checked for one staged approach. Review the later beats after this change. Environment:
  **captured 3D** for the shown approach; check alternate interactions.
- [x] **Mt. Pyre and the stolen orbs** — Mt. Pyre summit. Camera: first pass.
  Archie's opening aim was adjusted and checked in a staged take, but heavy fog
  washes out the group. Environment: summit **captured 3D** for one staged approach, with heavy fog;
  check other approaches. The confrontation and explanation are recorded.
- [ ] **Magma Hideout at Mt. Chimney** — hideout / Groudon chamber. Camera:
  first pass for Maxie's opening, the blue-orb activation, Groudon's awakening
  and departure, and the lead-in to the existing battle script. Environment:
  **captured 3D** for one staged approach in the chamber; check other player
  positions and chamber edges. The emulator take uses a forced event and test
  party; check the natural approach, battle return, fast dialogue, stereo and
  physical hardware before calling the sequence complete.
- [ ] **Slateport submarine theft** — city interview and harbor. Camera: first
  pass for the interview, interruption, Archie and the wider escape. The harbor
  take covers one staged approach and Stern's response; check the interview,
  crowd and the other three approaches. Environment: harbor **captured 3D** for
  that approach, but the submarine is the original striped shadow sprite and
  needs art/mapping review. Check the natural transition, stereo and hardware.
- [ ] **Aqua Hideout** — Lilycove hideout / submarine bay. Camera: Matt's battle
  scripted; his post-battle explanation and the submarine escape now have a
  first pass, recorded from a staged post-battle position. Environment: bay
  **captured 3D** for that position; the submarine is a striped shadow sprite.
  Check the natural battle return, other approaches, stereo and hardware.
- [ ] **Mossdeep Space Center** — Space Center. Camera: Steven's initial
  dialogue is scripted; an aftermath experiment is kept outside the shipping
  patch series in `3ds_port/experiments/space-center-camera-unfinished.patch`.
  The staged aftermath
  exposes black space at the room edge and crowded, overlapping actors, so it
  needs reframing and/or geometry work. Environment: **captured 3D with gaps**
  for that staged position; check the exterior and other interior positions.
  Review the attack, Steven's partnership, special multi-battle, natural return,
  other approaches, stereo and hardware.
- [x] **Tate and Liza** — Mossdeep Gym. Camera: group shot and battle return
  recorded for one approach; the one-Pokémon branch keeps the original view.
  The leaders' stage now lifts actors to its surface rather than leaving them
  embedded in its model. Both speaking positions and a walk off and back onto
  the stage were checked in staged emulator takes. The conversation uses a
  straight push at a fixed heading. Environment: shown platform
  **captured 3D**; the original map has black void between islands. Review the
  battle return, other puzzle states and hardware.
- [ ] **Seafloor Cavern** — cavern / Kyogre chamber. Camera: Archie battle
  scripted. A first pass adds close Kyogre views around the original orb
  effect, then frames Archie's report and Maxie's arrival and their departure.
  The post-battle event is staged separately from the battle; check the actual
  battle return, actor placement, fast input, stereo and hardware. In the staged
  take, the original orb effect renders as a large opaque red rectangle over
  the center of the screen. The voxel overlay now uses the original circular
  window and alpha weights; staged emulator takes show the flash blending over
  the world in mono and stereoscopic 3D. Verify on physical hardware.
  Environment: **check** underwater approach and chamber coverage.

- [x] **Route 128 — the crisis breaks out** — sea outside Seafloor Cavern.
  Camera: first pass scripted and recorded through the whole event in an
  isolated emulator setup. Archie reacts to the weather, Maxie confronts him
  and both depart; Steven arrives, explains the danger and leaves. The original
  story actions and field effects are preserved, and the camera return completed
  in the staged take. **Environment:** the recorded ocean has a conspicuous
  patch of different-looking water around the actors. A later static comparison
  found the pale ring around the Seafloor entrance in the original map art;
  this does not rule out an additional animation or weather mismatch during
  the event. See the [geometry review](story_geometry_playtest_review.md).
  Test actual surfacing, sprite and board state, rapid advance, field effects,
  control return, stereo and physical hardware.

## Sootopolis and the League

Juan, Victory Road Wally, all four Elite Four introductions and the Champion
sequence have staged emulator captures. The Elite Four entry remains open for
room geometry, battle returns, branches and hardware review; the legendary
sequences still need direction.

- [ ] **Weather crisis and Sootopolis confrontation** — routes / Sootopolis.
  Camera: Steven's escort scripted. A first pass frames Groudon and Kyogre
  together during their overworld exchange with a slow push, then returns the camera before
  the original pan back. Both dive-side and Pokémon Center-side event bodies
  were invoked in staged emulator tests; the push was checked on the dive-side
  invocation. A staged save now reaches the Pokémon Center-side event through
  the actual exit and captures the original animation and weather cycle.
  The underwater arrival, skip and hardware still need end-to-end review.
  Environment: **assets exist** for some Sootopolis buildings;
  weather effects, legendary actors and exact viewpoints **check**. Establish
  the abnormal weather, Groudon and Kyogre, then Wallace and Steven.
- [ ] **Cave of Origin and Sky Pillar** — Cave of Origin / Sky Pillar summit.
  Camera: Cave of Origin Wallace now has a lower dialogue shot, dolly zoom, focus cues and a staged correct-answer return. A separately staged walk through the normal cave entrance reached Wallace and recorded the opening dialogue with fog; the full conversation, alternate answers and stereo still need playtesting. Sky Pillar Wallace dialogue scripted; original
  shake and camera effects retained. Environment: **check** both interiors
  and summit. The underground-border fix is merged but needs visual review
  on the affected Sky Pillar floors. A staged summit take adds a low approach
  and push as Rayquaza stirs, then returns after its takeoff. Verify the actual
  summit trigger, climb, sprite visibility, stereo and hardware.
- [ ] **Rayquaza and the aftermath** — Sootopolis. The original Rayquaza animation is retained. Environment:
  **check** crisis and restored-weather states. Give the descent, confrontation,
  departure and leaders' reactions room to read. A staged post-animation scenic
  shot at the Rayquaza position showed empty water despite passing the camera
  guard; it was discarded. Investigate actor visibility and staging before
  replacing the original camera. Archie and Maxie now have player-triggered
  conversation shots for their crisis reactions and their post-Rayquaza dialogue;
  both orders retain the shared departure. First-visit aftermath conversations
  have staged takes. A staged Maxie-second interaction returned the camera and
  showed both leaders gone; verify the Archie-second branch, crisis-state
  versions, facing choices, rapid advance and actual gameplay on hardware.
  A first pass frames Groudon and Kyogre before the original Rayquaza animation;
  both entrance event bodies were staged, with a full dive-side animation take.
  A separately staged Pokémon Center exit now also triggers the real Rayquaza
  event through its return to clear weather. Wallace's Waterfall thanks has a
  staged camera pass. Test the connected event flow, all approaches, the gift,
  stereo and hardware.
- [x] **Juan** — Sootopolis Gym. Camera: introduction, battle return and reward
  recorded for one approach. Environment: **captured 3D** for the shown setup;
  review the puzzle state and alternate approaches.
- [x] **Wally's last challenge** — Victory Road. Camera: entrance challenge
  and battle return recorded with the side angle. Environment:
  **captured 3D** for the shown approach; check the other approach and flags.
- [ ] **Pokémon League and Elite Four** — Ever Grande / League rooms. Camera:
  dialogue and battle-return scripts for all four; staged captures exist for
  Sidney, Phoebe, Glacia and Drake. The captures do not establish full coverage
  of every return and branch.
  Environment: Sidney's room **captured 3D** before the geometry merge;
  assets exist for all four rooms and their wall, lintel and dynamic-door
  fixes need fresh visual review. Check the exterior, each door and light
  state, and the other rooms. Use individual framing for each introduction.
- [x] **Champion Wallace and Hall of Fame** — Champion room / Hall of Fame.
  Camera: Wallace battle, Champion procession and Hall of Fame recorded for
  one staged run, including return to the original recording effect.
  Environment: both rooms **captured 3D** for the shown setup; check credits
  and alternate party and rival states.
  Give the Champion entrance, victory and final procession a full sequence.
- [ ] **Return home after the credits** — Littleroot / house. Camera: plan.
  Environment: Littleroot building **assets exist**; interior **check**.
  Review whether a quiet closing view serves the existing scene.

## Area reveals

These are separate from character scenes: a reveal introduces a place and
returns the camera to the player. Most triggers and shots below are proposals;
implemented prototypes are identified in their entries. Prefer a first meaningful arrival, a skippable
sequence and a clear return to the player's position. Check alternate entrances,
revisits, story flags, saves and map transitions before choosing the trigger.
Do not play a reveal over an existing event without coordinating ownership.

Checked boxes here mark an implemented first-pass reveal with a recorded
prototype, not final sign-off. The testing and environment notes under each
entry remain open until verified, including on real hardware.

Littleroot is intentionally omitted from the area-reveal plan: a separate
opening cinematic may be too much. The existing moving-in story scene remains
tracked above; reconsider a dedicated reveal only if the direction changes.
- [x] **Petalburg — the first Gym.** First eastern-arrival prototype implemented:
  the Mart moves gently, the Gym holds, then the camera pulls back across town.
  A staged first-visit emulator warp showed the 3D buildings and completed the
  camera return; connected arrival, existing Wally scenes, alternate entrances,
  revisits, skip and hardware remain to be tested. A different first entrance
  consumes the existing visited flag without playing the reveal.
- [x] **Petalburg Woods — entering the forest.** A first southern-entry
  prototype moves through the tree-lined paths and returns to the player. Its
  staged camera path completed. Check connected entry, other approaches, the
  researcher encounter, revisits, skip, mapping and hardware.
- [x] **Rustboro — city and Devon.** Trigger: first southern arrival implemented.
  Shot: descending orbit, static Mart, Gym to Devon, then a flyover to the
  player. Environment: **captured 3D** for the existing prototype; other
  approaches **check**. The existing city-introduction entry above tracks this
  same prototype; do not implement a second competing trigger. Connected-map
  arrival, alternate entrances, revisits and skipping still need testing.
- [x] **Dewford — arrival by sea.** A first-pass addition to Briney's existing
  letter-delivery landing scene holds a town-and-dock view after his dialogue,
  then returns to the player. The camera portion was staged in isolation; the
  complete boat journey, dialogue, skip, revisits and hardware still need
  testing. The reveal is limited to the undelivered-letter branch and may play
  on a return trip in an older save that has not yet delivered the letter.
- [x] **Granite Cave — the descent.** A first-entrance prototype holds on the
  upper cave and ladder before returning to the player.
  Environment: Steven's room was captured with the voxel renderer and has two
  modelled rock clusters; its walls and remaining rocks are flat. The entrance
  and other floors also need modelling and review, including darkness states.
  Avoid revealing areas through walls or spoiling navigation. A proposed move
  failed clearance, so the first pass holds instead. Test the real entrance,
  darkness, revisits, skip, story variants and hardware.
- [x] **Slateport — the harbor.** First southern city-arrival prototype
  implemented: the shipyard moves gently, the museum holds, then a pullback
  reveals the harbor before returning to the player. A staged first-visit warp
  showed the existing 3D shipyard and museum and completed the camera return.
  This is after the beach approach, not a Briney boat-arrival sequence. Check
  connected arrival, crowds and story-dependent ships, Scott's event, alternate
  entrances, revisits, skip and hardware. A different first entrance consumes
  the existing visited flag without playing the reveal.
- [x] **Mauville — crossroads and Gym.** A first southern-arrival prototype is
  implemented: gentle moving views of the Mart and Pokémon Center lead to a
  Gym hold, then a continuous pullback toward the crossroads and return to the
  player. The first-visit guard and full
  camera return were exercised in a staged emulator warp; B skip initiated a
  return in an earlier version, but control after skipping needs a direct check.
  The recorded views use existing 3D assets. Test a connected arrival, alternate entrances, revisits, competing
  events and real hardware before considering this complete. A first visit from
  another entrance consumes the existing visited flag and does not play it.
- [x] **Meteor Falls — waterfall and cave.** A first Route 114 entrance
  prototype shows the waterfall, cuts wider toward the bridge, and returns to
  the player before the Magma/Aqua encounter. Staged emulator warp and camera
  return passed; the wider view exposes the cave's flat upper edge. Test the
  real entrance, skip, revisits, other entrances, story variants and hardware.
- [x] **Mt. Chimney — ascent and summit.** A first station-exit prototype
  introduces the crater and opposing teams before returning to the player.
  Staged emulator warp from outside the station and camera return passed. Test
  the actual cable-car exit, post-story state, skip, revisits and hardware.
- [x] **Lavaridge — mountain town.** A first eastern-arrival prototype moves
  past the Mart and holds on the hot springs before returning to the player.
  Its staged first-visit warp and return passed the emulator visibility check.
  Close Gym angles and an additional pullback failed clearance and are not
  enabled. Check a connected arrival, the rival event, alternate approaches,
  revisits, skip and hardware; a different first entrance consumes the visited
  flag without playing the reveal.
- [x] **Fortree — city in the trees.** A first western-arrival prototype moves
  past the Center and treehouse walkways, then returns to the player. Staged
  camera paths completed; the close treehouse composition and bridge mapping
  need improvement. Test the connected arrival, story state, skip and hardware.
- [x] **Lilycove — city and coastline.** A first western-arrival prototype
  holds on the museum, moves past the Department Store and returns to the player.
  The staged camera paths completed. A prominent green patch in front of the
  museum is a mapping follow-up; a distinct shoreline or harbor shot remains
  desirable. Test connected arrival, the rival encounter, skip and hardware.
- [x] **Mt. Pyre — mountain of memorials.** A first lower-exterior prototype
  moves up the mountainside and returns to the player without previewing the
  summit encounter. Its staged camera path completed; terrain mapping remains
  rough. Check the real entry, fog, story state, revisits, skip and hardware.
  A distinct reveal from the water remains a possible future shot.
- [x] **Mossdeep — island and Space Center.** A prototype attached to the
  existing first-landing event opens on the Space Center, sweeps to the Gym,
  then cuts to the Mart and pulls out to an island-wide view before returning to
  the player. Its scripted event and camera path were staged in the emulator;
  the original visited-flag commands follow the reveal. Test a real arrival,
  alternate landings, story state, skip and hardware performance; the wide view
  also needs review of the green geometry near the Space Center and the roof
  that enters the foreground near the Mart.
- [x] **Seafloor Cavern — submerged entrance.** A first surface-entrance
  prototype holds two views of the pool and chamber before returning to the
  player. The staged camera path completed; terrain and water mapping remain
  work to review. Test a real dive/surface arrival, the grunt, story variants,
  skip, revisits and hardware. The underwater approach needs separate review.
- [x] **Sootopolis — crater city.** A normal-weather first-visit prototype
  begins at the Gym and pulls back over the city and crater walls. A staged
  emulator warp completed the camera path and return. The normal reveal is
  guarded against the legendary-crisis and Sky Pillar story states; those
  arrivals need their own treatment. Check actual underwater and airborne
  arrivals, weather variants, skip, revisits and hardware. An arrival that
  does not match the guard consumes the existing visited flag without the reveal.
- [ ] **Sky Pillar — tower and summit.** Trigger: first approach to the tower;
  consider a separate summit shot before Rayquaza's awakening. Shot: reveal
  the tower from the sea, then reserve the summit's focus for the story.
  Environment: floor assets exist; the merged underground-border fix needs
  visual review. **Check** tower exterior, sea, upper floors and summit. An
  isolated outside-camera trial was rejected by the visibility guard. A later
  high-target experiment could frame the base but still cropped the tower; it
  temporarily exceeded the normal target-height range and is not enabled.
  A workable full-tower reveal needs further camera and exterior mapping work.
- [x] **Ever Grande — waterfall and Pokémon League.** Trigger: first arrival at
  a viewpoint that can show the approach; consider a second reveal at the League
  entrance after Victory Road. A first-pass League reveal is implemented at the
  upper Victory Road exit: a held facade pulls back over the gardens, then
  returns to the player. It was staged in the emulator; its wider view still
  crops the top of the facade, and hardware and the actual exit need testing.
  A separate first-landing prototype shows the waterfall and upper pool. Its
  landing event and camera path were staged; the waterfall's flat mapping and
  actual surf arrival still need review. Treat the two arrivals separately.
- [x] **Victory Road — final approach.** A first southern-entrance prototype
  shows the bridge and cavern without framing Wally's later entrance. The
  staged camera path completed; terrain and lighting remain mapping follow-ups.
  Test the actual entrance, Wally's event, skip, revisits and hardware.

For every reveal, record the exact maps and approach, one-time flag or replay
policy, story-state variants, skip behavior, shot path, model/flat coverage,
streaming and map-edge findings, and how gameplay control is restored. A
missing model is an environment task; a shot that exposes a flat background
may instead be composed differently. Evaluate scope and art needs after scouting.

Port-only first-visit reservations: `FLAG_UNUSED_0x020` is used for the Meteor
Falls Route 114 reveal, `FLAG_UNUSED_0x021` for the Mt. Chimney station-exit
reveal, `FLAG_UNUSED_0x022` for the League approach, `FLAG_UNUSED_0x023` for
the Dewford letter-delivery landing, `FLAG_UNUSED_0x024` for Granite Cave,
`FLAG_UNUSED_0x025` for the southern woods, `FLAG_UNUSED_0x026` for Mt. Pyre,
`FLAG_UNUSED_0x027` for Seafloor Cavern and `FLAG_UNUSED_0x028` for Victory Road.
They are set before their skippable
sequences; the original story flags remain separate. The Dewford exception for
older saves is noted above.

## Before final sign-off

A checked first-pass box is not final sign-off. Record the exact map and story state, what is modelled or flat, missing assets,
proposed framing, relevant script branches, and a recording or review reference.
Check actor visibility, rapid dialogue input, exits, battle/fade transitions,
return to gameplay, and alternate approach directions. Verify on real hardware
and stereo separately from emulator captures. Keep story actions, rewards and
flags intact. Track optional content and the postgame in a separate inventory.
