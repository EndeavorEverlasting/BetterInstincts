# Skills catalog → lifecycle progression → native-game graduation

**Owner:** BetterInstincts issue [#384](https://github.com/EndeavorEverlasting/BetterInstincts/issues/384). This is an additive Eleventh Gear workload, not another controller, automatic cheat service or an independent gameplay certification. Existing [#328](https://github.com/EndeavorEverlasting/BetterInstincts/issues/328) owns household skill-max native bindings and Windows certification; [#376](https://github.com/EndeavorEverlasting/BetterInstincts/issues/376) owns version-pinned EA tuning/script/signature evidence for natural skill gain. BIB #371/#373 owns player-visible Skills panel/mode observation. #350 owns Strangler graduation and #360 the Feature Atlas certification states. The BI-002 hunger gate remains active and independent.

## Observed screenshot, not a game action permit

The operator's December 12, 2026 Skills-panel screenshot exposes **19 rows**. Eighteen rows have gold mastery checkmarks, including **Dancing 5**; **Entomology 1** lacks a mastery checkmark. The scroll bar means more rows can be present below the viewport: **18/19 visibly mastered is not the full Sim skill denominator**. EA's skill guides establish a five-level cap for both Dancing and Entomology; a universal maximum of ten is false. Entomology belongs to Adventure Awaits and can progress through butterfly/moth collection. No raw screenshot, Sim name, household ID, save path or personal session receipt is committed here.

- EA Entomology: https://help.ea.com/en/articles/the-sims/the-sims-4/entomology-skill/
- EA Dancing: https://help.ea.com/en/articles/the-sims/the-sims-4/dancing-skill/

## Executable read-only source slice

`betterinstincts.household_skill_max.audit_skill_catalog` consumes a **caller-supplied**, version/actor/run/save/household/capture-bound `betterinstincts.skill-catalog/v1` observation and the complete **expected canonical skill-ID list** from an independently inspected, pack/age-applicable native catalog. It does not inspect Sims processes, screen, files, telemetry, saves or Windows itself. Both `HUD_REVIEW` and `EA_NATIVE` origins are observations, **not input authority**. The source packet must contain:

- `schema`, `origin` (`HUD_REVIEW` or `EA_NATIVE`), `game_build`, `run`, `save`, `household`, `actor`, `capture`, `catalog_complete`, and bounded `rows`.
- Every row has an exact `skill_id`, and either `eligible=true` plus integer `level` and per-Sim integer `cap`, or `eligible=false` plus reviewed `reason` (PACK_UNAVAILABLE, LIFE_STAGE_UNAVAILABLE or SKILL_UNAVAILABLE). Optional `mastered` must agree with the observed level/cap.
- The `expected_skill_ids` supplied by the native catalog includes offscreen skills; visible-panel lists are only partial observations until reconciled to this denominator.

The return is a frozen `SkillCatalogAudit` with `status`, expected/observed counts, tuples of mastered, below-cap, unavailable and unknown skills; `action_permit=None` **unconditionally**. States are `SKILL_CATALOG_UNQUALIFIED`, `SKILL_CATALOG_PARTIAL`, `SKILL_CATALOG_INCOMPLETE`, `SKILLS_NEED_PROGRESSION`, `ALL_ELIGIBLE_SKILLS_MASTERED` and `NO_ELIGIBLE_SKILLS`. There is no synthetic `max=10` default or source-strength promotion.

## Native gameplay succession (still unverified)

1. **DISCOVER / ENROLL:** BIB observes Skills-panel opening or a supported native session callback with user consent and exact Sims build, enabled packs, actor, household and save. Prefer exact-build native skill tracker enumeration over repeated HUD scrolling. When only a partial image exists, mark the catalog partial; do not assert global mastery or launch a clicker.
2. **RECONCILE:** inspect EA source definitions and pack/life-stage applicability; enumerate actual installed eligible skill IDs and true caps, then obtain a fresh same-scope level for every ID. Unknown, contradictory, duplicate and offscreen counts stay open. Named HUD labels are not trusted native IDs.
3. **DECIDE / PLAN:** continue the existing Horizon needs → income → skills → career order and household/queue arbitration. Distinguish ordinary gameplay skill acquisition through suitable activities (Entomology: catching/studying butterflies and moths) from deliberate instantaneous skill maximum via the existing per-profile `allow_cheats` preference. Do not silently switch modes; respect operator intent, age/pack gates, valid play, social/leisure and income.
4. **ADMIT / EFFECT:** do not mutate from this audit. Existing `household_skill_max.choose_turn`, `installed_player_runtime`, the exact-build `read_household_skill`, `submit_skill_max_if_current`, `read_skill_max_outcome` and portrait ownership remain the *only* skill-max effect path. Never treat HUD coordinates or invented EA Python function names as a native API. A source-verified reversible tuning overlay for ordinary experience gain is a **separate** #376 slice, not a cheat. Host P08 requires exact patch, operator-authorized disposable save, fresh player/scene/selection/readback, one effect and rollback; unknown acknowledgments reconcile before retry.
5. **VERIFY / LEARN:** prove changed specific skill at actor/cap and distinguish unrelated skill/needs effects, pack mismatch, player takeover, active queue, protected save and uninstalled mod controls. Compare normal gameplay and approved accelerated/cheat mode separately. Catalog completion needs numerator **and** independently qualified denominator; game-state observation at exact head is not source-unit PASS.
6. **STRANGLE / ATLAS / TRUST:** for each human/GUI assisted episode, capture only sanctioned sanitized semantic receipts, review the source mapping and regressions, then replace repeatable transitions with stable repo code under #350. Map candidate, source inspected, unit tested, PR, merged, installed, live witnessed, rollback reviewed and independent trust approval separately in #360. Eleventh Gear cannot grant itself a trust tier.

## Regression commands

```sh
python -m scripts.semantic_preflight --consultation contracts/consultations/BI-SKILL-CATALOG-LIFECYCLE-20261212.v1.json --operation repo_mutation --file betterinstincts/household_skill_max.py --file tests/test_household_skill_max.py
python -m unittest tests.test_household_skill_max -v
python -m scripts.check_native_gameplay_authority --base-ref MAIN_BASE_SHA
python -m scripts.check_human_sovereignty --json
python -m scripts.check_peripheral_boundary
python -m unittest discover -s tests -v
```

Run the exact native EA inventory, baseline/modified/rollback and reviewed Windows game proof only when a real authorized host and installed patch are available. `source code committed`, `PR opened`, `CI passed`, `merged`, `Windows bound` and `live-certified` are not interchangeable. This source-only slice must never claim that the installed game has leveled Entomology or that every skill has been discovered.
