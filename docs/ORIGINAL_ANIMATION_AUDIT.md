# Original overworld animation audit

This tracks the original Emerald animations that can be lost when flat tiles
are replaced by voxel terrain or models. A supported update path is not, by
itself, a visual or hardware verification of every place using it.

| Animation | Evidence | Follow-up |
| --- | --- | --- |
| General flowers | Littleroot's flower beds visibly change between the original flower shapes in a staged emulator capture. The game writes primary tiles 508–511, and the atlas consumes those writes. | Check on hardware and at crossings to a neighboring tileset. |
| Water, shores, waterfalls | At the Route 107/108 boundary both maps use identical primary water entries, and both atlases loaded in a staged emulator capture. The atlas test now checks that identical primary-only tiles in active and neighboring atlases share composed animation blocks in one pass. | Confirm the earlier Route 107/108 seam report on hardware, including while crossing. The capture alone does not establish that every update is synchronized. Safari Zone Southeast's waterfall was reported visually flat. |
| Rustboro fountain | The building-animation test composes both original jet frames through the console's model-texture code and compares them to the original drawing. | Check the fountain on hardware. |
| Battle Frontier flags | The Frontier test checks 21 East and 35 West flags, verifying that each model reads its own original animated texels and changes over four frames. | Check presentation and timing on hardware. |
| Battle Dome floor lights | The original cycles palette 8, and the battle-room map uses it. The terrain atlas now detects that palette in the Dome and recomposes affected tiles from its unfaded colors; tests cover changes, cached frames and a neighboring atlas. | Watch in the battle room on hardware; model textures using animated palettes are not handled by this change. |
| Mauville tileset and Ever Grande flowers | The original writes secondary tiles; these use the terrain update path where they remain terrain. The Mauville tileset's animated flowers appear on Route 117 and in Verdanturf, rather than in Mauville City itself. | Verify the flowers visibly change and check whether any modeled replacement hides the live art. |
| Lavaridge hot-spring steam | The white puffs cycle visibly in the staged emulator scene. The original animated steam cells lie outside the spring-rim model's owned cells. | Confirm on hardware. |
| Mt. Chimney lava | The yellow details on the lava surface visibly change in a staged emulator capture. | Check on hardware and inspect the separately placed lava in Magma Hideout. |
| Cave lava; underwater seaweed; Pacifidlog currents and bridges; Dewford flag; Slateport balloons | The original writes secondary tiles, which the active map's terrain update path can consume. | Check each location visually and audit any modeled replacements; support for a tile write does not prove that a model uses it. |

The Verdanturf flower box, Frontier planters and Slateport flower crates were
also inspected: those sampled models have no live-texture entries, but the
sampled source tiles are outside their respective original flower-animation
tile ranges. That observation does not cover every flower or every placement.

The Dome change is deliberately limited to its original palette animation.
It uses the unfaded palette so ordinary screen fades do not recolor the atlas;
the active palette is snapshotted for a complete pass and included in the
animation-cache key. Other palette-driven effects and model surfaces need
their own audit before being marked supported.
