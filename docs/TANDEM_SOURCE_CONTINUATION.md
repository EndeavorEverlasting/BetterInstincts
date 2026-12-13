# BetterInstincts Tandem Pilot source continuation (no game-effect grant)

Parent: #350/#349; related game certification #348 and newer #400. The cross-repo owner is MoonWake #800/#1205. Existing BI authorities remain \`docs/AGENT_OPERATING_RULES.md\`, \`scripts/semantic_preflight.py\`, \`scripts/startup_recovery.py\`, and the player/save/effect contracts. This is an **additive, source-only integration candidate**, not a replacement for their runtime admission.

## Problem and action

When an agent discovers a missing native capability, modal, CI runner or protected interface, it frequently stops the whole sprint or asks the operator to take back routine source work. That is not the BetterInstincts player-safety contract. If the game/UI effect is denied, the agent can still do a distinct, preconsulted, owner-verified source, offline test, build or readback step. The boundary itself is a Strangler opportunity for a deterministic adapter, not a license to bypass player/save approval.

## Consumer

\`scripts.tandem_source_continuation.assess\` accepts the versioned **advisory** \`moonwake.boundary-to-work/v1\` result, checks that it claims no effect grant, and separately demands local \`consultation_pass\`, \`writer_verified\`, \`exact_parent_open\` and \`operator_stop\` state. It returns a bounded source-work candidate and independent \`game_gate\`. The shared envelope is still caller-supplied metadata, never source or permission authentication. The approved executor must actually do the returned work, verify result, and report truthfully.

For startup interruption, obtain the game gate from the **existing** \`scripts.startup_recovery.assess\`, not invented screenshots or another mouse-click runner. For a game effect, repeat the existing exact game build, save, scene, user-idle, foreground and one-writer admission. Unknown effects reconcile; player input wins. Never click an approval prompt by inference or modify a protected save. A source-only pass cannot close BI-002 or the Windows host certification.

Before implementation the new consultation was committed alone at \`75cf38027ec9fa2cce1dc66098568be41ba1fde2\` on its own branch, pointing to canonical ontology blob \`7956c3c69b2c520cd0fdbca1ba3f34fe693738b6\`. Domain behavior follows on later commits. No protected instructions files were overwritten.

The bounded CLI is \`python -m scripts.tandem_source_continuation < private-envelope.json\`: exit 0 means an advisory source candidate exists, 20 means a blocked source gate, and 2 means invalid input. No game action or Git operation occurs inside the CLI.\n\n## Falsifiable cases

Positive: a MoonWake code/build candidate plus admitted BetterInstincts consultation and unique writer returns \`CONTINUE_BOUNDED_SOURCE_WORK\` even if the player is busy, while returning \`YIELD_GAME_INPUT_TO_PLAYER\` for game effects. Negative: no consultation → \`RUN_EXISTING_SEMANTIC_PREFLIGHT\`; writer conflict → \`VERIFY_ONE_WRITER_LANE\`; STOP/canceled parent → no source work; unknown effect → no replay; forged approval grant or UI click action → rejected.

## Certification status and next native gate

2026-12-13 isolated Python tests: **10/10 PASS**; \`py_compile\` PASS. An additional cross-repository isolated pipeline replay passed for a CI-zero-steps boundary and a busy player. Full BetterInstincts checkout, \`semantic_preflight\`, branch chronology, all repository tests, installed Windows host/EA callbacks, native game trial, independent review and merge remain **not executed/not observed** here.

Native next gate: verify this branch's consultation chronology and semantic preflight for the four listed target files, run \`python -m unittest tests.test_tandem_source_continuation -v\` with the suite, review against #351 and other current writers, then publish/merge only under the existing protected review rules. Preserve #348 STOP and current goal-state readback before any future game effect.

**Proof ceiling:** offline policy and branch publication only; no native gameplay certification, no external agent installation, no auto-approval.
