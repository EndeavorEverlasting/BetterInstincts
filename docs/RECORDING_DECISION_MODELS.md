## 2026-12-14 — Independent review repair: complete CLI lifecycle

The normal `analyze` JSON envelope (including `inspection`, `packet`, `generated_code_sha256`, `decision_report` and the terminal HOLD marker) is a **first-class input** to `coalesce --report`. Save the complete unchanged JSON output and provide its file explicitly. The reader checks the envelope source/packet and generated-code digests; a bare `betterinstincts.recording-decision-report/v1` object remains supported. It rejects altered envelopes rather than extracting arbitrary nested data.

A clip containing *only* unreviewed or player-interrupted trials now emits `state: REVIEW_REQUIRED_NO_TRAINING`: timestamped `REVIEW_REQUIRED` / `PLAYER_INTERRUPTION` moments and **zero** accepted sequences, eligible routes and training actions. A `prepare` call with zero reviewed episodes still fails. Any terminal readback for this zero-review packet remains HOLD; no training, native game access or provider-qualified success is inferred.

Explicit cross-recording coalescence also rejects duplicate trial IDs within each report **before** candidate counts, even if a supplied report digest is internally consistent. A repeated trial is never treated as an independent second outcome. These are source/shape guards, not authentication of frame pixels or reviewer authority. Regressions: `tests.test_recording_decision_models`.

# BetterInstincts — Eleventh Gear recording decision intelligence

