# BetterInstincts — production play, new Save As, and graceful shutdown

**Operator objective updated 2026-12-02:** On the Windows game host,
use BetterInstincts in production mode against the most recently played
Sims 4 save, autonomously play and collect real experiences, create a
**distinct new in-game Save As**, and **close The Sims 4** so it is not
running needlessly while the operator is away. Evaluate real outcomes
and repair deterministic/native gameplay code; keep integrating
host-validated improvements through MoonWake's Sixth Gear and Closers.

**Crucial separation:** The **agent** has a hard **60-minute wall-clock
maximum** (token/cost protection), and a **30-minute minimum of meaningful
engineering/play-observation attention where safe, reachable work exists**.
Do not pad attention with idle time or fabricated actions. The one-hour
limit is **NOT** a mandate to play for 3600 game-active seconds. Gameplay
runtime is its own evidence dimension. Repository-native reusable logic
may improve across successive sessions without unlimited model tokens,
unbounded polling, or unattended game operation beyond the admitted run.
Finish Save As and shutdown before the agent's deadline, ideally reserving
the final portion of the run for preservation/reconciliation.

This is distinct from the older Video Gaming preference / oldest
lab-disposable BI-002 developer certification. Preserve its own gates.

## Emergency stop — independent of game Save As and Quit

WINDOWS PRODUCTION LIVE CERTIFICATION IS SUPPORTED: the existing documented
native launcher remains available on the Windows game host. The dispatcher
may adopt one stable existing process or launch ONCE through the Windows
native-start path, then observe stable exact process identity. A detected
storm, unsafe inventory, or failed launch latches emergency stop and forbids
recursive retry. There is NO general adopt-only rule and Linux hardware is
NOT required to certify a Windows game feature. Runtime-specific tests must
run where their functionality actually exists.

The emergency CMD tries the Python stop control and falls back to the standalone
PowerShell Stop-BetterInstincts-Automation.ps1 if Python cannot run. Both
write the same bounded durable stop marker; neither closes Sims or proves
quiescence of an already-loaded game mod.

Run Stop-BetterInstincts-Automation.cmd from the existing Windows checkout
to persist a stop request for cooperating automation, even while Sims or the
Codex worker is still active. The underlying portable CLI is:
py -3 -m scripts.activity_control stop
py -3 -m scripts.activity_control status

Production launch admission and the supervised Codex job poll this latch.
A detected launch storm persists STOPPED, preventing another dispatch. The
stop never kills Sims, writes saves, changes Windows settings, or proves native
EA mod quiescence. The independent native mod no-op/quiescence handshake is
an OPEN game-host gate. Human operator closure must be reported as such.

Rearm is not automatic. An authorized operator or standing-authority Windows
agent may use:
py -3 -m scripts.activity_control reset --operator-confirmed
The reviewed `--operator-confirmed` flag is the confirmation; no second
TTY/typed-phrase prompt is required. Reset still requires two matching fresh
Windows Sims process inventories with zero OR one stable exact game process.
The game need not be closed just to reset cooperating automation. Repeated
retries, alternate TS4 binaries, untrusted process inventory, or an invalid
stop marker must not silently release the hold.
After explicitly resetting an observed incident stop, the Windows host can
execute a fresh bounded production certification. Prove source regressions
and validate the actual host launch and process controls; no automatic retry
or replay of a failed dispatch is permitted.
Incident reference: docs/incidents/BI-PRODUCTION-SPAWN-STORM-20261203.md.

## Operator-facing entrypoint and modes

From the existing verified Windows checkout:

```powershell
.\Start-BetterInstincts-Production-Hour.cmd
# Equivalent when Python 3 is already configured:
py -3 -m scripts.production_hour_certification
# Read-only task/host inspection, no agent:
py -3 -m scripts.production_hour_certification --print-handoff
```

Before dispatch, the active BetterInstincts Play profile must have
`launch.mode = production`. The entrypoint verifies this read-only and
refuses a developer-mode profile without changing local preferences.

