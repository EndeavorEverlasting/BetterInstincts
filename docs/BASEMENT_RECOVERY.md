# Existing lowest basement: room recognition, floor and stairs

## 2026-12-13 — CORRECTION: pool is distant from failed wall

**Accepted source:** New operator-owned ~30.6-second Build Mode video `CLIP_C_20261213_174054` (original remains in private Google Drive; no raw link, original video or private file metadata is committed to Git). The video shows a wide overhead view: the pool occupies the **left/opposite side of the lot** while the red rejected wall segment is in the distant **right-hand multiwall/triangular-room region** (visible around 00:07). The operator explicitly confirms the pool is on the other side of the house.

**Superseding location correction:** Do **not** present this as a **pool-adjacent basement-wall problem** or explain the error via *proximity to a pool shell*. Earlier EA community examples involving neighboring pool walls are **analogies, not evidence of proximity on this lot**. The user has not ruled out the **pool system itself**: a lot-level, floor-level or terrain-level configuration may affect distant regions. That hypothesis is NOT established by visual footage or by a community anecdote.

**Current causal evidence:** The earlier second clip documents a *local wall topology intervention* changing wall-placement outcome (blocked → delete neighboring segment → later wall visible), with same-grid coordinates not natively calibrated. Clip C documents *spatial separation*. Combining those facts refutes a proximity-first explanation but does **not** identify an EA engine defect or prove a specific settings mismatch.

**Candidate branches, explicitly distinct:**
- `LOCAL_BLOCK_CLUSTER_TOPOLOGY`: evidence of geometry-dependent construction; precise underlying mechanism unverified.
- `LOT_WIDE_POOL_SYSTEM`: untested global-pool hypothesis, not a nearby-shell claim.
- `TERRAIN_SYSTEM_CONFIGURATION`: untested lot terrain/basement-room classification hypothesis.
- `FOUNDATION_OR_LEVEL_CONFIGURATION`: untested inter-story block/height/foundation consistency hypothesis.

**Safe discrimination:** On a fresh My Library-backed disposable copy, preserve all existing pool glass and upper floors. Use the exact same blocked grid endpoints in the distant corridor to control *only* local adjacent-wall topology (A/B/A/B), then inspect whether both regions share floor/terrain-level or foundation state without changing pool settings. Do not move/delete the pool or adjust terrain as a first response. If video/EA-level metadata can later distinguish block owners, classify global vs local effects before considering any native modification. A successful manual wall repair does not prove that a pool/terrain setting was changed.

The read-only `assess_spatial_context` and `python -m scripts.basement_recovery --spatial-context <explicit-json>` use a versioned, private-source-alias fixture. `LOCAL_POOL_PROXIMITY_DISFAVORED_BY_OBSERVED_DISTANCE` coexists with `LOT_WIDE_POOL_SYSTEM: HYPOTHESIS_NOT_NATIVE_CERTIFIED`: **distance and global causality are separate axes**.


