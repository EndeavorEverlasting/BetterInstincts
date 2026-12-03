# 2026-12-03 production certification spawn-storm incident (open)

## Operator outcome / source priority

The objective was production live certification: one Sims session, autonomous
play, distinct Save As, verified graceful exit and eligible host-proven merges.
Run 85cef02f5fef4d01a5d3c082dd20ee98 did NOT meet that objective.

The uploaded EVALUATION.md describes hundreds of recursive
TS4_x64.exe / TS4_x64_fpb.exe processes after launch attempts,
force-cleared for host safety. PR #340 at merge SHA
9bece544db0c961db4a636597ef894caf73dc65e detected storms AFTER
dispatch, but was not retested on a stable host process.

**Operator firsthand correction:** automated process cleanup was insufficient.
The operator manually closed the remaining main game. This was absent from
the agent's report; it was NOT a proven graceful automation exit.

The incident mentions Game/Bin/winmm.dll with ProductName "EA Emulator".
Causation is UNKNOWN. Do not remove or alter install-local binaries based
on this observation.

## P94 protected behavior ledger

| Control | Expected result | Boundary |
| --- | --- | --- |
| No latch, clean host | Existing single-process Play remains eligible | Host-unverified |
| Postdispatch storm | Durable stop, no retry/adoption | Regression target |
| Repeated launch | Refusal before new game process | Persistent latch |
| Running Codex | Poll stop; terminate agent job only | Win32 host-unverified |
| Corrupt/symlink marker | Fail closed without evidence erasure | Regression target |
| Operator game close | Record operator takeover, not graceful agent exit | Host receipt open |
| Saves | Never overwrite originals or kill game in stop operation | Protected invariant |
| Rearm | Standing `--operator-confirmed` + stable zero/one process snapshots; game exit not required | Explicit step |
| SPAWN_STORM quiesce | Reviewed `scripts.storm_quiesce` may terminate only Sims images while latch reason is SPAWN_STORM; leave STOPPED; write receipt | Host-proven 2026-12-03 |
| Loaded EA mod | Do not claim native quiescence without independent responder ACK | OPEN |

## Practical call stacks and proof

BEFORE: production-hour -> Play native start -> executable dispatch -> post
launch storm detection -> blocked -> operator cleanup. A Windows Job
protects Codex descendants only; Sims is launched outside the Job.

P94 source candidate: emergency CMD -> scripts.activity_control durable marker
-> smart_start launch preflight -> production-hour preflight ->
windows_agent_job polling cooperative stop.

This controls cooperating automation only. It neither shuts down Sims nor
guarantees an already-loaded, uncoupled EA mod has stopped. Other independent
harnesses must explicitly honor the stop interface.

The Windows game host remains eligible for a fresh, bounded live certification:
perform offline fault injection first, launch at most once per invocation,
observe stable exact process identity, and stop without retry on anomaly.
Do not require Linux or permanently prohibit Windows host launch. Full
gameplay certification remains NOT CERTIFIED.

## Follow-on independently provable gates

1. Native exact-build mod quiescence/no-op safe-mode with fresh responder ACK;
   no speculative in-game unload mechanism.
2. Other harness stop adapters, per-agent lease revocation and ack readback.
3. Bounded process-family tracking, one-attempt launch budget and sustained
   stability before adoption.
4. Fault injection at process counts 2, 3, 4, 33 and 100+, inventory errors,
   PID reuse, operator closure, orphan children and repeated stop/reset.
5. Explicit OPERATOR_MANUAL_TERMINATION event separate from native graceful
   exit, save verification and mod-quiesced status.

## 2026-12-03 host quiesce measurement (agent-executed)

After native-start latched `SPAWN_STORM` on receipt
`39e0054b650040fc8fe7b1630a215269` (12 observed images), the storm continued
growing while cooperating automation remained STOPPED. Operator-authorized
quiesce via `Stop-BetterInstincts-Automation.cmd` → `scripts.storm_quiesce`
then observed **337** `ts4_x64.exe` PIDs and terminated them to **0**.
Durable latch remained `SPAWN_STORM`/`STOPPED`. Receipt:
`dist/game-host/storm-quiesce/quiesce-1796316035.json`.
Reaffirmation receipt `quiesce-1796316374.json` reported
`STORM_ALREADY_ABSENT` with after_count=0 while latch remained
`SPAWN_STORM`/`STOPPED`.

