# Existing lowest basement: room recognition, floor and stairs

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
