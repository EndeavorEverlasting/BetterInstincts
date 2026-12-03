# BetterInstincts doctrine — v1

## Product contract
BetterInstincts should make autonomy more **competent and believable**, not maximize task throughput at any cost. A Sim may rest, socialize, pursue a hobby, or behave imperfectly. Explicit player direction always outranks mod suggestions. Pursuit of work/career must consider time, energy, relationships, traits, mood, and user settings after those capabilities are observed in the game.


**Proof invariants:** An offline policy prototype is not a playable mod. First win: do not close BI-002 until hunger is live certified from the actual game, independently of CI.

## Product identity and capability freedom
BetterInstincts improves the game's natural mechanics through safe, coordinated autonomy: six needs and financial sustainability are the core challenge; boot/save/scene/host infrastructure enables it rather than replacing it. Evaluate all relevant domains concurrently, respect real time/object/attention constraints, preserve ongoing goals when interrupted, and revalidate before resumption. Prefer native mechanics without prohibiting demonstrated, reversible extensions, new domains, economy experiments, or alternative engineering techniques. None of those extensions is a prerequisite to BI-002 without a proved dependency. The versioned semantic owner is `contracts/ontology.v1.json`; its consultation gate is not a game execution permit.

## Engineering authority
- Root **AGENTS.md** is the mandatory agent entrypoint.
- **docs/LEDGER.md** owns product intent, facts, decisions, and proof state.
- **docs/ROADMAP.md**, **docs/HORIZON.md**, and **plans/horizon.v1.json** own accepted future capability slices and enforceable dependencies.
- **plans/active/BI-003.execution.v1.json** owns follow-on work for bladder, energy, hygiene, fun and social once hunger is live-proven.
- **docs/PRIOR_ART.md** owns external evidence and adoption/rejection decisions.
- **plans/active/BI-001.md** is closed; **plans/active/BI-002.md** owns the non-optional hunger gameplay gate.
- **docs/COMPATIBILITY.md** and **docs/LIVE_CERT.md** own version retention and bounded evaluation contracts.
- **plans/active/BI-002.execution.v1.json** owns the local game execution gate graph.
- **docs/VALIDATION.md** owns definitions of evidence quality.
- **docs/PROMPT_INVOCATIONS.md** pins TokenCorridor P-number invocation identity and provenance.
- TokenCorridor owns the exact P-number registry; this repository must not fork or rename prompt meanings.
- Authority order: platform/security/owner instruction > root agent governance > canonical ledger/sprint > local implementation notes. Repository docs cannot override user safety.

### Observed affordances are not action permits

The portable object-action catalog may learn the availability and reviewed
utility of Sims actions on object **classes**, but only from explicit
semantically calibrated, opt-in observations. It cannot infer objective yield
from a click or menu label alone. Never bind usefulness to private Sim/save
identity as a universal rule. Learned suggestions feed the existing passive
opportunity survey and remain under player-first, effect-authority, scene,
lot and queue admission. This is not permission to install global input
observers or to claim live game/autonomy certification. Ownership:
`contracts/object-action-catalog.v1.json` and
`docs/OBJECT_ACTION_CATALOG.md`.

P83/P03 closers: replay-unique, reviewed observations must support each promoted usefulness judgment; a repeated proof is not another example. Contradictory harm in another need/money/skill/career domain makes the action advisory-ineligible until a separately reviewed tradeoff policy exists. Preserve legacy records without silently treating unproven counts as gameplay evidence.

## Project architecture rule
Observe the game's native tuning and compare with community implementations **before** adding a generalized decision framework. Prefer localized XML tuning and proven shared extension points if appropriate. Introduce Python game scripts only if the chosen behavior cannot be implemented safely through tuning. Offline Python prototypes are simulations, not game hooks. Do not use Rust/TypeScript/C# in the game runtime without evidence of a concrete need; build tooling may be different from runtime language.

## Long-lived patch support (P00)
Support multiple independently verified game builds. Do not equate newest with only-supported. Certified profile and proof bytes are immutable across future updates; patch updates add new profiles and compare tuning against prior local evidence. Do not silently reinterpret a certified older game's configuration. Match exact full game version, OS/platform and feature module; unknown patches fail closed. Mod version and game patch are different concepts. No real game build has yet been certified.

