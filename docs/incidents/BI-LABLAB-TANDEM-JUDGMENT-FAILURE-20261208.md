# Incident: LabLab tandem / Cursor AFK judgment failure (2026-12-08)

**Status:** RECORDED — process stop + evaluation commit  
**Product:** BetterInstincts LabLab Live household lifecycle  
**Harnesses:** Cursor CreateGoal host, Cursor Task successors, detached `lablab_live_monitor_until_midnight.py`, private `~/.claude-approver` state  
**Operator correction time:** 2026-12-08 ~09:12 ET  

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

- Stopped idle helper `household-sims-live-idle-remasure-wait.py` (pid observed 107584) and confirmed no `lablab_live_monitor` / midnight-reap helpers remained.
- Did **not** kill The Sims process or Cursor itself.
- Recorded this incident + machine-readable failure eval for coalesce/hardening.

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

## Evidence refs (private host; not republished)

- Operator screenshot of paused `BUT WHO AM I?` modal (Bernice; §2,000,245; Sat 8:57 PM in-game) attached to Cursor turn 2026-12-08 ~09:12 ET.
- Prior slice eval: `~/.claude-approver/household-conversation-evaluation-20261208-0000.json` (midnight save MY SAVED GAME 9; 29 CYCLE_OK; funds near-2M).
- Merged Strangler tip: BetterInstincts PR #347 / `a850e85`.

## CHANGED | PROVED | NEXT

- **CHANGED:** Idle remasure wait stopped; this failure eval committed for analysis.
- **PROVED:** Operator relaunch found Live blocked on an unanswered judgment modal with no useful harness activity.
- **NEXT:** Implement modal routing + relaunch latch + proof-ceiling split; keep Cursor closed/updateable without Live depending on chat CreateGoal.
