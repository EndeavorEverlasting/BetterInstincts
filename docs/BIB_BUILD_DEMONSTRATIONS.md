# BIB Build/Buy demonstrations — source prototype and Windows certification

Owner: [Brain #371](https://github.com/EndeavorEverlasting/BetterInstincts/issues/371), architecture [#375](https://github.com/EndeavorEverlasting/BetterInstincts/issues/375), mode learning [#373](https://github.com/EndeavorEverlasting/BetterInstincts/issues/373). Preserve #372 launch-to-exit consent and #350 Strangler. This is **not** a second BIB learner or a shipped EA callback.

## User-facing outcome: reuse before build

Desired venue is **one** recreation business: gym + pool + optional small gaming corner, with hourly paid entry. The user prioritizes autonomy and requires actual incremental profit evidence before spending on a full gaming lounge. A venue is acceptable only if the installed game, owned packs, lot ownership/editability, zoning and ticket-kiosk eligibility are independently observed.

Candidate existing venues include the base-game **Movers & Shakers** gym in Willow Creek and compatible Gallery gym-with-pool lots. EA documentation explicitly permits an existing community venue to host a small business ticket kiosk. A Gallery name or published lot is a discovery lead, not proof it is in this user's installed Library or supported game build.

`recommend_reuse(candidates)` is a pure advisory ranker over **supplied verified** metadata. It does not inspect Windows, launch Sims, grant a purchase, or automatically create a venue.

**Building acceptance** (not satisfied by a design drawing, a code pass or a model claiming it learned):
1. Observe exact-build game, selected save classification, packs, editable lot type, existing built structure, owner permit, facility layout, funds and ticket-kiosk eligibility.
2. Reuse existing site where feasible. Before any agent-controlled lot placement or purchase, perform *all-floor and all-room* census and a confirmed **Save to My Library** plus model readback under `docs/BUILD_LIBRARY_CHECKPOINT.md`. Save As does not substitute.
3. Observe independently that gym, pool, kiosk and optional gaming corner are placed, accessible, functional and consistent with the player's requested aesthetic and spending constraints; preserve existing floors, rooms and stairs. Never use unsafe shell modifications or cheat a protected save.
4. For economics, compare paid customer-hours, admission receipts, operating expenses and net income for comparable business days before/after the *small gaming corner*. Scale to full lounge only after **observed positive incremental net profit** without unacceptable intervention cost. Do not claim attendance, duration or profit is automatically increased by game equipment.
5. Capture before/after visuals and in-game receipts with explicit authorship; verify game save and rollback independently if authorized. `DONE` requires playable in-game outcome, not a repository artifact.

## Executable portable seam

- `betterinstincts.build_demonstrations` validates exact-patch typed events: `CATALOG`, `CHOOSE`, `PLACE`, `UNDO`, `REDO`, `OUTCOME`. Each event carries a source- and author-qualified operation, sequence, opaque refs, separate before/after refs, explicit consent and outcome verification.
- `host_listener.observe_build_demonstration(session_id, supplied_event, explicit_opt_in=True)` receives events **independently of autonomy ticks** on an existing ACTIVE session; no automatic hooking or new screen owner.
- Bounded one-writer, atomic local `dist/host-listener/<session>/bib-build-demonstrations.json`, 128 events and 128 KB max. Replay is idempotent; conflicting or stale event fails closed. No raw keystrokes, screenshots, mic, arbitrary personal names, external upload, save contents or global OS hooks.
- Only an independently verified GAME_NATIVE PLAYER action followed by linked, distinct GAME_NATIVE PLAYER OUTCOME can become an **operator-review candidate**. UNKNOWN, AGENT or NATIVE authorship never becomes a player example; confidence never grants control.
- Do not install this prototype as a game hook or treat the `GAME_NATIVE` field as independently authenticated by source tests. The Windows adapter must establish trusted event origin.

## Windows-only remaining native binding and live proof

Local agent owns: inspect exact installed EA build and the currently installed BetterInstincts bootstrap; locate source-proven game-native Build/Buy callbacks, verify embedded Python/API compatibility, and bind callback to the existing listener/event port under opted-in local profile. Do not invent EA hook names. Start at launch/resume when supported (#372); where startup binding is inaccessible, report first-observed timestamp and pre-import gap. No auto game actions or restarts for this source prototype.

**Required certification ledger (independent fields, same commit/build/session)**:

| Dimension | Pass evidence |
|---|---|
| SOURCE | Python tests + ontology + native authority preflight on exact revision |
| COMMITTED | SHA and remote branch readback |
| REVIEW | Independent diff review and protected gates |
| MERGED | Provider merge readback, not PR creation |
| INSTALLED | Exact local deployed mod hash, compatible game process/build |
| LISTENER | A real, opted-in GAME_NATIVE build action recorded in local profile store with process/session correlation |
| LEARNING | Distinct before/after event retained, replay deduped, player author verified, review candidate displayed |
| GAME EFFECT | A separate, authorized build/lot trial passes full structure/library checkpoint, independent visuals and rollback |
| BUSINESS | Admission/cost counters prove small gaming corner's incremental net profit, or reject expansion |

**Negative host cases:** unsupported patch, missing native source, simulated event, unknown author, alt-tab, session pause/disable, shutdown, crash/reopen, replay, storage full, protected save, missing floor census, missing My Library checkpoint, unverified kiosk/lot, and failed profit delta. Any uncertain game effect is HOLD; preserve live last-known-good state and never blindly replay.

Portable SOURCE and repository governance may be reviewed/merged with explicit source-only scope and no host claims; INSTALLED/LISTENER/LEARNING/GAME EFFECT/BUSINESS remain Windows exact-build live-cert gates. This separation is a qualification boundary, not a reason for local agents to regenerate source code from scratch.