## Offline install (P00/P01 — 2026-11-09)
The Sims 4 host must **never** press EA **Connect** or otherwise force the installed game online. Play as installed offline. On `CONNECTION IS REQUIRED`, choose **Stay Offline** only. Prefer on-lot spawn / local computer Order over phone paths that surface an online gate. See `contracts/upgrade-parts-force.v1.json` `offline_install`.

BI-002 game-capable agent must actually perform the hunger A/B and rollback, attach evidence, and pass maintainer review before sprint closure. Without game access it remains BLOCKED and ACTIVE, not completed via handoff.

## Long-horizon continuity (P141/P82/P07/P04)
The governing trajectory is **all six adult needs -> cross-need balance -> steady observed income while maintaining needs -> observed skill growth while maintaining income and needs -> career advancement**. Never optimize away playfulness or player override. Maintain compatibility throughout all phases. Current priority remains BI-002 hunger; no downstream live completion without its full game proof. Offline six-need `horizon.py` is a separate experimental candidate; original four-need `priority.py` remains a baseline. The declarative threshold values are provisional, not actual game tuning. CI rejects missing needs, reordered income/skills dependencies, and absent parent governance. One game host agent must actually build and certify BI-002.

## Filesystem and storage policy
Authoritative source: this Git repository. Tracked documentation and fixtures belong to their corresponding tracked directories. Generated builds belong under a single repo-local `dist/` (git-ignored); transient tests under OS-provided temporary directories, not home/Downloads/Desktop. Any future installation tool must require an **explicit, user-selected Mods root**; must preview intended changed files, allow uninstall, avoid writes outside its dedicated `BetterInstincts/` subfolder, and fail closed on unclear locations. Never traverse, rewrite, or copy `saves/`, EA game assets, Mods belonging to others, or configuration without explicit user consent. Never create persistent runtime caches/logs until a size, rotation, and retention policy is validated. No autorun/background scanners.

## Correctness & release safety
No playable-mod claim until a real package/script is built, installed on a **disposable** Sims save, verified with the correct current game patch, and tested for player queue safety, target behavior, conflicting mods, load errors, performance, and safe removal. Game update = compatibility unverified until repeated. Record known DLC dependencies; default to base-game targeting. No redistribution of EA content or other mods/libraries without permission; note required third-party libraries rather than bundling them.

## Agent accountability
Preflight repo/branch/PR, protected paths, status, read-first ledger, and latest provider evidence. Execute safe ready work, run the focused validators and regression tests, produce durable tracked artifacts, and report proof ceiling. Do not mark work done because a plan exists or because an agent acknowledges a request. Human-only game testing may be routed to a named operator gate; continue independent work meanwhile.

## Agent-controlled camera authority (2026-11-09)

**Binding runtime default:** the agent-owned camera follows the active Sim via verified portrait right-click at **RIGHT_CLICK_VIEW** — 0.85 of max close (15% pullback from max zoom-in). `Enter` centers once; `Shift+Enter` centers the lot and is not a substitute. Never park on a street / full zoom-out as a default. **ENVIRONMENT_NAV** (halfway / 0.50) is only for named environment planning or nav understanding. **TRAVEL_AFAR** (full zoom-out / street top-down) is only for a verified long-distance travel goal. When zoomed in to RIGHT_CLICK_VIEW or closer, clear tracked HUD overlays (expanded opportunity panel, expanded bottom-right panels, cheat console, expanded phone, extensible) only after BetterInstincts has tracked and accounted for their metadata; unresolved decision overlays never count as clutter. A **named, verified current host-task goal and target** may receive a single bounded map traversal lease (30-second maximum, eight directions); only when the active Sim was already anchored. Traversal must restore RIGHT_CLICK_VIEW under the same admitted host lease in `finally`, then reobserve. Human input, unknown Sim, dialog or focus loss means yield and restoration pending — not forceful override. Owners: `betterinstincts/active_sim_camera_lock.py`, `betterinstincts/camera_traverse.py#assess_agent_zoom_mode`, `betterinstincts/scene_ui_semantics.py#assess_overlay_clear_after_metadata`; see `contracts/camera-traverse.v1.json`, `docs/CAMERA_TRAVERSE.md`, `tests/test_camera_zoom_policy.py`. Retain player-first and no save writes.

## Portrait-first semantic camera and HUD continuity (2026-11-09)

