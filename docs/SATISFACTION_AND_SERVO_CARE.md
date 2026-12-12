# Satisfaction targets and preventive Servo care — Eleventh Gear

Owner: [issue #387](https://github.com/EndeavorEverlasting/BetterInstincts/issues/387). Related: [Satisfaction/rewards #374](https://github.com/EndeavorEverlasting/BetterInstincts/issues/374), [Servo sensors #235](https://github.com/EndeavorEverlasting/BetterInstincts/issues/235), [Strangler #350](https://github.com/EndeavorEverlasting/BetterInstincts/issues/350), [Feature Atlas #360](https://github.com/EndeavorEverlasting/BetterInstincts/issues/360).

## Parent behavior

- **Exact balance** for one deliberately specified Sim: 200, 10,000, 1,000,000 or another nonnegative integer in the software policy's bounded range. Player chooses the number. Retrieve the same Sim's native Satisfaction balance and patch-bound identity, calculate the delta, and insist on an independently new native balance readback. EA's officially documented `sims.give_satisfaction_points N` *adds* N to the selected Sim, and must never be passed the absolute target as if it were an exact setter. Do not assume negative deltas work. The optional add-only command is a lab/operator-assisted fallback, **not native autonomous code**. A true exact native setter requires verified installed EA source and patch compatibility. Never automatically buy rewards, alter traits or change aspiration milestones.
- **Servo care** for actual Discover University playable Servo life state (user alias SimBot): consume a source-verified complete current household roster / rotating portrait observations; classify only native Servo life-state evidence. The Servo need tree is Fun, Social, Durability and Charge, not the generic human six. On low Durability (provisional normalized threshold 0.40) choose only a native-verified available self-maintenance capability or eligible caregiver, and propose a single `SERVO_TUNE_UP` queue action. Avoid duplicate queued actions. Do not displace player-owned queues, charge emergencies or other urgent needs. Thresholds are provisional pending exact patch calibration; 0.60 recovery threshold is retained for hysteresis when native integration supports history.
- **Authority and ownership:** existing `aspiration_service` owns aspiration/life-state prompts, #374 owns reward intelligence, `live_portrait_monitor` owns bounded portrait cycling, `queue_supervision` and `selected_sim_continuity` own queue and identity continuity, #235 owns Servo motive sensing, game-native exact-patch adapters own effects. These new policy files do not replace their owners or install new polling/daemon or desktop clicker.

## Current executable source

| Responsibility | Source | Effect |
| --- | --- | --- |
| Exact target calculation, stale/scope checks, native vs additive fallback | `betterinstincts/satisfaction_points.py` | None |
| Roster-wide Servo classification, provenance and tune-up proposal | `betterinstincts/servo_care.py` | None |
| Acceptance policy | `contracts/satisfaction-servo-care.v1.json` | None |
| Focused regression cases | `tests/test_satisfaction_servo_care.py` | None |
| Explicit local receipt CLI, no game effects | `python -m scripts.satisfaction_servo_care points/servo --input-json ...` | None |
| Ontology consultation / native policy route | `contracts/consultations/BI-SATISFACTION-SERVO-20261212.v1.json`; `contracts/native-gameplay-decisions/BI-SATISFACTION-SERVO-20261212.v1.json` | None |

## Native successor — staged, not invented

1. Reconcile **current** checkout/PR/host writers and read `AGENTS.md`, mandatory ontology/doctrine/ledger/prompt files and the current MoonWake Eleventh Gear resolver. Verify main and the exact branch head. Do not override unrelated work; no force push. Preserve operator-selected household and protected saves.
2. Run `python -m scripts.semantic_preflight --consultation contracts/consultations/BI-SATISFACTION-SERVO-20261212.v1.json --operation repo_mutation --file betterinstincts/satisfaction_points.py --file betterinstincts/servo_care.py` (inspect `--help` for installed CLI spelling if needed), `python -m scripts.check_native_gameplay_authority --base-ref ec4636f2971e95b0025ba23efbdd45495a66db20`, `python -m unittest tests.test_satisfaction_servo_care -v`, `python -m unittest discover -s tests -v`, ontology, human sovereignty and peripheral checkers; repair any failures.
3. In **read-only** installed-game exploration, identify actual Sims 4 build, platform, Discover University availability, native Satisfaction balance/setter calls, native Servo definition and Durability motive, real Tune Up interaction tuning/affordance and native queue request acknowledgement/outcome. Record exact discovered IDs, source references and compatibility. Do not import unpublished EA binaries or guessed Python APIs into public Git.
4. Prefer a reversible **EA_TUNING** override if the gameplay behavior can be expressed as scoring/interaction tests. Otherwise implement the smallest verified **EA_SCRIPT** adapter on the game callback, using existing event/queue hooks and appropriate provenance. No per-frame global polling, Windows clicker, destructive save edits, EA Connect or unsolicited account settings changes. Keep player-first/input/save/queue/needs gates in place.
5. Perform independently observable disposable-save baseline / modded / disable-rollback A/B: exact Satisfaction targets 200, 10,000, 1,000,000 on verified selected Sim including downward adjustment; Servo with low Durability and eligible carer receives a **real** Tune Up, duplicate/safe/urgent/player-owned cases do not. Verify source-native queue acceptance, completion and Durability recovery. Record actor/build/save/captures, attempt acknowledgement, after-state, rollback and a package hash.
6. Route independent code review, update #387 / #374 / #235 and Atlas #360 only with matching verified evidence, and report source, tests, review, PR, merge, installed package and live-observed states independently. Preserve BI-002 hunger as independent; user save and game binaries remain intact.

## Strangler dividend

First pass is deterministic policy (this branch); next passes elevate source-qualified native adapter and gameplay verification, then encode repeated local source-discovery and queue/points observations into stable recipes. Record workload/evidence before promoting; no self-certification, unsupported runtime claims or background screen clicking.

**Proof ceiling:** repository policy and regression tests are not EA native integration and do not prove the game installed or behaved. The local host has the next genuinely necessary boundary.
