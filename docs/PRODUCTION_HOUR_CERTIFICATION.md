# BetterInstincts — production-hour native Windows live certification

**Operator objective (2026-12-02):** Run The Sims 4 in production mode on the
Windows game host, load the game's **most recently played save**, let an admitted
BetterInstincts agent play for **60 actual active-play minutes**, then make a
**different new save** with in-game **Save As**. Evaluate the experiences,
repair missing code, test, and integrate safe improvements through MoonWake's
Sixth Gear. This is NOT the historical Video Gaming offer / oldest-development-
save BI-002 run, and it does not supersede that separate certification.

**Windows entrypoint:** `Start-BetterInstincts-Production-Hour.cmd`, or from
the existing verified checkout `py -3 -m scripts.production_hour_certification`.
`--print-handoff` displays the actual task and read-only game-process
inventory without spawning an agent. The dispatcher reuses
`scripts.continue_certification.evidence_checkout`,
`installed_codex`, and `checkout_dispatch`. It does not install Codex,
change its permissions, open a game, acquire input authority, or create a
game-save file. This source-only entrypoint is not a gameplay test.

## Execute the game session on the admitted Windows host

1. Read `AGENTS.md`, `docs/AGENT_OPERATING_RULES.md`, `docs/ONTOLOGY.md`,
   `docs/DOCTRINE.md`, `docs/LEDGER.md`, `docs/PROMPT_INVOCATIONS.md`,
   `docs/FIRST_RUN.md`, `docs/LIVE_CERT.md`,
   `contracts/save-policy.v1.json`, and current existing host receipts.
   Recover MoonWake's current Sixth Gear prompt identities through its actual
   prompt catalog. Keep one desktop/game writer and the original running game.
2. Observe the game process by PID **and creation time** plus installed binary,
   exact full patch, scene, in-game household roster and current player input.
   If Sims is not running, use the existing *production profile* launcher:
   `py -3 -m scripts.play --profile-launch --json`. Read its receipt and
   reconcile the first failed gate; do not launch another copy if already
   running. Host security, Windows runner, game patch and installed native
   responder must be independently verified, not inferred from repository CI.
3. Resolve the game's **most recently played** save via the *in-game* observed
   menu catalog and the existing production route, not save-file timestamps.
   Do not fall back to the oldest disposable lab save. Automatic access to a
   protected, unknown or unapproved save is prohibited. If latest is protected,
   leave it to the player to open that save in-game; then adopt the freshly
   observed scene and save identity without editing any source slot. If
   protected save cannot be opened under existing operator/game authority,
   preserve the session and report that exact gate. Do not invoke Resume.
4. Bind one actual process + build + save + household + native controller
   session. Record a private, bounded start receipt. Run a monotonic
   **3600-second ACTIVE gameplay** accounting period. Include only fresh
   independently observed, unpaused Live Mode intervals under the same
   admitted session; exclude loading, menus, pause, human takeover, unknown
   timestamps and unobserved gaps. A wall-clock sleep or an agent session
   staying open for an hour cannot prove active gameplay. Persist bounded
   checkpoints (e.g. at meaningful state transitions) for recoverability,
   not per-frame logging. Yield to the player on every input conflict.
5. For each agent-owned decision, retain its semantic goal, before state,
   two-source scene/target and player/queue admission, native response/effect,
   independently observed after state, and outcome/unknown status. Never
   reissue an effect when its outcome is uncertain. Note spontaneous autonomy
   separately from BetterInstincts-owned dispatch. Preserve all six needs,
   income/skill progression, personality, playfulness and direct player
   orders; no unauthorized Build/Buy changes, OS configuration, EA Connect or
   unbounded image collection. A native responder gap is an engineering
   finding, not authority to blindly click game HUD controls.
6. At the end of **at least 3600 verified active seconds**, enter the
   in-game **Save As** flow under current scene/input permits, create a
   **new, unique** destination and verify the distinct target identity
   through actual game UI readback. **Never overwrite, delete, migrate or
   manipulate the original save files** (including `Slot_00000007`).
   Distinguish `SAVE_AS_REQUESTED`, `SAVE_AS_DISPATCHED`,
   `SAVE_AS_OBSERVED`, and `SAVE_AS_VERIFIED_DISTINCT`.
   Unknown or duplicate destination means STOP and reconcile, not a second
   blind write. Keep private names/slot IDs out of public source and issues.

## Evaluate, build, verify and converge

Use `scripts.live_cert` for relevant baseline/modified/rollback evidence
without inflating its BI-002 hunger-specific metrics into certification of the
production hour. Create a separate bounded private production-hour summary
with real active elapsed time, patch, session identity, new-save proof,
agent-control duration, observed actions, interventions and adverse outcomes.
A numerical advisory cannot substitute for in-game evidence.

Cluster verified failures by first source owner: launcher/catalog and household
binding; native responder/queue; goals and needs; scene/target uncertainty;
human takeover; long-duration continuity and native runtime; Save As; and
session/evidence accounting. For every actionable gap, use
`NATIVE_RESPONDER_GAP` and `scripts/seam_closure.py` where applicable and
give one falsifiable before/after regression. Avoid duplicated defect lanes.

Use the current MoonWake invocation catalog for the Sixth Gear:
**P141** selects an evidence-backed opportunity; **P95** designs the owning
call stack; **P82** prototypes and measures; **P08** independently proves real
behavior; **P07** implements and tests; **P124** reviews structural clarity.
Use Closers for independent reconciliation and authorized integration.
Create `contracts/consultations/` evidence before behavioral changes; use
`python -m scripts.semantic_preflight`, relevant doctrine/ontology/safety
validators, focused tests and exact-head review. One task branch per writer.
Source-only improvements may land on main after required checks; live-effect
claims remain unverified until new native host observations. BI-002's hunger
5+5 and rollback gate remains independently open until its own criteria pass.

**Completion receipt:** separately report
`SOURCE_IMPLEMENTED`, `SOURCE_TESTED`, `PR_MERGED`,
`HOST_AGENT_DELIVERED`, `GAME_LAUNCHED`, `LATEST_SAVE_LOADED`,
`ACTIVE_GAMEPLAY_SECONDS`, `SAVE_AS_VERIFIED_DISTINCT`,
`EVALUATION_REVIEWED`, `NATIVE_GAP_REPAIRED`, and
`REPAIRED_GAMEPLAY_RETESTED`, each with actual evidence. Missing host
access is `BLOCKED_LOCAL_GAME_ACCESS` for those game dimensions only;
continue independent source work instead of misreporting a complete run.