Camera framing is **not agent preference**. When the host is admitted and no named map-target lease is active, prefer **right-clicking the attested selected active Sim portrait** to follow that Sim. `Enter` is a one-shot center fallback, never continuing follow; `Shift+Enter` centers the lot only. Do not right-click an uncalibrated portrait or reuse stale selection. Before resuming queue work, resolve any independently observed career/random popup through the correct decision microsystem, dismiss only after its decision is accepted and its button verified, then revalidate queued goals. Track the exact active bottom-right panel and its current layout. Misdirected scenery must become reviewed/deduplicated `VIEW_SCENE` evidence, not ignored drift and never blind map-travel authority. Owners: `contracts/portrait-follow.v1.json`, `contracts/scenery-memory.v1.json`, `betterinstincts/scene_ui_semantics.py`. Player control and offline gameplay remain higher priority.

## Complete lot backup / Build-Buy safety (2026-11-09)

Protect the *whole home*, not just one target. Before **any agent** Build/Buy purchase or mutation, the host must attest coverage and classification of all observed stories, rooms and outdoor areas, reconcile the complete operator-attested floor roster with the revisioned model, verify a pre-change My Library building checkpoint and persist/read back the exact model. The old wall-only gate and inventory/purchase exemptions are prohibited. A single room or one screenshot is not proof the second floor was saved. Unknown floor counts are a hard stop; the player retains all native control. A game Save As does not replace My Library. The current pure-Python gate is offline decision machinery, **not** proof of interception of Cursor/Playwright or live Win32 input: independent adapters must consume fresh permits before any game UI mutation. No uncontrolled save edits or online EA path. Detailed policy: `docs/BUILD_LIBRARY_CHECKPOINT.md`.

## Household skill judgment / offline action restriction (2026-11-09)

For household skill goals, preserve the original ordered N portrait roster, traverse one skill across all existing members to level 10 before advancing, and disallow unrelated scope expansion (creating new Sims/Servos, moving Sims, CAS, Build/Buy changes). Reject detached/concurrent skill UI workers; only a single foreground owner may send game input under fresh screen admission. EA Connect, Gallery, Store and online features remain forbidden globally, not just in DIY parts. `contracts/household-judgment.v1.json` and `betterinstincts/household_judgment.py` are the machine policy; `betterinstincts/menu_blockers.py` adds online menu denial. CLI roster flags are host assertions, not fresh screen readback. Skill unlock PASS still requires Skills-panel LOCAL_OBSERVED on an exact game build. See `docs/HOUSEHOLD_JUDGMENT.md`.

## Live-host operating policy / no chat-only rules (2026-11-10)

Operator corrections issued during live Horizon work are **not** execution authority until they land in repository owners: `contracts/live-host-ops.v1.json`, `betterinstincts/live_host_ops.py`, `contracts/camera-traverse.v1.json#edge_creek_regression`, `betterinstincts/lot_focus.py#assess_off_intent_view`, AGENTS/DOCTRINE/LEDGER, and `plans/active/BI-HORIZON-EXECUTION-WIDE-20261110.v1.json#priority_algorithm_20261110`. Selected architecture is `PAUSED_PRODUCTIVITY_BEFORE_TIME_RISK`: any work achievable while PAUSED (Order → Purchase Upgrade Parts, UI mapping, Needs O measure-only, queue all household actions) outranks motive traversals that require the clock. Unpause is denied while parts or household queues remain open. Post-click street/Buy is `OFF_INTENT_VIEW` / `MISS_OFF_LOT` — Esc(+F1)+Shift+Enter, never explore Buy. Mouse in the edge band → creek/canal is `EDGE_CREEK_REGRESSION` — SAFE_CURSOR_REST then Shift+Enter. World object XY are camera-relative; hardcoded field coordinates are not durable across zoom. Borrow Sims focus briefly; yield immediately to mouse move or Wispr. Never Sell; never delete or overwrite `Slot_00000007`. Fifth Gear with a live Sims PID does not mean another P05 pack — execute the live gate. Proof ceiling: contract/harness ≠ live parts HIT ≠ BI-002 close.

## Lot geometry EA-file first / cardinal FALLBACK (2026-11-10)

