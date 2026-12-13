# Mandatory detailed agent operating rules

Read with the compact root AGENTS.md before edits. These existing detailed rules remain binding; the root routes to this owner to meet its enforced size budget.

# BetterInstincts — canonical agent entrypoint

Before edits/samples/experiments, read `docs/ONTOLOGY.md` + owners; commit `contracts/consultations/` first; run `scripts/semantic_preflight.py`. Read **docs/DOCTRINE.md**, **docs/LEDGER.md**, **docs/PROMPT_INVOCATIONS.md**. **plans/active/BI-001.md** merged; **plans/active/BI-002.md** owns game-lab gate.

## Optional Sims DLC: no false user gate; graceful evidence fallback (#405)

For Sims gameplay help, **assume the operator has relevant packs** unless they explicitly report otherwise or a specific unresolved causal dependency is independently established. Do not interrupt screenshot-led troubleshooting with a generic pack-ownership question. The December 13, 2026 gym/Build Mode pink-outline incident is the negative regression: the operator has *Businesses & Hobbies*, and the ownership question after a failed shortcut was unnecessary.

At runtime, separate that conversational hypothesis from observed Sims pack state. UNKNOWN is never equivalent to confirmed absent. The BIMM read-only pack-capability evaluator and contract are `betterinstincts/pack_capabilities.py` and `contracts/bimm-pack-posture.v1.json`. Missing or unobserved optional packs disable **only** dependent features, retaining base game/mod and unrelated features. An unavailable/failed injected native probe produces UNKNOWN without a crash or an automatic interrogation. Existing exact-build required-release pack, dependency, hash, stopped-game and reversible install guards remain authoritative; assumptions do not authorize downloads, automatic changes or gameplay effects. See `docs/BIMM_PACK_CAPABILITIES.md`. The source-only adapter is NOT independently observed EA DLC detection or in-game proof; #360/#376 own native certification.

## Parent objective
Community-native Sims 4 autonomy: needs, income, careers, personality. Player always first; offline prototypes are not playable mods.

## Custom content refresh governance — BIMM #410

The canonical brand is **BetterInstincts Mod Manager (BIMM)**. New Tray lots/rooms/households, .package custom content/gameplay mods and .ts4script files may need a complete game-process restart after an external import, but confirm import/visibility before recommending one; an in-game main-menu return is **not** a process restart. The player's new pool gym appeared after restarting; a separate red-line visual defect cleared without restart. Do not claim either result is universal.

