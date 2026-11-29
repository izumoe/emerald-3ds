# Story camera validation

The checks below use staged Azahar emulator scenes, the current 3DS script and
renderer, 40° gameplay pitch, stereo off and blur at 100% unless noted.
Staging places actors near the interaction; it does not replace a playthrough
from the preceding map. The recordings are silent. Hardware, stereo, other
camera settings and all unlisted scenes and branches remain unverified.

| Scene | What was exercised | Result and remaining work |
| --- | --- | --- |
| Sidney | Introduction through battle transition, including rapid A presses | Both shots accepted; both actors visible. Rapid input retargeted the unfinished push and reached battle. Post-battle return not exercised. |
| Phoebe | Introduction through battle transition | Both shots accepted, including retarget during movement. Post-battle return not exercised. |
| Champion Wallace | Introduction through the new challenge angle | Moves accepted and actors visible; black beyond the floor is exposed. The capture does not verify the whole battle and return. |
| Norman | Automated placement and trigger attempt | The intended script did not start; this is an inconclusive staging attempt, not a pass or a gameplay failure. |
| Drake | Introduction through battle transition | Both shots accepted and actors visible in the corrected staging. Post-battle return not exercised. |
| Victory Road Wally | Entrance and introduction through battle transition | Both shots accepted with visible actors. The saved approach-selector restoration is checked by script; the post-battle return and other approach are not exercised. |
| Wattson | Introduction through battle transition; retested alternate side | The original extra move was rejected by wall occlusion. The revised opposite-side move is accepted and makes Wattson visible, but black beyond the room boundary remains visible; this is not a complete visual fix. Test other approaches, battle return and hardware. |
| Juan | Introduction and revised move | The actors remain visible and the move is accepted, but black beyond the wall is visible. The recording ends before the battle. Review the environment and battle return. |
| Flannery | Introduction through battle transition, then a blur-off comparison | Both moves accepted, but the room is washed out at blur 100% and blur 0%. Cause not established; inspect the lighting, atmosphere and original effects before claiming a fix. Battle return remains untested. |
| Route 103 rivals | Both player-gender versions of the rival dialogue through battle, staged separately | Both versions accepted the moves and reached battle; the speaking rival remained readable. Other approaches and post-battle paths remain to check. |
| Route 120 Steven | Greeting, yes branch through Devon Scope text; separate no branch through camera return | Both moves accepted; decline displays the expected response and returns the camera. The yes recording does not complete the Kecleon reveal/battle or post-battle gift. |

## Invariants checked in code

The story-dialogue test compares exact message content, original non-camera
commands, GBA preprocessing and relevant scratch-variable restoration. The
leader and wait tests cover the rematch gate and scripted wait/cancellation.
These tests do not establish visual quality or exercise physical hardware.

## Dialogue beats still needing staged visual checks

- MagmaHideout_4F — MaxieOhItWasYou
- SeafloorCavern_Room9 — ArchieYouMustDisappear
- SkyPillar_Outside — OpenedDoorToSkyPillar
- SootopolisCity — InvolvedWithCrisisComeWithMe
- MtChimney — MaxieIntro
- SlateportCity_OceanicMuseum_2F — ArchieWarning
- RustboroCity_DevonCorp_3F — MrStoneIHaveFavor
- MtPyre_Summit — BothOrbsTakenMagmaLeftThis
- PetalburgCity_Gym — DadYoureHereWithYourPokemon
- PetalburgCity_Gym — DadGoCollectBadges
- PetalburgCity_WallysHouse — PleaseExcuseUs
- RustboroCity_DevonCorp_3F — MrStoneExplainPokenavRestUp
- MtChimney — ArchieThankYou
- MauvilleCity — WallyWillYouBattleMe
- LilycoveCity — MayShoppingLetsBattle
- LilycoveCity — BrendanShoppingLetsBattle

All post-battle states, other approaches, stereo and physical-hardware checks
remain open unless explicitly identified in the table above.