**Preferred authority** for lot/town identity is authorized READ_ONLY Sims user-data under Documents/Electronic Arts — saves `Slot_*.save` and Tray — owned by `contracts/lot-geometry-source.v1.json`. Do **not** invent external town maps or remap Bargain Bendh from PrintWindow when EA paths can answer. Parser remains RESEARCH_STUB_NO_PARSER; never open `Slot_00000007` without explicit operator auth. Next spike: disposable-copy or authed DBPF index (`next_authorized_spike`).

**FALLBACK** after EA parse + profile `lot_floor_map`: cardinal / street-creek semantics in `contracts/lot-cardinal-semantics.v1.json`. Bargain Bendh has opposite edges **STREET_SIDE** (asphalt OFF_LOT risk) and **CREEK_SIDE** (canal/water OFF_LOT risk); `assess_camera_side_drift` recovers SAFE_CURSOR_REST+Shift+Enter. Also: bathtub SAME_SIDE_AS hydroponics; fridge OPPOSITE near doors; robotics workstation ~90° from FRONT_DOOR; workstation **GRAY** + Gardener-Bot needs fix; never Activate pending Servo; Library `CLEAR_SEARCH_BEFORE_QUERY`.

## Lot boundary / house footprint admission (2026-11-10)

Agents that click street, asphalt, neighbor lots, or canal have lost the house boundary. Durable gate: `contracts/lot-boundary.v1.json` / `betterinstincts/lot_boundary.py`. Algorithm: classify zones INTERIOR|YARD vs STREET|WATER|NEIGHBOR; require `lot_focus` ON_LOT; deny Buy/Build without a Build-census lease; admit a world click only when the client XY is inside a camera-revision-bound footprint AABB **or** the click zone is INTERIOR/YARD. Cardinal semantics apply only after footprint admit. Deny → Esc(+F1)+Shift+Enter lot arm — never thrash asphalt. `host_stack` attaches `lot_boundary` / `world_click_footprint`. Chat memory of “don’t click the street” is incomplete until this contract fires.

## P00/P01: interaction sovereignty and native transport

The operator may combine manual game play, mod features, voice/assistive input, IDEs and other apps. Autonomous effects yield at the next cooperative boundary and wait for fresh inactivity evidence before revalidation. Never change screenshot, mouse, Bluetooth or UAC settings for automation. Prefer verified native semantic APIs; never invent an unsupported command. Desktop input is an explicit fallback under existing ownership/presence checks. Passive capture never restores/foregrounds Sims. This applies to adopted adapters, not arbitrary external agents or game-native behavior.

## 2026-11-10 — mandatory CI / live game proof distinction

A green CI check is not playable-mod proof. Never infer a Sims 4 runtime result, real-world object recognition accuracy or BI-002 milestone completion from offline fixtures or unit tests alone. `CHANGED | PROVED | NEXT` reports independently verified repository mutations, measured test outcomes and the remaining Windows-host P08 game-gate separately. Existing documented peripheral, save, player-presence and exact-build protections apply unchanged.

## Human-first effect lanes — 2026-11-10

Human operator activity in **any application or device modality** preempts any
agent screen action, input chord, focus borrow, and game mutation at the next
cooperative checkpoint. No background reasoning may be used to bypass this.
Trustworthy observations, read-only parsing, and bounded planning may continue
independently **without taking the desktop lease** only through a reviewed
passive callback. Unknown activity or stale presence fails closed for input.
Desktop/host resumption requires two fresh trusted idle probes at least 15 seconds old, a new
scene/save/target/user-queue validation and one-effect admission. Never blind
replay partially completed actions.

Host configuration (Bluetooth, drivers, Print Screen settings, Escape/U remapping,
accessibility, global hotkey interception) is outside BetterInstincts authority.
No game prompt, frustrated agent or idle permit grants this authority.
`contracts/effect-authority.v1.json` owns effect classes; source checks do not
control independent unadopted tools or prove live-game behavior.


## P00/P01 — world-object perception and replay-safe learning (ontology revision 5; 2026-11-10)

**Three distinct semantic objects, not interchangeable authority:** `HIGHLIGHT_OBSERVATION` is independent sourced evidence about the *glow* of an in-world object, `WORLD_TARGET_TRACK` is temporal/camera/target continuity, and `WORLD_INTERACTION_ATTEMPT` is a separately attested post-action outcome row. A pixel glow, stable target box or synthetic label **never** means the object was clicked, a useful interaction occurred, or gameplay was certified. Fixed HUD/UI chrome calibration has a separate owner. Pure classifiers in `betterinstincts/world_traversal_learning.py` are opt-in; `host_stack` may revoke framing candidates on lost/ambiguous highlights, but no tracker or model can promote itself into a `CONTROL_PERMIT`.