Use `contracts/bimm-content-refresh.v1.json` and pure `betterinstincts/bimm_content_refresh.py` status evaluation. Restart is **not** granted by mere inactivity or a claimed save: require explicit opt-in, independently observed persistent save/current revision, fresh exact game PID, safe scene, ≥15s trusted desktop-wide inactivity with dual probes, no voice/operator activity, exclusive interop ownership and reconciled effects, **plus separate approved host restart authority**. Unknown facts defer; no background service, forced kill, user-save edits, foreign content overwrite or repeated restarts. Existing BIMM, `workflow_interop`, local launch and save owners remain authoritative. No in-game restart claim without observed Windows/macOS proof (#360/#171).

## Mandatory preflight
Refresh HEAD/PRs/game; declare host, scope, collisions, tests and proof. Resolve Moonwake P-IDs.

## P04 hidden-object discovery
Read `plans/active/BI-HIDDEN-OBJECTS.P04.md`, `docs/HIDDEN_OBJECT_SCOUT.md`; dispatch/scene/save/consent. `python -m scripts.hidden_object_discovery guide`; `python -m scripts.hidden_object_discovery audit --observation dist/game-host/hidden-object-p04-receipt.json`. Scout: `scripts.hidden_object_scout goal`. No autorun.

Useful-item force: `python -m scripts.household_object_force`. DIY parts: `python -m scripts.upgrade_parts_force`.

## Portable object-action learning (P95 → P82 → P08 → P07 → P124)

Machine owner: `contracts/object-action-catalog.v1.json`; code owner:
`betterinstincts/object_action_catalog.py`; event entrypoint:
`host_listener.observe_object_action`. When a calibrated operator/host
sensor observes a menu, selection or outcome, send sanitized semantics to
this port only inside an **explicit active listener**. Never replace this
with raw Windows mouse/key logging. Query through the existing opportunity
survey with exact current patch, menu, target and capture; results are
advisory-only and never override human action, queue ownership or input
authority. See `docs/OBJECT_ACTION_CATALOG.md`. BI-002 remains active.

Reviewed object usefulness requires distinct post-action evidence; replayed proof, legacy count-only aggregates, stale event sequences and contradictory harmful outcomes must fail closed. See `contracts/object-action-catalog.v1.json` and its tests.

## P00/P01 native-gameplay architecture and agent routing

Mandatory before editing any product logic in `betterinstincts/*.py`:
read `contracts/native-gameplay-authority.v1.json`, `docs/NATIVE_GAMEPLAY_ARCHITECTURE.md` and
`docs/VALIDATION.md`. Classify each touched product file as `EA_TUNING`,
`EA_SCRIPT`, `POLICY_ONLY`, `HOST_LAB_ONLY` or `NON_GAMEPLAY` in
`contracts/native-gameplay-decisions/*.json`. Each reviewed decision must be
introduced on the same feature branch and cover all changed product files;
`python -m scripts.check_native_gameplay_authority --base-ref BASE_SHA`
blocks unclassified work. A `POLICY_ONLY` feature cannot claim game action
authority. A `HOST_LAB_ONLY` diagnostic cannot implement live Sim
autonomy by repeatedly clicking HUD/queue controls. Only version-pinned,
source-inspected EA tuning or game-native script hooks can implement
actual playable mechanics after local A/B and rollback. Host game inspection
remains useful for bootstrap/debugging and explicit disposable trials with
existing human-first, save, input, exact-patch and game-scene admission.
When native EA source is inaccessible, record `LOCAL_EA_EVIDENCE_REQUIRED`;
continue safe offline work without launching a substitute desktop actuator.
No waiver of any player authority, retained goal, social/fun, save or
peripheral protection.

## Startup dependencies and recoverable UI gates

Before requesting human help for a known informational modal, stale UI hitbox
or missing optional GUI package, run the operation-specific, read-only policy
in `contracts/startup-recovery.v1.json` via `python -m scripts.startup_recovery`.
`scripts/menu_blockers.py` dismisses Memory Boost through Win32 and does not
need PyAutoGUI; the legacy template navigator in `scripts/game_host.py`
does require PyAutoGUI. Missing packages are scoped to the actual chosen
adapter, not a reason to abandon the delegated Play journey. Recover fresh
target evidence or existing adapters within the approved host first; missing
capability never grants input. Unknown consequential prompts belong to the
player, unknown/protected saves stay denied, and player takeover or uncertain
effects require yield/readback before retry. See `docs/STARTUP_RECOVERY.md`
and issue #333. Do not start a competing screen writer.

## Native responder gaps (PS-0251)

When an agent must perform an atomic gameplay effect because the expected native responder is missing, unproven or fails, classify it as `NATIVE_RESPONDER_GAP`. Load `.agents/skills/native-responder-recovery/SKILL.md` and the existing control-discovery owner. Record the intended action and live authority before dispatch, the admitted attempt during dispatch, and an independent outcome after it. Use the resulting regression work to repair the existing deterministic/native owner. Carry missing or interrupted evidence forward. Keep source, merge and native proof distinct. A player-directed choice is not a responder defect.

## Invariants
- **Player first:** no interrupt of explicit player commands; no uncontrolled autonomy loops.
- **Save-safe:** never edit/delete/migrate/overwrite user saves/game files. Unknown/user saves protected. Within operator-attested `LAB_DISPOSABLE` trial candidates only, prefer **oldest before newest**. Newest is more protected, not more disposable; no timestamp grants save access or changes classification. P01 age ranking is read-only/advisory in `scripts/save_candidate_priority.py`; it does not auto-load, Resume, write or delete.
- **Build structure / FLOOR_2 / all purchases:** No agent Build/Buy edits/purchases until ALL floors/rooms are scanned, classified, backed up to My Library pre-edit and model readback verified. Unknowns, stale saves, incomplete FLOOR_2 = DENY. Keep stairs/Craftidink CANCEL_UI and `admit_live_structure_effect`; offline leases are NOT live input permits. `docs/BUILD_LIBRARY_CHECKPOINT.md`.
- **Offline install:** never EA Connect; Stay Offline only; play as installed.
- **Storage:** no arbitrary profile writes, auto-discovery, asset copy, daemons, telemetry, unbounded logs.
- **Community-native:** review prior art/licensing; favor tuning before script hooks where justified.
- **Performance:** bounded work; no global per-frame scans, busy-waits or unmeasured runtime hooks.
- **Evidence:** separate tests, build, PR, merge and gameplay. See docs/SCENE_INTELLIGENCE.md; two cues; unknown -> no action.
- **Continuity:** keep docs/LEDGER.md, docs/ROADMAP.md and sprint current; no chat-only decisions.
- **Live-host ops (P00/P01):** Operator live corrections are incomplete until encoded in `contracts/live-host-ops.v1.json` + `betterinstincts/live_host_ops.py` (+ tests/AGENTS/DOCTRINE/Horizon). Chat memory alone is forbidden. Architecture `PAUSED_PRODUCTIVITY_BEFORE_TIME_RISK`: keep PAUSED; Order/Purchase Upgrade Parts or robotics workstation spawn before Needs/unpause; OFF_INTENT_VIEW → Esc(+F1)+Shift+Enter; EDGE_MOUSE_PARK→creek → SAFE_CURSOR_REST then Shift+Enter; no hardcoded field XY across zoom; yield focus to mouse/Wispr; never Sell / delete Slot_00000007. Fifth Gear with Sims PID live: execute live gates — do **not** emit a new P05 pack.
- **Lot geometry EA-file first:** Prefer authorized READ_ONLY Sims user-data under Documents/Electronic Arts (`contracts/lot-geometry-source.v1.json`) over inventing town maps from PrintWindow. Never open Slot_00000007 without explicit auth. Cardinal/street-creek/camera maps are FALLBACK only.
- **Lot cardinal semantics (FALLBACK):** After EA parse + `lot_floor_map` graph: corner/side relations in `contracts/lot-cardinal-semantics.v1.json` — bathtub SAME_SIDE_AS hydroponics; fridge OPPOSITE near doors; robotics workstation ~90° from FRONT_DOOR. Bargain Bendh has **STREET_SIDE** (asphalt OFF_LOT risk) vs **CREEK_SIDE** (canal/water OFF_LOT risk); `assess_camera_side_drift` → SAFE_CURSOR_REST+Shift+Enter. Workstation is **GRAY** (not blue); Gardener-Bot needs fix; never Activate pending Servo. My Library: `CLEAR_SEARCH_BEFORE_QUERY`.
- **Lot boundary / house footprint:** Before any Live world click, admit via `contracts/lot-boundary.v1.json` + `betterinstincts/lot_boundary.py`. Street/asphalt/neighbor/canal and Buy-without-census are OUTSIDE — DENY. Cardinal hints never justify street/creek clicks. Recover Esc(+F1)+Shift+Enter.

## P00/P01 world traversal perception, learning and P08 boundary

Read `docs/WORLD_TRAVERSAL_HARNESS.md` and the single manifest `contracts/world-traversal-harness.v1.json` before any work involving **world objects** or their highlights (not fixed HUD chrome), tracking, post-click learning, sensor acquisition, or the supporting Horizon P08 gate. Ontology v1 revision 5 binds `HIGHLIGHT_OBSERVATION`, `WORLD_TARGET_TRACK`, `WORLD_INTERACTION_ATTEMPT` and invariants `BI-ONT-028..030`. Read `contracts/world-traversal-learning.v1.json`, `docs/WORLD_TRAVERSAL_LEARNING.md`, `plans/horizon.v1.json#next_supporting_priority` and `plans/active/BI-HORIZON.dispatch.v1.json`; do not let a prose prompt supplant these owners.

Two independent, fresh, capture/camera/target-bound cues per frame and two frames are required to confirm highlight identity/continuity. A null highlighted-object ID with two ABSENT frames is `HIGHLIGHT_LOST`; PRESENT without ID, occlusion, changed camera or source ambiguity must abstain. Even `LOCKED` means **framing only**; only the existing lot, scene, save, human-presence, exact-build and one-effect host checks can authorize a local click. Never auto-reclick after missing highlight or reuse old coordinates after panning.

A learning row requires a real post-action outcome, explicit `player_interrupted: false`, disjoint before/after capture refs and replay-unique fingerprint (also excluded from holdout); no synthetic score or advice creates a `CONTROL_PERMIT`. The bounded model has 2,048 accepted history identities globally; cap/legacy uncertainty fails closed. No automatic screenshot storage or training daemon, named local Sims, global hotkeys, OS repair, desktop settings changes, or user-save reads. Source-only assessments may run without focus; **actual P08 capture** requires a separately approved disposable Sims session, single host-screen owner and fresh local provenance. WORLD_SENSOR → WORLD_OUTCOME → WORLD_INTEGRATE is serial with BI-002 gameplay, **not** a replacement or prerequisite for the active hunger gate. Do not overwrite the separate PR #159 writer.

Before branching run `python -m scripts.check_world_traversal_harness`, `python -m scripts.horizon_status`; focused evaluator `python -m scripts.world_traversal_eval` is an *offline fixture*, not a screenshot sensor. Local skill `.cursor/skills/world-traversal-p08/SKILL.md` is a tracked opt-in procedure, **not proof it was installed/activated** in a local agent.

## Multiversion + real-game closure
Read `docs/COMPATIBILITY.md`, `docs/LIVE_CERT.md`, `plans/active/BI-002.execution.v1.json`. Pin exact version/platform/module; UNKNOWN_VERSION denies. Never change older certified profiles or call synthetic work game proof.

**Local agent** owns hunger: inspect game/tuning, build reversible package, run 5 vanilla + 5 modified trials, verify rollback, queue and review. CI/handoffs cannot close BI-002; without host: BLOCKED_LOCAL_GAME_ACCESS, ACTIVE. `python -m scripts.live_cert status --run-id ID`.

## Computer Order, Eco materials, and household purchase routing

All agents use `docs/ACQUISITION_ROUTING.md` and `contracts/upgrade-parts-force.v1.json#acquisition_routing` (owner `betterinstincts/upgrade_parts_force.py`). Left-click observed computer → resolve Order by visible choices and bounded More Choices → resolve the desired observed domain → open picker → iterate each visible requested item with inventory/funds proof. Never hardcode two clicks; Order may also be behind More Choices. Select/revalidate each **observed** household portrait, never a fixed named roster or unadmitted Space-only traverse. Order is `INSTANT_UI_CANDIDATE`, not guaranteed; Fabricator eco parts (15 bits/10 pieces), Recycler/generator fuel, and Insect Farm biofuel are distinct queued/time-gated/resource routes. Plans are `execute_allowed=false`; player input, shared screen lease, saved-game safety, patch and pack observation gates remain active. Tests: `tests/test_upgrade_parts_force.py` and `tests/test_acquisition_integration.py`.

## Horizon continuity
Read `docs/HORIZON.md`, `plans/horizon.v1.json`, `plans/active/BI-003.execution.v1.json`. Order: all six needs, balance, income, skills, careers; preserve prior patches. BI-002 stays open. `python -m scripts.check_horizon`.

## Start BetterInstincts and The Sims 4

For an authorized startup on the Windows game host, run
`py -3 -m scripts.play --json` from the checkout. Use the receipt's first failed
stage and next step before using a lower-level installer or launcher. If it
reports a launch request or an existing process, observe that session before
considering another launch. For a Docker-only check use
`python -m scripts.play --plan --json`. See [First run](FIRST_RUN.md#play-from-the-command-line).

## Completion contract

The [oldest lab save and upgrade-parts handoff](handoff/BI-OLDEST-LAB-RESTOCK.md)
owns the dedicated `Start-BetterInstincts.cmd --upgrade-parts` route. Recover
its first failing repository gate from the launch receipt. If the original
checkout is stale, dirty or divergent, use the handoff's isolated checkout
command and continue in the same session. Keep the oldest
eligible selection, exact active map identity and per-Sim native settlement
with the repository workflow. An assisted action alone cannot close its
native acceptance.
Report CHANGED | PROVED | NEXT with checks, SHA, push/PR/merge, patch, live status. A plan is not implementation; a green CI check is not playable-mod proof.

P04: `docs/handoff/BI-JUDGMENT-LEARNING-P04-2026-11-07.md`; ontology: `docs/handoff/BI-SEMANTIC-ONTOLOGY-P04-2026-11-07.md`.
Interop: `docs/ASYNC_INTEROP.md` (15s idle). Likes: `docs/PREFERENCE_PROMPTS.md`.
Skills: `docs/HOUSEHOLD_JUDGMENT.md` (fixed roster; serial/offline).

## P00/P01 user interaction sovereignty

Ontology revision 4 (`contracts/ontology.v1.json#interaction_policy`) embraces any user-chosen game, mod, voice/assistive or other-app interaction. Adopted autonomous effects yield and resume only after two fresh idle probes plus target validation. Prefer verified native semantic APIs. Desktop fallback requires opt-in. New adapters use CooperativeScreenQueue.enqueue_effect; partial callbacks retain intent for reconcile with observed outcome and a rebuilt remainder. Never alter peripheral preferences or UAC for game automation. External raw callers are not intercepted.

## P00/P01 human-control reclamation and effect admission (revision 6)

Fresh physical user activity in **any app or monitor**, plus explicit voice/assistive
operator-busy, outranks screen/game input at the next cooperative checkpoint.
Classify effects via `contracts/effect-authority.v1.json`. Read-only bounded
observations may continue only when reviewed for no focus, screen, game-state,
save, host-setting or unconsented capture mutation. Any unknown effect denies;
host OS input/peripheral configuration is not within game authority.

Before borrowing Sims foreground, two fresh trusted desktop-wide idle checks
must pass. After any borrowed focus, confirm twice again and verify actual Sims
foreground. Game effects still need scene/save/queue/target and exclusive desktop
ownership. A partially executed effect requires an observed outcome and rebuilt
remainder: do not blind replay, cancel a player's queue or steal their keyboard.
After a human returns, resume only upon new per-effect evidence. Local Windows
installation and Cursor hooks require independent activation and verification.

Use `scripts/check_human_sovereignty.py` for machine coverage (not an OS
sandbox), plus `docs/ASYNC_INTEROP.md` and `docs/VALIDATION.md` for proof gates.

## P00 full governance installation — mandatory for all repository writing agents

**Operating principles:** evidence before action; repository/default-branch floor
before edits; bounded work with declared scope; one independent writer per
branch/worktree and generated surface; reuse canonical owners before replacing;
no completion claim without actual proof. No agent frustration, failed mouse
capture or competing UI activity overrides human autonomy, privacy, or safety.

**Instruction precedence:** platform/security/legal and explicit repo-owner
decisions > this canonical `AGENTS.md` and mandatory detailed governance >
the *current, exact* task-specific Moonwake P-number contract > generic
agent/default behavior. A repo file cannot overrule higher-priority protections.

**Writing sprint declaration:** state real repo and runtime/host (provider
connection is not the user's Windows machine), refreshed branch/PR/main floor,
mission and lane, one-writer ownership, affected and forbidden paths, expected
tracked artifacts, dependencies/collisions, validator commands and evidence
ceiling. In particular, classify whether an effect requires the operator
desktop or is reviewed, read-only background work; never silently expand
P00 governance into unrelated application code or use P01 to rewrite P00.

**Completion:** report CHANGED (real paths), PROVED (commands and outcomes),
NEXT (first executable gate), exact commit SHA, push/PR and actual default
branch status. Independently label local checkout, installed launcher, hook
activation, Windows human-input takeover and Sims Live Mode. No synthetic
fixture, plan, report or draft is gameplay certification.

**Forbidden:** acknowledgment-only execution, plans replacing reachable work,
unsupported completion or merge/deploy assertions, secret publication, OS
Bluetooth/driver/screenshot/input remapping, unsupported game execution,
protected-save changes, stealth mouse/keyboard hooks, and bypassing operator
approval or installed agent protections. If a source adapter is unadopted,
identify the gap instead of running or laundering it through another tool.

## Household navigation anti-oscillation (P00/P01)

For active-household mapping, room traversal, goal routing and camera surveys read `docs/HOUSEHOLD_NAVIGATION.md` and `contracts/household-navigation.v1.json`. Plan with `betterinstincts.household_navigation.plan_household_navigation` via `betterinstincts.room_map_traverse.plan_semantic_region_route`; require opaque actor/lot/household identifiers, verified passages and revision-bound progress. Never infer Sim walkability from `lot_floor_map` `ADJACENT`, `CORNER_OF` or camera pan hints. Preserve distinct discovery, goal and recovery states. A-B-A-B without independent novelty is a stall; no unbounded retries, no blind reclick, no out-of-lot or cross-save state carry. Run `python -m scripts.check_household_navigation` and `python -m unittest tests.test_household_navigation -v`; these are offline only and do not grant an OS/game input permit.

## P97 → P00/P01 → Fifth Gear: operator hardware sovereignty (2026-11-11)

**Baseline:** root AGENTS.md already routes here and is at its 3,600-character enforced budget. Preserve that route rather than replacing or truncating existing root policy. Read ontology revision 9 and `contracts/peripheral-authority.v1.json` before every new host, agent, Cursor, launcher or build/CI executable.

**Binding operator-first invariant:** an AI agent, Sims host helper, automatic recovery policy, capture diagnostic, high-priority goal or idle permit cannot stop/start/disable/reconfigure Windows services, radios, adapters, drivers, pairing records, Print Screen, Escape/U remaps, accessibility preferences, global hotkeys/hooks or physical input failsafes. No exception for “fixing” game capture or for regaining control after a mouse failure. A new adapter must pass `python -m scripts.check_peripheral_boundary` and `python -m unittest tests.test_peripheral_boundary -v` before integration. That checker covers future executable project paths, not merely the original source directories.

**Bluetooth classification versus identity:** appearance 962/0x03C2 and a temporary label “Mouse” mean only an observed mouse *type*, not the particular ProtoArc, M343 or stable endpoint. Preserve same-entry rename, replaced endpoint, vanished connectable advertising and unknown transition as separate hypotheses. A field observer may record read-only identity evidence; BetterInstincts never selects/pairs/repairs devices. Refer to the reviewed SysAdminSuite field workflow; it has separate authority and tests.

**Evidence:** (1) pairing success, (2) matching HID node, (3) physical clicks/movement, (4) causal trace, (5) agent process/tool attribution, (6) project hook installed/observed and (7) real Sims gameplay are different receipts. Never claim one from another. Failure to identify the AI actor does not relax the preventive rule.

**Harness proof:** local Cursor project hooks must actually be activated; timeout or absent hook is not a security fence. Other IDEs/agents have independent tool approval/sandbox requirements. No source check can guarantee an untrusted external process never touches Windows. The safe default for game tooling is no access to Windows repair capabilities. P08 live peripheral/capture certification requires explicit operator-owned host observation, no forced input, and cannot be simulated by GitHub CI.

**Fifth Gear:** P95 retains the existing contract/checker/hook call stack; P82 supplies hostile cross-path fixtures; P08 separates physical host proof; P07 integrates reviewed CI; P124 reduces duplicate policy by strengthening canonical owners. The BI-002 hunger gate stays active and independent.

## Continue a known live certification

Use the existing certification handoff and original evidence checkout.
Read historical recall before running experiments. A known outcome removes the
need to reproduce that trial. Reconcile the exact current offer from live
evidence before advancing. After reviewed completion, follow the household
choice and attested lab ranking described in [Live certification](LIVE_CERTIFICATION_HANDOFF.md).
Before changing which household is preferred, ask the player only if the
current choice is unresolved. A saved choice never grants a save or input permit.

## Standing authority and host-evidence-first integration (2026-12-02)

The operator already authorizes a production certification, latest eligible in-game save, distinct new Save As, graceful exit, routine repo tests, feature-branch commits, pushes and integration. Do not require another PR submission form, per-command question or redundant mode confirmation. Use the exact reviewed production launcher and project hook's positive command matrix. An external harness policy denial is **not** a missing operator approval or game-host failure. Source changes and feature-branch pushes require source acceptance; claims of working Sims behavior and live readiness require fresh same-revision native host, save and effect evidence. Zero-step cloud CI does not refute host functionality. GitHub/provider rules still apply; do not bypass protected-save, human-input or device boundaries. Test a formerly blocked productive command plus negative shell-injection cases to prevent recurrence.

## 2026-12-03 — Spawn-storm emergency automation stop (mandatory)

Run Stop-BetterInstincts-Automation.cmd or py -3 -m scripts.activity_control stop
to durably block cooperating BetterInstincts launchers and agent dispatchers
without closing the game. A process spawn storm latches STOPPED, must not
auto-retry and must not silently rearm. The Windows production-hour launcher
remains executable: adopt a stable process, or launch ONCE, observe exact
identity and stop on observed failure without attempting an alternate binary.

A stop request is NOT evidence that an already-loaded Sims mod quiesced,
that the main game exited, or that the operator manually closing the game
was an agent graceful exit. An interactive operator-confirmed reset plus
two matching fresh Windows game-process inventories (zero or one stable
process) are required to release the latch; closing Sims is NOT required;
the host may then run a new bounded, directly observed Windows test rather
than recursively replaying the failed attempt. Linux is not a prerequisite
for functionality that only executes on Windows. See
docs/incidents/BI-PRODUCTION-SPAWN-STORM-20261203.md and
contracts/production-certification-lifecycle.v1.json#automation_stop.

## 2026-12-03 — Standing-delegation recovery supersedes the redundant interactive reset gate

The existing operator authorization covers execution of the reviewed Windows
production certification, its emergency stop/readback, and a fresh safe rearm
attempt. The prior section's phrase "interactive operator-confirmed reset"
describes the original implementation but is **superseded** for this path:
`py -3 -m scripts.activity_control reset --operator-confirmed` expresses
the already-granted standing confirmation. **Do not ask for a second TTY,
typed phrase, per-command reply, or PR-ready submission form.** A harness
that returns EOF must not turn a safely admitted reset into an operator task.

Standing consent is not proof of safety. The reset must independently obtain
two fresh matching Windows Sims inventories showing zero or one stable game,
preserve STOP on stale/multiple/invalid observations, and never retry an
already-failed production launch. A new bounded certification may start once
after the reset; save, input, process and native-mod control rules still apply.
Use GitHub's ready-for-review provider action directly when a draft PR is
source-ready, and merge only after its applicable substantive checks pass.
Record the actual PR, host and gameplay states separately.

The Cursor guard must allow the reviewed exact command, not arbitrary shell
composition. For a Shell-wrapper mismatch, prefer fixed argv invocation or
a scoped authenticated GitHub API commit; do not weaken the OS/save boundary
or demand the operator submit a form. Preserve the prior instructions and
this superseding correction in Git history.
