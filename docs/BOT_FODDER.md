# BetterInstincts Bot Fodder — private recording intake and provider-grounded gates

**Canonical owner:** BetterInstincts #427 (recording intake), #430 (reviewed moment/sequence/route decisions).
**Global Feature Atlas:** existing MoonWake #1014, via BetterInstincts contracts/feature-atlas-betterinstincts.v1.json. No duplicate Brain, Atlas, scheduler, watcher, recorder or content workspace.

## Private Google Drive destination

The owner-only **Bot Fodder** folder is a direct child of the existing owner-only **BetterInstincts — Canonical Workspace**. It is not the preexisting shared The Sims 4 directory. An authenticated Google Drive create, metadata readback and empty child listing established its identity, private sharing and correct parent on 2026-12-15. Exact Drive IDs and all private media remain in provider evidence, not this public repository.

Operator uploads must be deliberate; presence in the folder does not imply consent to extract video content, train models, control Sims or transfer data elsewhere. The folder was EMPTY at the verified provider check.

## Executable source and provider entry points

**ChatGPT Python:** the existing connected Drive provider is a first-class read-only evidence source. Use authenticated Drive lookup to independently read back the *exact* folder, its parent, sharing and children. The connector credentials are NOT a token to pass to a local Python process. Explicitly materialized videos can then be passed to the existing recording CLI; no hidden ChatGPT attachment API is claimed.

**Windows, WSL/Linux and macOS:** use existing betterinstincts.lot_drive_sync.DrivePort with the host's separately approved short-lived credential broker. Run:

    python -m scripts.chatgpt_recording_bridge folder-probe --workspace-id PRIVATE_WORKSPACE_ID --folder-id PRIVATE_FODDER_ID

An approved credential broker supplies BETTERINSTINCTS_DRIVE_ACCESS_TOKEN out of band. The token is never an argument, output, new OAuth client, saved file or account-settings change. No token produces HOLD.

The new folder-probe executes actual read-only Drive metadata and a bounded paginated child list. It checks exact canonical workspace name, exact Bot Fodder name/parent, non-shared metadata, child privacy and parent identity, admissible video extension and MIME, size limit and duplicate child IDs. Output contains only aggregate counts and a digest; it contains no Drive item IDs, original filenames, personal names, raw frames or token. It never downloads, records or analyzes video and does not install a watcher.

**Existing recording workflow remains the sole owner:**

    python -m scripts.chatgpt_recording_bridge inspect --recording PRIVATE.mp4 --consent-ref REF --origin-ref REF
    python -m scripts.chatgpt_recording_bridge analyze --recording PRIVATE.mp4 --sidecar REVIEWED.json --consent-ref REF --origin-ref REF --platform chatgpt-python --exact-game-build EXACT_BUILD
    python -m scripts.chatgpt_recording_bridge coalesce --report ANALYSIS1.json --report ANALYSIS2.json

To study actual videos, choose one explicitly permitted upload and independently bind its provider file identity/parent to complete bytes and source SHA. The folder inventory is never itself proof of raw-video interpretation or reviewed events. Use #430 moment, whole-trial and Pareto decision models; preserve player takeover, full-trial exclusion, training/holdout independence, exact game patch and observed outcomes. Generated code remains pure advisory until existing game-native admission separately succeeds.

## Executable floor-to-finish acceptance

F0: Private Drive storage established; folder creation/readback does not prove video receipt.

F1: Run python -m unittest tests.test_recording_folder_intake tests.test_recording_training_bridge tests.test_recording_decision_models -v, ontology consultation/chronology, native-gameplay decision and inherited CI on the candidate's exact SHA.

F2: Independently verify an actual uploaded recording's private Drive origin, full byte count/content digest, reviewer consent and source identity. Do not accept booleans, screenshot-only guesses or synthetic callback PASS.

F3: Use existing reviewed recording training and decision models to compile deterministic advisory source and independent holdout results. The original terminal_gate and decision_terminal_gate still control actual provider readback.

F4: Project current source/merge/runtime evidence through existing BetterInstincts Feature Atlas and MoonWake #1014; do not clone the Atlas or infer Windows/Android/live proof from ChatGPT Python.

F5: Full Eleventh Gear requires cumulative prior gates, independent reviewer, final-head host effect, native Sims observations and rollback. No automatic game input, OS peripheral changes or protected-save effects.

Negative canaries: wrong/shared workspace, wrong folder or parent, forged child identity/privacy, duplicate IDs, invalid pagination, malicious filename, MIME mismatch, oversize, missing credential broker, unreviewed video, source mismatch and fake terminal authority.

## Native operator handoff

Inspect current GitHub main and source SHA, consult the canonical #427/#430 contracts, reuse the existing DrivePort broker, run the source tests and independently read back only the source you actually selected. Preserve a full private evidence receipt for upload content and reviewed frames. No public raw recordings, frames, personal data, OAuth tokens, automatic sync or gameplay claims. The existing BI-002 gameplay goal remains active and is not displaced.
