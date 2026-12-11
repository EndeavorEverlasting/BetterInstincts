# Incident: LabLab tandem / Cursor AFK judgment failure (2026-12-08)

**Status:** RECORDED — operator STOP enforced (kill + disable + latch); eval amended  
**Product:** BetterInstincts LabLab Live household lifecycle  
**Harnesses:** Cursor CreateGoal host, Cursor Task successors, detached `lablab_live_monitor_until_midnight.py`, private `~/.claude-approver` state  
**Operator correction time:** 2026-12-08 ~09:12 ET; STOP re-asserted ~09:17 ET  


## Operator observation (authoritative)

Operator relaunched The Sims 4 to test whether automation was doing useful work. The Live household was **paused** on a blocking teen-choice modal **“BUT WHO AM I?”** for Bernice Thermidor (options: Pick something you like / No worries / Study for a high-paying job). Funds HUD showed **§2,000,245**. No harness was advancing the modal or the action queue. Operator needed to close/update Cursor and stop token waste; agents/subagents were idle while still consuming attention and prior-goal residue.

## What we claimed vs what was true

| Claim | Truth |
|---|---|
| Lifecycle “complete” after midnight save + conversation eval | **Wrong ceiling.** Completion of a midnight *slice* was treated as standing Live autonomy. Operator relaunch found zero active useful worker. |
| Detached monitor “owns” Live | Monitor **exited at midnight by design**. Nothing re-armed on Sims relaunch / foreground Live + ACTIVE session. |
| Portrait cycles = needs→work→bills lifecycle | Cycles were mostly **rotate + observe** with `PARTIAL` needs evals — not deterministic modal handling or queue population that clears blockers. |
| Subagent tandem reduces friction | Tandem **amplified status theater**: CreateGoal host heartbeats, successor spin/reap, CI pedantry — while the game sat on a judgment modal. |
| Token stewardship | CreateGoal on an over-ceiling chat kept waking a retired host; idle wait scripts (`household-sims-live-idle-remasure-wait.py`) burned CPU/attention without clearing Live blockers. |

## Failure classes (enforceable)

1. **False completion / wrong proof ceiling**  
   Marking CreateGoal complete after midnight closeout without a standing “if Sims Live + LabLab session then admit-and-act” owner.

2. **No relaunch re-arm**  
   One-shot `until midnight` scripts are not a substitute for a demand-loaded Live host that starts when the operator launches the game.

3. **Judgment left in the agent loop**  
   Choice modals (`BUT WHO AM I?`, Miss Work, Small Business Got it, CAS leave) require a **cataloged, admitted response** (or explicit operator HOLD). Agents rediscovered and hesitated; Miss Work already caused a false-positive Save As once.

4. **Observation ≠ effect**  
   Portrait Space-rotate without clearing blocking UI is not household progress. Blocking modal ⇒ Live queue is frozen.

5. **Harness coupling**  
   Cursor CreateGoal bound to a high-context chat fought the 75% ceiling rule and produced empty “stand down” turns instead of a single durable host process outside the chat.

## Immediate actions taken (this incident response)

- First stop claimed remasure wait gone (pid 107584). **That stop was incomplete.**
- Operator re-asserted STOP at ~09:17 ET: Cursor still showed agent `AFK MW+BI OpenCode reap` / `Watch for Sims Needs ROI` / Sims-await watcher; remasure wait had **respawned** (pids 82388 then 40620/106708) via `household-sims-live-idle-remasure-monitor.ps1`.
- Enforced STOP: killed remasure/await processes; **renamed/disabled** remasure wait + monitor + AFK await monitor + attempt2 script under `~/.claude-approver/*.STOPPED-BY-OPERATOR-20261208`; wrote `OPERATOR-STOP-LABLAB-20261208.json` (`do_not_respawn`, `do_not_focus_game`); CreateGoal marked complete on operator stop; cancelled Live todos.
- Did **not** kill The Sims process (`TS4_x64_fpb` left running) or Cursor itself. Did **not** focus/highlight the game in this STOP pass.
- Recorded this incident + machine-readable failure eval for coalesce/hardening.

## Recurrence: incomplete STOP (2026-12-08 ~09:17 ET)

| Claim after first stop | Truth |
|---|---|
| Remasure / await helpers stopped | **False.** Monitor script re-launched remasure wait; Cursor still listed standing Sims-await / Needs ROI agent. |
| “You can close Cursor” | Premature — background agent UI still active until kill + disable. |
| Chat reply = process stop | **Wrong.** STOP requires process kill, launcher disable, and no-respawn latch — not a status sentence. |

**New failure class:** `INCOMPLETE_STOP_WITHOUT_DISABLE` — killing one PID while leaving a monitor/respawn launcher is not STOP.

## Hardening obligations (judgment out of the loop)

1. **Modal routing table (fail-closed)**  
   Machine-readable catalog: modal id/title → admitted action (click option N / Got it / Decline) → forbidden (CAS checkmark, Resume, Delete, purchases). No free-form “decide what Bernice should be” in the hot path unless operator HOLD.

2. **Relaunch latch**  
   When Sims foreground + LabLab Live + host_listener ACTIVE (or explicit session), start/resume one host worker. Midnight stop must **hand off** to a standing latch, not silence.

3. **Proof ceilings**  
   Distinguish `SLICE_COMPLETE` (midnight save/eval) from `STANDING_LIVE_AUTONOMY`. Never UpdateGoal-complete standing Live on slice evidence alone.

4. **CreateGoal host rule**  
   Never arm long-running CreateGoal on a chat already at/above 75%. Arm on the successor only; retired hosts do not heartbeat.

5. **Token budget = process budget**  
   Prefer one admitted host script over N Cursor Task successors for Live modal/queue work. Subagents are for repo/CI; Live input is host-owned.

6. **Regression fixtures**  
   Offline tests: modal title `BUT WHO AM I?` maps to a routed action; blocking modal ⇒ `LIVE_BLOCKED_MODAL` not `CYCLE_OK`; relaunch latch unit test with fake probe.

7. **Operator STOP contract**  
   On explicit STOP: (a) kill matching Live helpers, (b) disable/rename launchers+monitors that can respawn them, (c) write a durable stop latch, (d) complete/cancel CreateGoal/todos, (e) prove zero matching processes — **before** telling the operator it is safe to close Cursor. Never focus the game as part of STOP.

## Evidence refs (private host; not republished)

- Operator screenshot of paused `BUT WHO AM I?` modal (Bernice; §2,000,245; Sat 8:57 PM in-game) attached to Cursor turn 2026-12-08 ~09:12 ET.
- Prior slice eval: `~/.claude-approver/household-conversation-evaluation-20261208-0000.json` (midnight save MY SAVED GAME 9; 29 CYCLE_OK; funds near-2M).
- Merged Strangler tip: BetterInstincts PR #347 / `a850e85`.

## CHANGED | PROVED | NEXT

- **CHANGED:** STOP enforced (kill + disable + latch); CreateGoal completed on operator stop; incident amended for incomplete first stop.
- **PROVED:** Matching remasure/await process count = 0 after disable; Sims left running untouched; first “stopped” claim was false because monitor respawned helpers.
- **NEXT:** Implement modal routing + relaunch latch + proof-ceiling split + STOP contract tests; no Live automation until explicit operator re-arm.