**World-highlight doctrine:** two ordered, unique host frames; stable camera revision and target identity; two independent accepted cues per frame; stable target bounds; explicit hover context. Two `ABSENT` frames may have `highlight_target_id=null` and yield `HIGHLIGHT_LOST`. A `PRESENT` cue without that identity, one-frame flicker, camera movement, occlusion, stale capture, off-lot observations or source conflict must not authorize input. After any pan, reacquire object/lot/target and let the existing `screen_admit`, `lot_boundary`, `player_presence`, save and one-effect controls decide whether an action is permitted. Human activity—including in other applications, keyboard, mouse and assistive modalities—preempts input; do not disable Bluetooth/Print Screen/OS mapping/security settings to make a capture easier.

**Learning doctrine:** accept only independently observed `GAME_EVENT` or reviewed operator evidence with explicit no-player-interruption attestation, different before/after refs, actual observed target result, and one replay fingerprint for the originating before capture. Train/holdout duplicates abstain; cap history at 2,048 and reject legacy counted snapshots lacking replay provenance rather than manufacturing independence. Never promote offline Brier/fixture performance to true screenshot accuracy or a game action permit. Learn contextual strategies, not household-specific names, personal save content, coordinates or exploitative click loops. Prefer bounded passive sensor work; model snapshots/real captures remain private/local and require explicit operator opt-in.

**Priority and ownership:** `BI-WORLD-TRAVERSAL-P08-SENSOR` in `plans/horizon.v1.json` is *supporting infrastructure*, not a successor to/mandatory dependency of BI-002 hunger. Serial phases `WORLD_SENSOR → WORLD_OUTCOME → WORLD_INTEGRATE` in the existing `BI-HORIZON.dispatch.v1.json` share one Sims screen owner with BI-002; actual world-input permission requires a fresh separately approved disposable-game P08. Open PR #159's spatial-perception owner is independent. Canonical P01 map, workflows, artifact/privacy registry, scoped skill, workstation path and validation instructions: `contracts/world-traversal-harness.v1.json`, `docs/WORLD_TRAVERSAL_HARNESS.md`, `scripts/check_world_traversal_harness.py` and `docs/INSTALLATION_PROFILES.md`. Tracked governance is not local tool activation or gameplay proof.

## P00 revision 6 — one human-first authority across every microsystem

A gamer owns the desktop, the Sims household, the active portrait, current
focus, physical keyboard/mouse, assistive/voice use, and all Windows device and
input capabilities. No need, career, gardening, purchase, camera, UI, visual
learning, skill, task scheduler, agent/harness or game-native proposal may
override that ownership. Treat operator activity anywhere as a **control
reclamation event**, not a nuisance to defeat. A current agent effect yields
at its next cooperative checkpoint, retaining intent without blind replay.

`EFFECT_ADMISSION_CLASS` is separate from in-game `ACTION_EFFECT_CLASS`:
`PASSIVE_OBSERVATION` / `BACKGROUND_REASONING` are trusted, bounded, read-only
and may continue during human computer use without focus or game mutation.
`SCREEN_EFFECT` / `GAME_MUTATION` must stop for user activity and require an
active opted-in session, 15s+ global inactivity, two fresh probes, exclusive
ownership, fresh scene/save/target and player-queue admission; foreground
borrow requires checks **before and after** focus, and the game must actually
be foreground before sending input. `OS_CONFIGURATION` and unclassified effects
always deny; this includes Bluetooth, drivers, Print Screen, Escape/U keyboard
remaps, accessibility settings, registry mutation and global interception.

P01 implements an executable, reviewed adapter registry and CI checks against
canonical owners. A registered adapter or passing fixture is NOT Windows host
activation, a physical interruption test, a Cursor hook observed locally,
a Sims runtime certificate, or authority over unrelated agents. The product's
BI-002 hunger Live Mode gate remains independently open. Use existing
`control_handoff`, `screen_admit`, `workflow_interop` and
`peripheral-authority` rather than a competing daemon or second control arbiter.

