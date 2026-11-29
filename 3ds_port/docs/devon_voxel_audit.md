# Devon Corporation furniture audit

The initial audit focuses on the building shown in the president escort scene.
It does not establish that all game-wide furniture has been reviewed.
The [shared workstation review](shared_workstation_review.md) tracks the
later screen and tabletop pass across Devon and the rooms that reuse it.

- **1F:** The reception desk, cases and walls have existing models. Upstream
  PR [#206](https://github.com/ZallaxDev/emerald-3ds/pull/206) addresses the
  first-floor wall ends, not the upper-floor furniture.
- **2F:** The stools, planning table, bins and six workstation tables have
  first-pass models. Each workstation now has a raised screen and a keyboard
  on the desk; its filled tabletop and screen share a model, which is reused
  in the Space Center, Stern's Shipyard and the Aqua Hideout. Source-art and
  full-room checks pass. Check paths, seated actors and 3DS hardware.
- **3F:** The room shell existed, but the tables, office chairs, sofa and two
  display cases were flat. A first set of models is now authored using the
  room's own art. The chair and sofa positions are traversable in the original
  map: models are visual, and the original collision must not change.

The open [voxel buildings PR #70](https://github.com/ZallaxDev/emerald-3ds/pull/70)
and open console-review PRs #206–#210 were inspected for Devon furniture;
none supplies these upper-floor models. This is a snapshot, not a claim that no
future branch will add them. Verify the furniture in the 3DS renderer with
characters walking and standing at chairs, across the escort and the president
conversation, before calling the room complete.