**Issue:** [#412](https://github.com/EndeavorEverlasting/BetterInstincts/issues/412)
**Machine contract:** [basement-recovery.v1.json](../contracts/basement-recovery.v1.json)
**Read-only executor:** [basement_recovery.py](../betterinstincts/basement_recovery.py) / [CLI](../scripts/basement_recovery.py)
**Canonical integration:** [room census](ROOM_CENSUS.md), [Build integrity](BUILD_INTEGRITY.md), [My Library guard](BUILD_LIBRARY_CHECKPOINT.md), [lot map](../contracts/lot-floor-map.v1.json). No second house model or new daemon.

## Verified operator observations, 13 December 2026

At GIBBI POINT GYM & POOL, an **upper story already exists** with walls; the lowest visible underground story contains wall geometry but an open dark grid region and unresolved boundary/floor. The operator reports the game treating that region as exterior and refusing wall/floor operations. Stairs cannot land on the intended lower playable space. A pool-facing glass treatment successfully displays the underwater pool from adjacent space. An attempted *Seamless Glass Wall* covering on an exterior basement wall returns **"Action not possible here."**

These are operator-reported/screenshot-observed claims, **not a live native Sims room/floor certificate**. The screenshot establishes the error message but does not independently disambiguate missing enclosure, removed room floor, inaccessible landing, blocked headroom or underlying lot collision.

## Causal distinction (never conflate)

| Visible/observed | What it proves | What it does NOT prove |
| --- | --- | --- |
| Dark build grid | A projected build surface/view | Recognized indoor room or present floor slab |
| Partial/perimeter wall geometry | Walls exist in that view | Full closed room boundary, especially at exterior structural edge |
| Story above has walls | A higher story exists | A floor or staircase landing two levels below |
| Pool-facing glass succeeds | That pool-side treatment is accepted | Every basement exterior retaining wall accepts the same covering |
| Red "Action not possible here" | This placement attempt was rejected | The entire lot is corrupted or needs a lower basement |
| Stairs are blocked | Placement requires more investigation | The basement must be lowered or a third level added |

## Player-controlled recovery on **the same lowest story**

1. **Preserve the last known good.** Save the existing build to **My Library** and verify the new library entry; a separate **Save As** may also preserve game-session state but does not replace the library checkpoint for agents. Do not remove the pool glass.
2. On the **existing** lowest basement story, away from the pool and the maze, use the normal **Room Tool** to draw a modest *complete inset rectangular room* on the open buildable grid. Do not try to repurpose the excavated exterior structural boundary as an interior wall. Leave existing perimeter, pool and upper floor intact.
3. Select the resulting room. If the floor surface is absent, use the room's **Build Floor** control when the game offers it. Do not mistake floor **coverings** (paint/tile) for the actual room's floor slab; these are different operations.
4. Verify the new enclosure is selectable as a room and the bottom floor is navigable. Only then put stairs on that story and connect them to the level immediately above. Check both lower/upper landings, vertical clearance, overhead objects, stair direction, and blocked footprint.
5. After the minimal positive test, expand or reconstruct remaining lower walls and flooring in stages using the room tool, with a verified My Library checkpoint before further structural mutations. Keep pool-adjacent glass and existing upper-floor rooms.

If step 2 fails in the open grid, **STOP before altering adjacent structural walls or pool**; capture the game's exact placement error, whether the room tool preview is red, and the story/floor selector. If step 2 succeeds but step 3 fails, the issue is **floor creation in a recognized room**, not a reason to lower the basement. If step 3 succeeds but stairs fail, focus on **stair landing/overhead geometry**.

The Sims 4 has a two-basement-story limit in documented standard Build Mode; the recovery is a same-story geometry fix. EA community documentation discusses the requirement for a basement room before stairs, exterior basement wall restrictions and pool-adjacent wall behavior. See [EA stairs discussion](https://forums.ea.com/discussions/the-sims-4-gameplay-en/unable-to-place-stairs-under-ground-level-basement/8624199/replies/8624202), [SimsVIP basement guide](https://simsvip.com/2015/03/28/the-sims-4-basements-guide/).

## Deterministic local-agent input

Create an *explicit* JSON observation file outside EA game folders. Use `UNKNOWN` and `null` for unavailable evidence. Do not scan Sims files, replay mouse commands, scrape screenshots indiscriminately or save this observation into a public repo.

```json
{
  "schema": "betterinstincts.basement-observation/v1",
  "story": "BASEMENT_2",
  "facts": {
    "upper_story_exists": {"value": true, "source": "OPERATOR_REPORTED"},
    "lowest_existing_basement": {"value": true, "source": "OPERATOR_REPORTED"},
    "wall_geometry_visible": {"value": true, "source": "SCREENSHOT_OBSERVED"},
    "room_recognized": {"value": null, "source": "UNKNOWN"},
    "floor_present": {"value": null, "source": "UNKNOWN"},
    "pool_glass_intact": {"value": true, "source": "SCREENSHOT_OBSERVED"},
    "exterior_glass_rejected": {"value": true, "source": "SCREENSHOT_OBSERVED"},
    "stairs_blocked": {"value": true, "source": "OPERATOR_REPORTED"}
  }
}
```

```sh
python -m scripts.basement_recovery --observation /path/to/explicit-observation.json
python -m unittest tests.test_basement_recovery -v
python -m scripts.semantic_preflight \
  --consultation contracts/consultations/BI-BASEMENT-ROOM-FLOOR-20261213.v1.json \
  --operation repo_mutation \
  --file betterinstincts/basement_recovery.py
```

`first_diagnostic_step` describes a player-controlled test, **not** agent authority to click or draw. `before_structure_change` requires the existing My Library gate. The read-only diagnostic's `proof_state` never claims independently certified EA geometry, save state, staircase placement or Sim traversal.

## Evidence advancement and acceptance

- **SOURCE:** contract/CLI/tests present, negative cases pass, consultation predates behavior mutations.
- **HOST:** an authorized local agent independently captures fresh story, selectable room/floor state and landing/headroom results on an explicitly safe lab session.
- **GAME:** the player/approved harness demonstrates restored floor, stair placement and successful Sim navigation at the existing story, with the pool glass still intact. Only then record true live certification. Keep BI-002 active unless its separate hunger certification actually passes.
- **NO REGRESSION:** never repeat the rejected lower-elevation advice; never suggest third basement, indiscriminate sledge/moveobjects, or remove a successful pool-facing glass treatment. A screenshot's grid is not a floor certificate.

This incident belongs in the existing provenance owners instead of a parallel building truth database.

## 2026-12-13 video-confirmed block-cluster reproduction (issue #412)

**New evidence supersedes the screenshot-only missing-floor hypothesis as the immediate diagnosis.** The operator supplied two original private video clips of the same lot and *existing* basement story. The source files remain in private Google Drive; repository fixture `tests/fixtures/basement_block_cluster_case_412.json` uses opaque capture aliases only, preserving source ownership. Never push the raw footage, raw private Drive IDs, account data or filenames into a public checkout.

**Observed from actual frames of the second clip** (`CLIP_B_20261213_173124`):
- Approximately **00:06.3**: wall tool produces red **"Conflicting block clusters"** in the narrow diagonal corridor between a straight wall and a dense triangular room cluster. This differs from the separate *"Action not possible here"* wall-treatment error.
- Approximately **00:12–00:16**: sledgehammer selects and removes an adjacent existing wall segment; the corridor visibly opens.
- Approximately **00:24**: a newly drawn wall is visible where that corridor had been obstructed. No basement-level change is visible during this sequence.
- The operator attests that the workaround succeeds at the previously obstructed location. Exact native wall-grid identifiers and floor/room topology are **not independently calibrated**, so record `OPERATOR_REPORTED_NOT_GEOMETRY_CALIBRATED`, not an EA engine graph proof.

**Interpretation:** the before/after change is strong manual evidence of a *geometry-sensitive block-cluster placement conflict*. It does **not** prove that the game always assigns the region as "outside", that the underground story lacks a floor, or that a specific native EA data structure is defective. Foundation/platform and pool-adjacent block identities remain candidates pending direct game/build evidence. Never lower the existing story to "fix" this symptom.

### Recovery zone and staged A/B test

Use the **narrow diagonal corridor adjoining the little triangular rooms**, the exact region visible at the camera zoom in clip B, **not** the big pool, the outer retaining boundary or the rightmost open space. Prefer a nearby straight, non-pool, non-stair, non-exterior **interior** wall segment that creates the blocked join. Keep the camera and selected lowest-story level constant. The operator's successful site is an established positive control.

1. **Before** any new structural change, use **Save to My Library** and confirm readback; preserve the original and the successful pool-facing glass.
2. Select a **short one- or two-tile closure** in that corridor; note the precise two end grid intersections/direction. Attempt it in the original blocked state and capture red *Conflicting block clusters*. Distinguish a tool-preview red segment from a committed wall.
3. After checkpointing, remove **only one chosen interfering interior segment** and retry the **same closure endpoints/direction**. Capture the green/accepted build and a post-click stable wall on the same story.
4. Optional low-risk reversibility check in a **separate disposable copy**, not the preserved lot: restore the removed segment and confirm whether red returns; remove it again and confirm whether construction succeeds. A/B/A/B helps distinguish a true adjacency-dependent conflict from camera misclicks/hover previews.
5. **Progressive micro-room workaround:** construct complete small rooms along the accepted path; expand/drag them toward each other; only delete a redundant partition **after** verifying both sides' floors remain recognized. If the game refuses to merge, keep the connecting partition until there is a separately recognized room/floor and passage.
6. **Only after** an enclosed room/floor is confirmed, install stair links to the existing story immediately above and test actual Sims pathing. No floor, stair or Sim route success can be inferred merely from the wall being placeable.

### Corroborated outside this lot

[EA community case "Action not applied here"](https://forums.ea.com/discussions/the-sims-4-technical-issues-consoles-en/action-not-applied-here/11010882) independently discusses the *same combination* of pool-adjacent basement wall restrictions and *Conflicting block clusters*: deleting a detached wall and then expanding the connected room boundary can work, as can building another room and connecting it. The report is by a community contributor, **not** a verified EA engineering diagnosis. [2019 Kotaku construction account](https://kotaku.com/5-tips-you-might-not-know-for-building-in-the-sims-4-1833409109) documents the workaround of building a short wall elsewhere and moving it into the gap, with a warning that a visually filled gap may **not** become an engine-recognized room.

### Native improvement boundary

`assess_reproduction` and `python -m scripts.basement_recovery --reproduction <explicit-json>` validate the exact witness sequence and its provenance with no game side effects. They do **not** patch EA executable logic, certify build-cluster root cause, grant structural input, or make a fake floor. If a native mod adaptation is feasible after identifying a supported EA script/tuning hook in the exact installed patch, it requires independent owner review, reversible disposable-lot testing and save rollback. The immediate accessible win is the verified *manual construction workaround*, not a claimed released engine fix.

**Regression protection:** always distinguish `WALL_PLACEMENT_REJECTED`, `NEIGHBOR_SEGMENT_REMOVED`, and `WALL_PRESENT_AFTER_RETRY` with ordered proof and source tags. A false-positive workaround, replay-order error, unrelated floor, undisclosed source URL, overclaimed exact-grid identity, missing checkpoint or in-game mutation without permit must never silently pass.
