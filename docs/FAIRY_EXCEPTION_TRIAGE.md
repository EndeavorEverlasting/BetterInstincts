# Fairy carry-wing proxy exception: deterministic local triage

**Owner:** [issue #394](https://github.com/EndeavorEverlasting/BetterInstincts/issues/394). This file describes a **read-only diagnostic**, not an installed game repair, an exception suppressor, or a new desktop executor.

## Inspected incident and limit of knowledge

An operator-provided Better Exceptions v3.17 report (12 Dec 2026) showed the game attempting to restore `si_SatisfyConstraint_Fairy` on `object_CarryWingProxy` during zone spin-up. The `satisfy_constraint_interaction.py:161` initializer failed with `AttributeError: 'NoneType' object has no attribute 'attach_interaction'`. The trace includes `restore_sim_si_state`, `si_restore`, `load_transitioning_interaction` and `zone_spin_up_service`. The report identifies game version **1.121.361.1020**, no specific causal mod and only low-confidence possible-cause attribution. No raw report, household information, runtime object pointers, session IDs or private local file paths are stored in this repo.

The [official EA May 12, 2026 notes](https://www.ea.com/games/the-sims/the-sims-4/news/update-5-12-2026) identify PC patch **1.124.54.1030** and a related Fairy wing proxy pickup/cancellation fix, including `FairySatisfyConstraintSuperInteraction` owner cancellation. This is a **relevant later source change, not proof of an exact exception fix**. Historical third-party reports of similar signatures likewise do not establish this installation's root cause. Existing mod wrappers appearing in a stack do not prove causation.

## Execute source-only triage

From the repository root, pass a file the operator explicitly chose:

```sh
python -m scripts.fairy_exception_triage --input "/explicit/selected/Better Exceptions Full Report_files.zip"
python -m unittest tests.test_fairy_exception_triage -v
```

The command reads only the **single root HTML** member of a bounded ZIP or one supported explicit plain report, never unpacks other assets or scans game installation, Mods directories, saves, running processes or telemetry. Output is a fixed-schema JSON containing only the classification, parsed game build, source-hypothesis comparison, evidence gate and proof ceiling. It does not echo private report contents. The input must not be published to GitHub.

## Native successor and safety

1. Reuse exact installed-game patch and pack/mod source catalog in BIB [#376](https://github.com/EndeavorEverlasting/BetterInstincts/issues/376). Inspect installed EA tuning/scripts **read-only**. Distinguish post-restore wrong state, an older game patch, and independent mod override conflicts. Do not update the game, installed mods or account settings without authorization.
2. Preserve the current user session. A paused game, interrupted load or exception does not authorize retry, save repair, queue cancellation, generic `resetSim`, monkeypatch, deletion or blind suppression. Yield to the user and distinguish restored source state from actual gameplay effects.
3. On a separately approved disposable lab save, compare the exact exception on baseline versus reversible isolated mod profiles and source-backed patch behavior. Prove game-side native acknowledgement, no repeated exception, player queues unaffected and rollback. Existing live-cert rules govern the evidence record.
4. When a version-correct EA-native repair is supported, create an additional native route decision and source-specific implementation on a noncolliding branch; regression-test real attempt/acknowledgement/outcome, scene/Sim/shift identity and unknown-effect reconciliation. No fabricated EA API signatures.
5. Update existing Feature Atlas owner [#360](https://github.com/EndeavorEverlasting/BetterInstincts/issues/360) and independent review only after actual evidence. Historical BI-002 hunger certification remains independent. The cumulative MoonWake Eleventh Gear candidate PR #1169 is draft/unmerged and cannot be represented as an installed Walker.

**Source-only completion:** classifier passes negative tests and matches the operator-provided ZIP without emitting raw/private data. **Game completion:** still `LOCAL_EA_EVIDENCE_REQUIRED`. Record separate commits, CI, review, merge, Mods installation and in-game observability before any promotion.