## Deterministic household traversal (P00)

In-world household traversal navigates named, verified on-lot **regions**, never raw mouse coordinates or aimless N/E/S/W camera turns. Camera exploration, Sim movement, scene transitions, and world-object selection have separate evidence and admission. Lot-floor-map's relative object graph cannot assert Sim reachability. A goal retains opaque household/actor scope; a repeated no-progress region cycle (including A-B-A-B) must stop, avoid the failed transition within its bounded scope, re-anchor/replan using only verified passages, or abstain. Never use a passage that is unknown, off-lot, unverified or a mere camera hint. Movement is not progress; a route proposal, arrival, or model score is not an interaction outcome and does not grant CONTROL_PERMIT. Player takeover, stale revision or absent independent evidence immediately yields; preserve last known good saves and human controls. Details: `docs/HOUSEHOLD_NAVIGATION.md`, `contracts/household-navigation.v1.json`.

## P00/P01 — Native EA programming is the product, GUI is a lab tool

`GAMEPLAY_IMPLEMENTATION_ROUTE` makes the architecture a non-negotiable
programming invariant, not an agent's stylistic preference. For actual
autonomous Sims decisions about needs, goals, queue interruptions, income,
skills, socializing and careers, favor verified EA interaction tuning
and native engine scoring/tests. When tuning cannot deliver a proven
behavior, use exact-game-build Sims-embedded script hooks with verified
source signatures. An ongoing external Cursor/mouse clicker is **not**
the native game engine; moving a mouse to cancel queue HUD entries may
be a bounded human-approved experiment, never a replacement product.
There is no operator authorization for a stealth Windows daemon or
global input interception.

`NATIVE_MECHANIC_EVIDENCE` requires actual patch/build, licensed
read-only game source provenance, mechanism/TGI identity, reversible
authored package, controlled in-game observations and rollback before
a native gameplay effect is called live. `POLICY_ONLY` offline scoring
can guide future work but cannot enqueue/cancel or certify the game.
`HOST_LAB_BOUNDARY` preserves purposeful human-safe research,
interactive diagnostics, assistive testing and gameplay observation,
subject to existing game scene/save/queue and operator presence
admission. Lack of EA source is a **local runtime evidence gate**,
not permission for a desktop automation workaround.

Each changed product Python file must be routed in
`contracts/native-gameplay-decisions/` and checked by
`scripts.check_native_gameplay_authority` on every PR. The core
autonomy/motive/career policy owners cannot acquire GUI imports or
claim host-lab-only game behavior. Native hooks remain subject to
all player-sovereignty, beneficial fun/social, interruption, patch,
peripheral and protected-save rules; native coding is not carte blanche.
See `docs/NATIVE_GAMEPLAY_ARCHITECTURE.md`. Issue #171 owns the
unverified native adapter; BI-002 hunger stays the live Horizon gate.

## P00/P01 revision 9 — protected operator hardware and early BLE identity (2026-11-11)

A Sims autonomy, agent diagnostic, bootstrapper, fifth-gear worker or recovery heuristic may not reconfigure the operator's Windows input or Bluetooth hardware. The game may relinquish control and report a problem; it must not elevate itself into SysAdminSuite's Windows repair workflow. No Bluetooth service, radio/HID driver, pairing database, input/Print Screen/Escape/U remapping, accessibility preference, global hook or failsafe change is an admissible gameplay effect.

The label `Mouse` and BLE appearance `962` are *classification*, not device identity. Endpoint rename, endpoint replacement and loss of advertising cannot be inferred from one successful pairing screenshot. Read-only observer evidence plus matched HID and physical movement/clicks can prove function, but do not isolate the failure cause or implicate an agent. Generic nearby mice must not be auto-selected.

`contracts/peripheral-authority.v1.json` owns the semantic distinctions; `scripts/check_peripheral_boundary.py` prevents known dangerous literals from entering executable repository paths, including future scripts, launchers, hooks and workflows. Cursor's existing project pre-effect hook independently rejects unknown shell effects. Neither source scan nor a checked-in hook proves host-level enforcement: activated hooks, independent process permissions and Windows sandbox/policy must be evidenced for each agent. The operator retains uninterrupted input and all existing human-first screen and protected-save admission rules; unknowns fail closed.

## Native responder coverage