Deterministic mechanisms retained:
1. Emergency stop still never kills; SPAWN_STORM quiesce is a separate path.
2. Prefer `taskkill /PID /F` (single PID). `/T` tree kills can hang on broken
   EA/feature-preview process graphs.
3. Exact-identity CIM inventory must tolerate large storm counts; otherwise
   the host reports `PROCESS_INVENTORY_UNAVAILABLE` while hundreds of images
   keep spawning.
4. "Already running" EA dialogs are symptoms of multi-instance storm, not
   proof of a healthy single session.
5. Ontology consultation must land in a parent commit before any behavior
   mutation; same-commit consultation+code fails CI chronology.

This incident note does not authorize game process effects outside an active
`SPAWN_STORM` latch and reviewed quiesce entrypoint.

## 2026-12-03 — P94 bounded rapid spawn-storm watcher (source candidate)

The earlier containment path discovered storms *after* a synchronous Windows
native launch could block. New canonical `scripts/storm_watchdog.py` is wired
around launch **and** the supervised agent session. It prefers native read-only Win32 ToolHelp32
snapshots at a nominal 250 ms cadence, with bounded tasklist fallback
(two-second timeout) if native census fails;
actual Windows detection latency must be measured, not inferred from cadence.
A 2+ Sims-image count or game PID churn triggers the durable `SPAWN_STORM`
stop latch. At 4+ images across two fresh snapshots, an owned run that began
with **zero Sims images** may trigger the already-approved Sims-only quiesce.
An existing player Sims session is monitored for stop, but is **never**
automatically terminated by the watcher.

Storm cleanup uses bounded groups of at most 32 inventoried Sims PIDs in
`taskkill /PID ... /F`, never `/T`. Quiesce revalidates the storm latch before
each group, never relaunches or clears STOPPED, and reports partial/unknown
outcomes separately. A bounded five-second containment tail handles storms
that grow just after an early production hold. The watcher does not install
an always-on service, seize the desktop, modify saves, or claim native-mod ACK.
Synthetic counts 2, 3, 4, 33, 100, 337 and sensor/fault paths are owned by
`tests/test_storm_watchdog.py` and `tests/test_storm_quiesce.py`. Native
Windows response time, autonomous host activation, Save As and graceful
exit remain separate certification gates under issue #343.

## 2026-12-03 — Independent P94 review: timeout and cleanup correctness

The rapid watchdog uses a 4,200-second maximum, and the production runner
passes the one-hour agent budget plus a 480-second startup/shutdown allowance.
The monitor deadline is anchored to the **original prelaunch baseline**, not
to worker scheduling. If the deadline expires while the session is active,
the watchdog persists an `AUTOMATION_FAILURE` stop and an explicit
`WATCHDOG_RUNTIME_DEADLINE_STOPPED` event, never silently dropping coverage.

The separate approved storm-only quiesce now has a **120-second aggregate
termination budget**. A non-daemon containment worker and a 150-second
bounded join ensure the process cannot abandon in-flight Sims-only batches
before the cleanup finishes; exhaustion leaves STOPPED and reports
`STORM_QUIESCE_BUDGET_EXCEEDED` with last observed remaining count,
never a fabricated zero. This corrects independent PR #346 P1/P2 review
findings. CI tests for an expired watcher and partial cleanup are
source-level proof only; actual Windows response/cleanup timing is a
separate #343 host receipt.

## 2026-12-03 — Automatic cleanup additionally requires owned launch dispatch

A zero-Sims baseline does not alone prove that a later Sims process is
agent-owned. An unrelated player may start Sims concurrently. The rapid
watchdog's auto-quiesce gate therefore additionally needs the one native
production dispatch seam to call `note_owned_launch()` after the zero-process
preflight and before its one supervised start. Without this token, watchdog
alerts and latches STOPPED but never kills the player's game. A preexisting
player game never obtains this token. Synthetic regression coverage now
includes the player-launch-after-empty-baseline race.
