# Fixed-roster household skill judgment — Fifth Gear (2026-11-09)

## Choose who a household lifecycle applies to

Every household lifecycle targets the whole household unless the operator
narrows it. `betterinstincts/household_targeting.py` owns that rule:
`select_targets(members, only=..., exclude=...)` returns the targets and the
members to leave alone, in roster order. An unknown, ambiguous or empty
selector stops the run. It never falls back to everybody.

Current users are `/financial-accounts-configuration` and household skill
leveling. For leveling, pass the full ordered roster and then the subset:

```sh
python -m scripts.diy_skill_force household --members 3 --bundle full_unlock --roster-key SIM_A --roster-key SIM_B --roster-key SERVO_C --only SIM_B
```

Portraits outside the subset are still visited so that Space stays aligned,
but they receive no skill command. The settings-app skill route below does not
take a subset yet. A new lifecycle should call `select_targets` instead of
adding its own rule.

## Max one household skill in Planning or Play

In **BetterInstincts Settings → Play**, choose **Household skill to max with
cheats** and enable **Allow BetterInstincts to run cheat commands**. Existing
profiles default to **None** until a skill is selected. This route requires the
matching installed native runtime, household microsystem arbitration, and a
verified disposable lab save.
Upgrade the installed native package before saving a skill choice. Older
archives use the original launch-settings catalog and reject the new preference.

The app checks the selected skill against each Sim's currently observed cap.
It skips Sims observed at their cap or explicitly ineligible. For each
remaining Sim in stable roster order, it confirms the active portrait,
requests the native stat change, and waits for independent cap readback
before advancing. Planning keeps simulation time paused and uses only the
direct skill effect and its portrait handoff. Higher-priority household work
and an installed activity chain take precedence. The normal queue retains
its admission rules.

The native adapter follows
[`household_skill_max`](../contracts/native-ecology-runtime.v1.json).
`read_household_skill(frame, skill)` supplies the exact build, run, save,
household, selected actor, capture, eligible roster and per-member levels and
caps. Both effects recheck the current profile revision, cheat preference,
skill, idle generation, exact scene and save immediately before the native
call. The stat request also checks the target actor's current level and cap.
`read_skill_max_outcome(attempt, frame)` reports the correlated request with
a new observation of the actor and exact cap. Keep unsettled operations
latched across player takeover and reconcile before any retry.
After verified no effect, a new profile revision is required to try the same
Sim and skill again in that game run.

The app callback requires an exact-build EA adapter and an approved
game-thread event that runs while paused. The Windows binding and its
Planning, takeover and rollback evidence are tracked in
[#328](https://github.com/EndeavorEverlasting/BetterInstincts/issues/328).

**Goal:** Level requested skills on the original N portraits, without creating characters, going online or competing for desktop control.

## Algorithm

1. Observe the Live portrait count and exact ordered identities. Attest the first selected portrait. N is not a guessed cap.
2. For skill S1, level portrait 0, then 1 through N−1 to the target (normally 10). Close the console within each cell. Before Space: **live-hotkey-arm** — left-click in the world, right-click to cancel options, then Space (under fresh admitted input ownership). Bare Space does nothing when focus is not in the game. Never toggle the already-closed console before Space.
3. Repeat for skill S2 only after S1 visits all N portraits. Skip previously dispatched cells through the existing completion ledger, while retaining portrait alignment.
4. Use bounded play-brief, Skills panel observation and re-pause. Expand the Skills flyout via the **burger bar** above `SKILL MASTERY PERKS` (click-drag upward) before reading the full list — scrollbar alone is not enough. Cheat text, toasts and DISPATCHED ledger entries are not level-10 PASS.
5. **Target-Sim algorithm:** evaluate ledger/panel gaps → LEFT_CLICK that portrait → prove Skills/Dynasty header name → center+`RIGHT_CLICK_VIEW` zoom → open console only with white-strip proof → type gap skills → play-brief → panel-record. Never Space-guess selection; never `type_text` without the strip (`V` starts video recording). CLI: `python -m scripts.diy_skill_force target-sim …`. Skill: `.cursor/skills/live-hotkey-arm`.

## Hard judgment boundaries

Skill progression does not authorize adding or creating a Sim or Servo, merging households, CAS additions, new pets, Build/Buy mutations, Gallery, Store, EA Connect or internet features. A new member increases N and violates the approved task. A changed/reordered/missing roster means STOP_AND_RECONCILE. When an observed connection-required modal appears, select Stay Offline, not Connect. Player commands always outrank host automation.

Run foreground-only. Detached household skill screen-input workers are rejected before launch. No daemon or second scheduler is created. The opt-in CLI requires repeated --roster-key values matching --members and --first-portrait-attested, plus a verified local host session and PID. The policy module is only a fail-closed scope evaluator: it cannot itself grant a control permit.

**Important proof ceiling:** The remote GitHub planning/execution code does not currently capture live on-screen portrait IDs. Comparing CLI-provided roster keys with themselves checks input structure, NOT actual game roster stability. Real P08 proof therefore requires the local Windows game agent to observe selected portraits between steps, reject drift, inspect the skills panels on a disposable save and record an exact-game-build receipt. Do not assert automatic prevention of all other independent Cursor processes.

## Canonical owners

- Skill catalog and traversal: betterinstincts/diy_skill_force.py, scripts/diy_skill_force.py, contracts/diy-skill-force.v1.json.
- Judgment policy: contracts/household-judgment.v1.json, betterinstincts/household_judgment.py.
- Global menu offline guard: betterinstincts/menu_blockers.py, contracts/host-menu.v1.json.
- Player and screen admission: betterinstincts/screen_admit.py; independent save/build rules remain intact.

## Acceptance and prompt roles

P95 repairs the console/Space call stack; P82 supplies falsifiers; P124 keeps one owner; P07 owns tests, CI and main-branch integration; P08 is genuine local-game observation and remains open without such receipts. P00/P01 preserve governance and harness safety. Before an operator installs changed live Cursor user rules, archive and verify the current settings; a GitHub merge is not local activation.

Plan only (no game input): python -m scripts.diy_skill_force household --members 3 --skill handiness

Local opt-in example: python -m scripts.diy_skill_force household --members 3 --skill handiness --execute --roster-key SIM_A --roster-key SIM_B --roster-key SERVO_C --first-portrait-attested --process-id PID --session-id SESSION

Report CHANGED | PROVED | NEXT, separating planner, typed cheat, panel observation, merge and local installed state.

## P83 review and P04 Windows install / P08 live gate (2026-11-09)

The latest [local handoff](handoff/BI-HOUSEHOLD-SKILL-LOCAL-P04-2026-11-09.md) and [dispatch manifest](../plans/active/BI-HOUSEHOLD-SKILL-LOCAL-P04.dispatch.v1.json) supersede copy-and-run bulk examples as **operator guidance** until the real per-cell selected portrait/roster observer and per-effect player-input gate are proven on a disposable Windows save. The prior command-line `--roster-key` comparison only checks typed roster values against themselves. `DISPATCHED` ledger skip receipts are not panel proof; with no dispatch remaining the result is `HOUSEHOLD_SKILL_FORCE_NO_PENDING_DISPATCH_UNVERIFIED` and the executor performs **zero** game input. The default bootstrap recipe is a plan only. Do not alter existing user saves, the roster, account settings or online mode. This remote repo change does not install or run anything on the local game host.

Single-member skip records are also named `SKILL_FORCE_MEMBER_NO_PENDING_DISPATCH_UNVERIFIED` and do not move the cursor. The distinction applies to both cell and whole-household observations; neither provides live Skills-panel proof.