The entrypoint checks that the checkout and installed Codex binary are
valid, acquires the existing certification dispatch lock, and gives one
Codex child the executable task and a **unique per-run private receipt**
under `dist/game-host/production-hour/<run_id>.json`. Codex and its child process tree are assigned to a separate Win32 Job Object
before the worker resumes and receives its task. The agent process tree has a
hard 3600-second timeout; the original Sims game is launched/adopted **outside**
that Job Object. A game PID appearing inside the agent Job Object is an
immediate protection hold, not a reason to kill Sims. The source-only Job
Object logic still needs independent Windows testing with the actual installed
Codex shim. It does not silently broaden Codex permissions
or install a scheduler, launcher, game, mod, driver or system setting.
Agent exit, source completion, game changes and shutdown are separate
proofs. Current game/bridge observations must be recovered from the
actual Windows process and active save, not this document.

## One admitted production gameplay session

1. Refresh the BetterInstincts main/head and other writers; read
   `AGENTS.md`, `docs/AGENT_OPERATING_RULES.md`, `docs/ONTOLOGY.md`,
   `docs/DOCTRINE.md`, `docs/LEDGER.md`, `docs/PROMPT_INVOCATIONS.md`,
   `docs/FIRST_RUN.md`, `docs/LIVE_CERT.md`, and
   `contracts/production-certification-lifecycle.v1.json`. Recover the
   exact MoonWake prompt registry and validated host capability.
2. Adopt one stable Sims process, or launch once on the Windows game host and verify stable process identity
   **production** through `py -3 -m scripts.play --profile-launch --json`.
   Bind exact executable, PID plus creation ticks, full game patch,
   household/portrait roster, scene and installed native responder.
   Read and repair the first actual startup gate, never start competing
   desktop controllers or claim source/CI as native proof.
3. Resolve **most recently played** via fresh in-game save catalog.
   Never infer from filesystem timestamps or quietly switch to the
   oldest developer save. A protected/unknown/latest personal slot
   cannot be auto-loaded: the player may open it through the supported
   game UI; only then adopt its actual session, and do not overwrite it.
   The user's general improvement authorization is NOT authorization
   to overwrite original saves or disable human-first control.
4. Run bounded productive gameplay and evaluate decisions against all
   needs, income, skill progression, relationships, personality and
   player intent. Classify each actual **native** action separately
   from ordinary EA autonomy or an agent's proposed but unperformed
   action. Preserve fresh game-scene/target, effect-admission, queue
   ownership, before/after native evidence and unexpected outcomes.
   Human activity in any application suspends effects, while trusted
   read-only analysis may continue. Never steal focus, cancel player
   orders, perform unauthorized Build/Buy, change peripherals or
   trigger EA Connect. Recover once from known blockers; uncertain
   effects require observed reconciliation before any retry.
5. Reserve adequate agent time to finish the run. Use the in-game
   **Save As** procedure to create a **unique new destination** and
   verify from the actual game that its slot/title differs from the
   loaded source. Do not use normal Save, overwrite, file copy, direct
   save-file editing, or a protected slot such as `Slot_00000007`.
   Record separate pre/post evidence refs; a click acknowledgment
   does not verify a save. Return to the in-game MAIN_MENU and request a
   fresh exact-process native save catalog through the **existing pinned
   StartupBridge**, never manually manufacture one. After Save As, execute:

   ```powershell
   py -3 -m scripts.production_native_catalog --run-id "<run ID>" --context "<existing private production startup context>"
   ```

   The command reads the in-game Save inventory through the reviewed native
   bridge and writes a bounded private `<run_id>.catalog.json`, validating
   patch, process, source, scene and capture. It never reads or modifies raw
   Sims saves. Confirm both the original and distinct new save slots/titles
   are present with an independent capture reference. If the native bridge
   cannot observe the exact build or the menu, retain the game and report
   `NATIVE_CATALOG_BLOCKED` rather than forging proof.