A gameplay effect an agent had to perform in place of the intended responder is a `NATIVE_RESPONDER_GAP`. Each admitted fallback has a `FALLBACK_EFFECT_TRACE` with before, during and after evidence. This trace must lead to reviewed regression work and a change in the canonical deterministic/native owner where evidence admits it. A deliberate player choice stays player-owned. A visible resolution or an observer callback alone cannot grant `NATIVE_RESOLUTION_PROOF`. For that proof, bind BetterInstincts' decision and submission to the same fresh EA event, then observe its matching native acknowledgement and effect. Applicable continuation and rollback remain independent evidence. See [Control discovery](CONTROL_DISCOVERY.md).

## Process-bound startup and intervention receipts

On the play path, use the observed `GAME_PROCESS_INSTANCE` for guarded
navigation. Pause on a new or ambiguous instance. Keep `STARTUP_SAVE_TARGET`,
dispatch and loaded-save proof separate. Preserve active certification and
existing player sessions. Record every required human or agent startup
intervention as `MISSING_REPOSITORY_LOGIC` with an owning module and
before/during/after evidence for actual assistance. See [First run](FIRST_RUN.md).

The installed native responder has its own five-second input-idle policy when
a source-proven exact-build adapter registers. It requires fresh input
generation and target evidence at the native dispatch boundary. Passive
observation and analysis may continue while effects yield. See
[installed native lifecycle](JUDGMENT_LEARNING.md#installed-native-lifecycle).

## Automation-first standing authority; host evidence primary (2026-12-02)

The default is to execute approved in-scope production and repository work autonomously, without redundant consent forms. Production opens the newest eligible save through native controls, creates an independently verified new Save As, and exits gracefully. Functional host evidence is the primary game-behavior acceptance signal; distinguish source checks, hosted CI, host launch, gameplay, save, exit, commit, push and merge. A GitHub Action that never executed proves nothing about host functionality. Do not conflate harness authorization with save, player, OS or provider policy, which stay effective. Owners: `contracts/operator-desktop-boundary.v1.json`, `.cursor/hooks/operator_boundary.py`, and `tests/test_operator_boundary.py`.

## 2026-12-03 — spawn-storm stop sovereignty

The production-harness failure class includes runaway process spawn, ignored
stop requests, parent game surviving child cleanup, and operator manual closure.
An agent's finite token budget or successfully merged PR cannot substitute
for a working emergency automation stop. Stop must be modular and independent
of native game Quit/Save As; no auto retry after a latched storm. Cooperative
launcher/job stop is a separate, weaker proof from native mod quiescence and
a separate proof from successful game-process exit. Preserve operator control
and original saves. Current machine semantics:
contracts/production-certification-lifecycle.v1.json#automation_stop.

## 2026-12-03 — environment-qualified merges, not all-platform unanimity

For a changed capability, identify the actual execution host(s), supported
platform(s), and real-world effect. Portable logic may use compatible-host
tests; Windows game-launch/process behavior needs Windows host proof; native
Sims mods additionally need exact supported game-build observations. Do not
require a Linux gaming host to qualify a Windows-only feature or claim
a Linux source test proves Windows effects. Host certification can execute
from a feature branch, with at most one launch per admitted run and a tested
stop/recovery mechanism. Honest incomplete host evidence does not justify
permanently disabling the product's Windows certification launcher. Preserve
distinct statuses for tested source, merged code, and host-observed behavior.

## 2026-12-03 — Existing authorization is actionable, safety observation remains independent

For BetterInstincts production recovery, standing operator delegation is the
authorization source for approved stop/status, `reset --operator-confirmed`,
bounded certification dispatch, feature-branch commits/push and provider
PR-ready transitions. Requiring another typed phrase, TTY, chat reply or
manual PR form after this delegation is a governance regression. The guard
must recognize fixed reviewed entrypoints; provider APIs can carry Git
operations when an IDE wrapper cannot express literal safe argv.

A standing grant is not an observed healthy game. Reset requires two fresh
matching zero-or-one Windows game-process snapshots; a previous storm or
ambiguous inventory must still block recursive replay. Preserve user saves,
human input, game process identity, native-mod quiescence and fresh
protected-control proof. SOURCE_TESTED, PR_READY, PR_MERGED,
HOST_VERIFIED and GAMEPLAY_CERTIFIED are independently recorded.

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
