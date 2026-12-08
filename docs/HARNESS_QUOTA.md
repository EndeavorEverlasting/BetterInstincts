# BetterInstincts autonomous fleet: operator power and token budget

**Owner:** [#353](https://github.com/EndeavorEverlasting/BetterInstincts/issues/353); native stop [#343](https://github.com/EndeavorEverlasting/BetterInstincts/issues/343); upstream cross-harness policy [MoonWake #973](https://github.com/EndeavorEverlasting/Moonwake/issues/973) and capacity successor [#869](https://github.com/EndeavorEverlasting/Moonwake/issues/869).

## ON/OFF is operator authority, not a schedule timeout

- **OFF:** Run `Stop-BetterInstincts-Automation.cmd` from the Windows checkout, or `python -m scripts.activity_control stop`. A persistent ignored `dist/game-host/activity-stop.v1.json` marker denies cooperating execution; an existing supervised Windows agent Job polls the marker and shuts down its **agent** process tree without touching Sims. An acknowledgement alone is not proof that every unrelated/external agent, hosted session or mod has stopped. Verify each native adapter in #343. Closing the Cursor GUI is **not** a substitute for the marker and is not independent proof of provider cancellation.
- **ON:** **Only the operator** invokes `Start-BetterInstincts-Automation.cmd` from Windows Explorer. It calls the existing `scripts.activity_control reset --operator-confirmed` path, subject to two matching zero-or-one Sims process snapshots. ON **does not start Sims, change settings, send prompts, launch an agent, or reauthorize a protected effect**. Deliberate existing authorized launch/dispatch must still be used. Cursor's pre-effect hook explicitly refuses agent-driven rearm.
- **Indefinite runtime:** Once deliberately enabled, there is **no arbitrary days/weeks/months cap** on the fleet. Provider fresh-usage checks, user interruptions, host safety, actual subscription limits and explicit OFF remain independent gates. A fresh status read does not imply a new spend or runtime lease.
- **Priority:** OFF > native safety/HOLD > fresh authorized provider capacity > dispatch. OFF never triggers successor rotation. An external harness ignoring the checkout marker requires its own trusted cancellation adapter; source code is not OS- or provider-wide enforcement.

## Windows user-wide OFF across cooperating worktrees

The operator's OFF button must not be limited to the single checkout in which it was clicked. Windows stop now writes a dedicated shared `%LOCALAPPDATA%\\BetterInstincts\\control\\activity-stop.v1.json` **before** the legacy `dist/game-host/activity-stop.v1.json` marker. Every updated cooperating checkout's `scripts.activity_control.status` and active Cursor project hook check the shared marker, including other worktrees, while preserving older local markers. PowerShell fallback writes both when Python is unavailable. The shared path is app-specific and user-specific, never an OS-wide process kill.

Operator-only ON validates two stable native Sims process snapshots, removes its checkout marker first and the shared marker last. It cannot erase another checkout's legacy marker, a corrupt marker, or an environment STOP; older checkouts and independently managed agents still need their own native checks. `LOCALAPPDATA` must be present for user-wide coverage; absence is only checkout-local stop and **cannot** be reported as global quiescence.

This source code does not scan Windows processes, kill detached watchers, or cancel an already-running provider request; #343/#353 require independent multi-worktree, Cursor app-closed and adapter proof. An explicit operator STOP persists until rearm; do not auto-rearm from reset timestamps, scheduler ticks, helper recovery, or a different harness.

## 60% used: native token-quota evaluator, not Sims household budget

`scripts/harness_quota.py` owns typed, read-only selection for AI harness **provider usage**, separate from `betterinstincts/budget_eval.py`, which governs Sim household money.

- The source is a host-private snapshot under `dist/agent-control/` with `betterinstincts.harness-quota/v1` shape. Each pool includes an opaque provider identity, measured `used` and `limit` in **the same unit**, source `NATIVE_PROVIDER_READBACK`, a real source reference and a timestamp **fresh within 5 minutes**. Screenshots or model prose alone do not attest live native usage.
- **Any active origin pool at >=60% consumed** yields `TRANSFER_CANDIDATE` to a different compatible, eligible, below-threshold **distinct quota pool**. At less than 60%, `CONTINUE_CANDIDATE`. After 60%, no valid successor gives `WAIT_CAPACITY` rather than exhausting the origin or quietly falling into paid on-demand usage. Unknown/stale/contradictory telemetry yields `WAIT_EVIDENCE`.
- Deterministic priority selection supports multi-harness rotation but returns **`dispatch_authorized:false` always**. It does not fetch quotas from Cursor/Claude/Codex/AGY/OpenCode or actually perform a provider handoff. MoonWake's existing trusted broker must authenticate real provider telemetry, compatible roles, exact original parent checkpoint, actual account authorization, locality/privacy and no-purchase conditions, recheck OFF immediately before launch, then observe a real successor acknowledgement. Cloud transitions need MoonWake's separate cloud admission; a self-authored manifest cannot grant one.
- Once a job has transferred, the origin must not restart itself on a reset or app reopening. Native broker activation and per-provider Windows proof remain on #353 and MoonWake #973/#869; do not claim them from synthetic fixtures.

### Read-only local inspection

```powershell
python -m scripts.activity_control status
python -m scripts.harness_quota status
python -m scripts.harness_quota evaluate --snapshot dist/agent-control/snapshot.json
python -m unittest tests.test_harness_quota tests.test_operator_boundary tests.test_activity_control -v
```

Example **shape only** (not an actual authenticated provider report):

```json
{
  "schema": "betterinstincts.harness-quota/v1",
  "parent_ref": "issue:BetterInstincts#353",
  "role": "repo-engineering",
  "current_harness": "cursor",
  "pools": [
    {"harness":"cursor","pool_id":"cursor-models","used":60,"limit":100,
     "unit":"quota_units","observed_at":"2026-12-08T14:30:00Z",
     "evidence_class":"NATIVE_PROVIDER_READBACK","evidence_ref":"native:provider-report-12345"},
    {"harness":"opencode","pool_id":"opencode-pool","used":10,"limit":100,
     "unit":"quota_units","observed_at":"2026-12-08T14:30:00Z",
     "evidence_class":"NATIVE_PROVIDER_READBACK","evidence_ref":"native:provider-report-67890"}
  ],
  "candidates": [
    {"harness":"opencode","roles":["repo-engineering"],"pool_ids":["opencode-pool"],
     "priority":0,"execution_location":"local-host","cost_mode":"FREE",
     "identity_evidence_ref":"host:verified-eligibility-12345","work_authorized":true}
  ]
}
```

The example's `NATIVE_PROVIDER_READBACK` string is a claimed field, not an actual signature; it remains advisory until the broker independently attests the source. Keep native account identifiers, secrets, full transcripts, raw usage snapshots and local process IDs in ignored private host state, not in Git.

## Verification dimensions

Synthetic unit tests cover OFF, exact 60%, under-threshold, distinct and shared pools, no-cost fallback, stale evidence, reset, indefinite ON, private snapshot path and lack of provider permission. GitHub merge/readback are separate from whether the **currently installed** Cursor project hook, Windows ON/OFF shortcuts, background monitors or cloud provider actually obey them. Preserve game/player control, protected saves, desktop and peripheral boundaries throughout.