6. **After verified new Save As, shut the game down.** First prefer the
   current installed **native Sims Quit/Exit** operation if it has
   a verified exact-build, player-first path and can independently
   observe process exit. Otherwise, the reviewed Windows
   `scripts.production_graceful_exit` can issue **one** scoped
   `WM_CLOSE` to the exact foreground Sims process only after
   the independent game catalog check and two fresh
   15-second idle probes and the canonical exclusive game/desktop lock:

   ```powershell
   py -3 -m scripts.production_lifecycle --receipt "<run private JSON>"
   py -3 -m scripts.production_graceful_exit --receipt "<run private JSON>" --catalog "<fresh native catalog JSON>" --execute
   ```

   The alternate exit sends no keyboard/mouse input, never force-kills
   a process, and waits for **OS-observed game-process absence**.
   Missing fresh native catalog, a pending Quit confirmation, failed Win32 request, game-replacement
   PID, recent player input, unverified save or ambiguous foreground
   produces a **safe hold**, not a blind repeat or forced shutdown.
   Game remains open rather than discarding progress if the save
   could not be proved. Record unresolved shutdown as a high-priority
   native responder defect; never label the hardware-safe endpoint
   successful until process exit is observed.
7. Assess the run receipt; separately retain actual agent duration,
   evidenced meaningful-work intervals, game-active intervals,
   native effects, player interruptions, unique Save As proof,
   exact shutdown and any native gaps. `scripts.production_lifecycle`
   validates structure and ordering only; it is not the independent
   source of image, game or save truth. Never convert a claimed
   event into authoritative game proof without native readback.

## Engineering feedback and routine host-proven merging

Close the loop after every observed failure: group by existing
native/semantic owner, reproduce, build a small regression, and
implement in an isolated branch. The consultation under
`contracts/consultations/` is mandatory before source mutation;
run `python -m scripts.semantic_preflight`, focused tests,
existing ontology/doctrine/human-first checks and independent
review. Preserve unrelated PR branches and old certifications.
BI-002 hunger's separate 5+5 A/B, rollback and reviewer gate
remains open until its actual game evidence passes.

The operator has standing merge authority for **routine bounded
improvements that actually function on the game host**. Do not
keep asking permission for every safe validated source fix.
MoonWake should automatically merge exact-head reviewed code
when fresh same-revision native behavior **and a protected control**
are observed, relevant source tests pass, no active HOLD or owner
collision exists and provider branch protections are satisfied.
A GitHub runner failure with **zero executed test steps** is
infrastructure uncertainty, not an executed failing product test;
independently verified host/local tests can satisfy source evidence
where branch policy allows. Real failing tests, policy violations,
uncertain effects or missing host proof still block an unqualified
merge claim. Merge is provider-confirmed and mainline-read back,
not inferred from one successful action.

Use the MoonWake current catalog and the product's domain
delegates: Sixth Gear P141 → P95 → P82 → P08 → P07 → P124,
then Closers P83/P03/P141/P124/P04 to reconcile, verify and
integrate. Continuous improvement means repeatable bounded
code-owned workflows with durable event learning, not a
permanently burning Codex or foreground Sims process.

**Finish receipt:** independently track `SOURCE_IMPLEMENTED`,
`SOURCE_TESTED`, `PR_MERGED`, `HOST_AGENT_DELIVERED`,
`LATEST_SAVE_SELECTED`, `GAMEPLAY_OBSERVED`,
`AGENT_FOCUSED_SECONDS`, `AGENT_WALL_SECONDS`,
`SAVE_AS_VERIFIED_DISTINCT`, `GAME_PROCESS_EXIT_OBSERVED`,
`EVALUATION_REVIEWED`, `NATIVE_FIX_RETESTED` and
`HOST_PROVEN_MERGE`. Never report success just because
Codex returned 0 or a GitHub PR became mergeable.

## Already-authorized Cursor dispatch (no PR submission form)

Once the updated project hook is active, Cursor can run `Start-BetterInstincts-Production-Hour.cmd` or `py -3 -m scripts.production_hour_certification` directly, without an additional approval prompt. The wrapper no longer pauses for input. `--print-handoff` remains read-only. If an external harness still blocks execution, classify that actual provider gate; do not misrepresent it as a missing operator decision. Read the unique run and native Save As/exit receipts independently before certifying production gameplay. All player-first and original-save protections remain intact.
