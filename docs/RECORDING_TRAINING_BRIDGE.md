## 2026-12-14 — Whole-trial decision models (#430)

The original `prepare` command and legacy per-episode partition remain supported. When a reviewed annotation includes an explicit `trial_id`, every episode in the same attempt is assigned to the **same** training or holdout bucket; an interrupted or unreviewed episode excludes the entire trial. This prevents training/holdout leakage across steps. The `analyze` command reuses the exact same recording, consent, source SHA and sidecar, and yields three additional read-only models: time-coded moments, complete sequence goal/outcome quality, and context-matched **observed** Pareto path candidates. See [Recording Decision Models](RECORDING_DECISION_MODELS.md), `contracts/recording-decision-models.v1.json` and [issue #430](https://github.com/EndeavorEverlasting/BetterInstincts/issues/430). The existing provider readback terminal gate is extended, never bypassed; no video-frame or native game certification is implied.

# BetterInstincts: ChatGPT recording → Brain/strangler → platform terminal gate

**Owner:** [Issue #427](https://github.com/EndeavorEverlasting/BetterInstincts/issues/427). **Status:** portable source prototype; real ChatGPT attachment, Windows host, mobile, provider and Sims gameplay observations are separate certifications.

## Existing owners, not greenfield

- The canonical Screen Atlas and scene semantics remain `betterinstincts/screen_atlas.py`, `contracts/screen-atlas.v1.json`.
- The only cooperative host effect queue remains `betterinstincts/workflow_interop.py`. This pipeline never calls that queue because it is read-only.
- Explicit single-window game bitmap diagnostics remain `scripts/game_capture.py`; this adapter does **not** start a screen recorder or decode video frames.
- The existing BetterInstincts projection of MoonWake's global Feature Atlas stays at `contracts/feature-atlas-betterinstincts.v1.json`. The new `chatgpt-recording-training-bridge` feature row carries per-platform status. MoonWake is the global owner, not the consumer's duplicated database.
- `docs/ONTOLOGY.md`, the native authority policy, BI-002 game trials, player sovereignty and protected-save rules retain precedence.

## Explicit source intake

First obtain an **operator-selected, authorized recording** via the relevant ChatGPT conversation upload or host file picker. If supplied through a ChatGPT conversation, the authorized file provider must materialize the real uploaded file into the current runtime. This project has **no API to inspect prior ChatGPT screen recordings or internal conversations automatically**. It does not fetch, move, upload, install, delete or retain raw media.

From repository root:

```sh
python -m scripts.chatgpt_recording_bridge inspect \
  --recording /operator/explicit/clip.mp4 \
  --consent-ref consent-001 --origin-ref attachment-001

python -m scripts.chatgpt_recording_bridge prepare \
  --recording /operator/explicit/clip.mp4 \
  --sidecar /operator/explicit/reviewed-events.json \
  --consent-ref consent-001 --origin-ref attachment-001 \
  --platform chatgpt-python --exact-game-build PATCH-ID \
  --emit-policy-source
```

The second command prints only bounded, hashed metadata, reviewed event IDs and a **pure advisory** Python mapping. It does not create a new training database or automatically execute the generated code. Up to 512 MiB is hashed in bounded chunks; byte magic must match the declared MP4/MOV/WebM/MKV container. No arbitrary profile scan, background worker, telemetry, source recording export or auto video decoding is performed. The reader does not claim to know video frames or duration.

## Reviewed annotation sidecar

Sidecar `betterinstincts.recording-annotations/v1` example (hash must be the actual inspected SHA-256):

```json
{
  "schema": "betterinstincts.recording-annotations/v1",
  "recording_sha256": "<exact lowercase hex sha256>",
  "episodes": [
    {
      "id": "episode-1", "start_ms": 0, "end_ms": 800,
      "before_ref": "frame-001", "after_ref": "frame-002",
      "scene": "LIVE", "event": "SKILLS_PANEL_OPEN",
      "outcome": "PANEL_VISIBLE", "reviewed": true,
      "review_ref": "operator-review-1", "player_interrupted": false
    }
  ]
}
```

`reviewed` and `review_ref` are **sidecar claims** only, never independent provider proof. An eventual video-decoding adapter must establish frame/time references under the source recording SHA and add genuine reviewer attestations; it cannot use synthetic frame labels to certify live pixels. Unknown player interruption or unreviewed events are excluded. Duplicate IDs, reused before/after frame references, overlapping/out-of-order episodes, source hash mismatch, unknown platform or build fail closed. A stable SHA-256 partition keeps one episode in either training or holdout, never both. Output includes exclusions and a canonical packet digest.

The Brain receives the **bounded reviewed semantic packet**, not raw video or a hidden input trace. `render_advisory_policy` compiles deterministic, sorted training outcomes into a pure `propose(scene, event)` function with no desktop or game effect. This is the first strangler target for each native platform to compare with the heuristic/model decision, evaluate holdout, and promote only independently reviewed regressions.

## Executable platform terminal gate

`betterinstincts.recording_training_bridge.terminal_gate(packet, claimed, provider_reader, source_commit=...)` uses a **fresh injected authenticated provider reader**. If absent, `HOLD: INDEPENDENT_PROVIDER_READER_REQUIRED`. Its caller must wire the reader to the actual provider or installed host; copying a JSON file and claiming `PASS` is forbidden. The checker compares independently returned receipt, recording digest, packet digest, generated code digest, exact game build, source commit SHA, platform, read-only effect class, and observed staging status. It also requires a provider transaction ID and `AUTHENTICATED_PROVIDER_LOOKUP` method. Any mismatch or failed lookup yields HOLD.

A synthetically injected reader in unit tests **tests only the gate logic**. It does not authenticate ChatGPT, the host, or EA. A matching real readback can pass **the recording-training pipeline** only, explicitly returning `gameplay_certified: false` and `control_permit: null`. Native EA gameplay and action/rollback proof require their existing independent owners and are not promoted by this gate.

## Platform convergence contract

1. **Source:** exact source commit and Python test suite; independent merge/readback is recorded separately.
2. **ChatGPT:** explicit conversation-file materialization, consent, hash, reviewed source evidence; provider receipt adapter is not connected in this prototype.
3. **Windows:** exact installed adapter, source hash, operator-selected recording, safe local file handling and a witnessed native host/provider callback; no game input.
4. **Linux/macOS:** equivalent explicit CLI file intake with independent native receipts.
5. **Android/iOS:** platform-owned explicit file-picker/capture and OS sandbox permissions; **not installed or certified** by a Python prototype.
6. **Model/Brain:** deterministic replay + holdout evaluation and independent reviewer disposition; no model-generated code executed as a gameplay effect without separate trust/authority admission.
7. **MoonWake Atlas:** each feature/platform reports independent `SOURCE_TESTED`, `MERGED_READBACK`, `HOST_INSTALLED`, `PROVIDER_RECORDING_READBACK`, `MODEL_EVAL_HOLDOUT` and `GAMEPLAY_LIVE_CERTIFIED`. Platform evidence can advance independently; untested devices are not vetoes of mergeable source.

`contracts/recording-training-bridge.v1.json` owns this adapter's small machine contract. **The global MoonWake Feature Atlas, Brain and Trust Ladder remain cross-product owners**. Their actual consumer wiring is a follow-on, not an assertion that it is already deployed.

## Negative and live certification

Offline: `python -m unittest tests.test_recording_training_bridge -v`. Also run the semantic preflight and native-gameplay authority gates on the feature branch. Repeat the full repository test suite and independent review before merging.

Host/live: supply one actual, consented recording, verify the hash from the provider against the local source, review true frame-based episodes, measure the holdout, execute the trusted platform readback and record an **independent terminal receipt**. Preserve the recording locally according to operator retention policy; no automatic deletion. Never promote tests or a fake callback to real platform/game certification.

## 2026-12-15 — Private Bot Fodder folder for operator-recorded demonstrations

The Bot Fodder runbook at docs/BOT_FODDER.md and contract at contracts/recording-bot-fodder.v1.json describe private intake under the existing BetterInstincts workspace. Use the new folder-probe operation in scripts/chatgpt_recording_bridge.py backed by the existing Google Drive credential-broker transport. It performs bounded metadata-only folder/child readback, never automatic video import or game action. Actual content uses the unchanged explicit inspect/prepare/analyze/coalesce operations; each recording needs independent consent, byte/source provenance and reviewed sidecar before any Brain/Strangler candidate. Source tests and a created folder do not certify per-video, Windows/mobile or Sims live terminal effects.