**Issue:** [#430](https://github.com/EndeavorEverlasting/BetterInstincts/issues/430). **Parent:** [#427](https://github.com/EndeavorEverlasting/BetterInstincts/issues/427). Machine owner: [recording decision contract](../contracts/recording-decision-models.v1.json). Source: `betterinstincts/recording_decision_models.py`. Recording intake remains `betterinstincts/recording_training_bridge.py`.

## Three deterministic decision models

1. **Moment Intelligence** pinpoints high-value moments using reviewed timestamped semantics: long actions (at least 5 seconds, or a duration at least twice the training median (with at least three training examples and a 1-second minimum)), retries after failure, repeated actions, possible A→B→A backtracks, scene transitions, blocked/failed actions, player interruptions, insufficient review and annotated goal outcomes. Each record contains episode ID, original window, source frame refs for accepted evidence and the signal. Flags are *investigation candidates*, not visual-frame conclusions or a causal diagnosis. No video was decoded by this algorithm.
2. **Sequence Effectiveness** groups complete, chronological, reviewed `trial_id` attempts. Each trial binds a single exact goal, contextual starting state, route and source recording/build/platform. Outcomes are MET / NOT_MET / UNKNOWN, where a MET/NOT_MET final outcome requires its annotated goal evidence to match the final after-frame reference. Metrics include wall elapsed time, active annotated time, **unobserved gap** (not labeled idle), failed/blocking steps, consecutive retries, action count, maximum reviewer-declared risk and resource cost units. Report player-directed attempts descriptively; do not learn replacements from them.
3. **Observed Path Optimization** compares **complete, previously observed** action paths, using only training cohorts sharing goal, context and start state on the same source build. Pareto objectives: maximize observed completion proportion; minimize median elapsed time and action count, mean retries and resource cost, and maximum risk. At least two eligible training trials support a comparable route. A held-out complete trial supplies a separate evaluation label; the holdout is never used to change the training ranking. High-risk (risk 3) and player-directed attempts cannot generate optimizer candidates. The output is a *non-causal Pareto frontier*, not a guaranteed shortest path or permission to automate.

## One trial, one evidence partition

Historically `training_packet` divided **episodes** into training/holdout. For sequence learning it now optionally uses `trial_id` and partitions each whole trial by

`sha256(recording_sha256 + ":trial:" + trial_id) % 5` (bucket 0 holdout).

If **any** episode in a trial is unreviewed, or interrupted by the player, the *entire* trial is excluded. Existing recordings without `trial_id` retain their episode partition and `prepare` operation; they are not eligible for whole-sequence evaluation until reviewed trials have been identified. Model validation independently recomputes every trial's hash partition, excludes fabricated reviewed membership, and rejects mixed trial identities, reused frames, inconsistent goals, invalid decision fields, forged report hashes and missing source evidence.

## Explicit reviewed decision-sidecar example

A recording must already have been explicitly supplied and independently reviewed. Decision fields extend **the original** `betterinstincts.recording-annotations/v1` sidecar; they do not create another recording database.

```json
{
  "schema": "betterinstincts.recording-annotations/v1",
  "recording_sha256": "<64-lowercase-hex-of-actual-explicit-video>",
  "episodes": [
    {
      "id": "episode-001",
      "trial_id": "attempt-001",
      "start_ms": 1000,
      "end_ms": 2800,
      "before_ref": "frame-before-001",
      "after_ref": "frame-after-001",
      "scene": "LIVE",
      "event": "OPEN_SKILLS_PANEL",
      "outcome": "PANEL_VISIBLE",
      "reviewed": true,
      "review_ref": "review-001",
      "player_interrupted": false,
      "decision": {
        "goal_id": "SHOW_SKILLS",
        "context_id": "LIVE_MODE",
        "route_id": "direct",
        "start_state": "PANEL_CLOSED",
        "step_status": "SUCCESS",
        "goal_status": "MET",
        "goal_evidence_ref": "frame-after-001",
        "player_directed": false,
        "risk_units": 0,
        "resource_cost_units": 0
      }
    }
  ]
}
```

Each action within a trial has a unique episode/frame ref and monotonically non-overlapping time range. Nonterminal steps must use `goal_status: IN_PROGRESS` and no `goal_evidence_ref`; a final MET or NOT_MET must bind its result to its actual `after_ref`. `player_directed` must be explicitly true or false rather than assumed. Risk units: 0 (none), 1 (low), 2 (medium), 3 (high). Resource costs are optional conceptually but **required in the v1 annotation**, with values 0–100000 in source-defined units; use zero only if genuinely observed zero. If cost or risk is unknown, do not guess: obtain a review or exclude the attempt from optimization. Different game builds, scenes, goals and starting conditions cannot be combined into one causal success rate.

A provider-authenticated video decoder, frame locator and human reviewer are still necessary to turn those sidecar claims into observations. Their absence limits the proof to offline annotation analysis.

## Entry point and output

```sh
python -m scripts.chatgpt_recording_bridge analyze \
  --recording /operator/explicit/clip.mp4 \
  --sidecar /operator/explicit/reviewed-events.json \
  --source LOCAL_OPERATOR_FILE \
  --consent-ref consent-001 --origin-ref attachment-001 \
  --platform chatgpt-python --exact-game-build PATCH-ID
```

The output is JSON with `moment_model`, `sequence_model`, `path_model`, source SHA, packet SHA, reviewed-sidecar SHA and decision report SHA. It is not saved or published automatically. It contains `execute_allowed: false` and `control_permit: null` regardless of score.

For a real platform recording decision acceptance, the producer must invoke

`decision_terminal_gate(packet, report, claim, authenticated_provider_reader, source_commit=...)`.

This composes the existing `recording_training_bridge.terminal_gate` with exact `decision_report_sha256` provider readback. Missing/stale provider reports yield HOLD. A successful checked readback means **PASS_PROVIDER_DECISION_REPORT_ONLY**, not causal optimality, code execution, Windows or mobile adapter installation, player-control permission, or Sims gameplay certification.

## Existing Brain, Markov and native optimizer ownership

The new analyzer does **not** duplicate `betterinstincts/decision_horizon.py`, `markov_transition.py`, `traversal_cost_learning.py`, `screen_atlas.py` or `workflow_interop.py`. It supplies a bounded, reviewed, source-identified *input evaluation* layer. The Brain/code worker can compare policy candidates and add regression fixtures. Existing Bellman/Markov decision horizon and existing native EA tuning/script mechanisms retain policy and effect authority. Statistical promotion requires their independent sample/holdout gates and exact-build gameplay/rollback evidence. High-confidence model text never grants SendInput, native game control, protected save or human-focus override.

The BetterInstincts Feature Atlas is a local projection of MoonWake's shared Feature Atlas and now contains a separate #430 model feature row. A merged source receipt is a distinct axis from real host and gameplay observations.

## Source and live checks

```sh
python -m unittest tests.test_recording_decision_models tests.test_recording_training_bridge -v
python -m scripts.semantic_preflight \
  --consultation contracts/consultations/BI-RECORDING-MOMENT-SEQUENCE-OPTIMIZATION-20261214.v1.json \
  --operation repo_mutation --file betterinstincts/recording_training_bridge.py \
  --file betterinstincts/recording_decision_models.py
python -m scripts.check_native_gameplay_authority --base-ref <reviewed-main-base>
python -m unittest discover -s tests -v
```

A real live certification must supply actual consent, bounded frame-boundary evidence, source-attested reviewer, baseline and alternative routes on a matched exact Sims build, independent native/provider terminal readback and the existing BI-002 gameplay/rollback rules. Offline tests do not replace any of these.


## Multiple consented recordings — deterministic evidence coalescence

Separate recordings can be analyzed individually and then combined **without giving the worker access to a folder or a recording daemon**. The input is explicitly selected previously generated decision-report JSON files:

```sh
python -m scripts.chatgpt_recording_bridge coalesce \
  --report /operator/reports/session-one.json \
  --report /operator/reports/session-two.json
```

The bounded reader accepts 1–16 explicit report files (each up to 1 MB). Every input must have the exact report schema and untampered SHA. It rejects duplicate source recording hashes, cross-platform UI contexts, different exact game builds, forged train/holdout membership and player-control or risk status drift. The output contains source-tagged time-coded moments and aggregate signal counts, merged reviewed trials, and a train-only Pareto frontier of previously observed complete paths. Within the same clip trial IDs are grouped, and across clips trial IDs are namespaced to their recording hash; input report order cannot affect the output.

This coalescence is **not** a provider trust upgrade. The batch output is `execute_allowed: false` with a digest and a requirement for separate authenticated provider readback of *every* source report. A different device or game version may have different gesture, menu, latency or control semantics and must not be silently compared as an equivalent environment. MoonWake's global Feature Atlas can display the separate host proof axes until a cross-platform equivalence adapter is actually certified.
