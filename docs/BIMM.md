# BetterInstincts Mod Manager (BIMM) — Eighth Gear candidate

**Proof state:** Offline/local desktop application candidate stacked on PR #357, not a playable Sims mod or live-certification. Patch/build compatibility for the entire ecosystem is NOT claimed.

## Content refresh and safe game-restart lifecycle (#410)

**Canonical product name:** BetterInstincts Mod Manager (BIMM). Its desktop UI already uses this title. BIMM now has a read-only `refresh-plan` command for external Tray lots/rooms/households, package CC/gameplay mods, script mods, and unknown assets.

**User-observed:** On December 13, the externally imported 30×20 `gibbi point gym & pool` did not appear after returning to the main menu, but appeared in My Library after a full game-process restart. The earlier magenta outlines vanished by re-placing the original saved Library lot *without* restart. These distinct recoveries do not prove all content always requires a restart. EA's Gallery guide notes a restart may be necessary when installed content is missing (https://help.ea.com/en/articles/the-sims/the-sims-4/gallery/).

Example, no Mods root or Windows game required:

```sh
python -m scripts.bimm refresh-plan --asset-name "gym.trayitem" --import-complete --game-running yes --visible no --main-menu-retry
python -m scripts.bimm refresh-plan --kind SCRIPT_MOD --import-complete --game-running yes --visible unknown
```

The decision is **read-only**: all results include `execute_allowed=false`. Unknown import/type/visibility/process evidence yields instead of pretending a restart is necessary. If missing content warrants a restart candidate, future host-controlled close/relaunch requires fresh, independently observed completed save/current revision, ≥15s desktop-wide inactivity with dual checks, user not busy or dictating, current process and safe scene, exclusive interop lease, reconciled effects and explicit restart opt-in. Even all caller-reported green facts demand separate host authority and post-restart visibility verification. **No forced kill, silent save, repeated failed restarts, game/user save edits, Tray or foreign Mods mutations, daemon or automatic host restart.** Actual host integration and independently certified restart remain #360/#171.

The existing BIMM installer still only owns its managed Mods/BIMM folder and .package/.ts4script releases. Automatic safe Tray intake and native visibility detection remain future feature work.

## Delivered candidate

- **Seeded catalog:** six publisher/mod/community cards with official creator/source/repository links. No invented download versions, release hashes or patch support. All default cards are discover-only.
- **Local release library:** operator-selected separate directory, immutable per-ID/version file sets and SHA-256 digests; validate .package DBPF header and .ts4script ZIP central directory without executing mods.
- **Exact patch matrix:** four-part Sims 4 build, Windows/macOS, required packs and exact dependency versions. Unknown patch evidence requires an explicit manual override and is NEVER auto-selected.
- **UI:** Python Tkinter catalog, root selection, browse official source, import local release, pick version, preview, install/switch, uninstall, pin, opt-in reconcile, apply and recover.
- **Reversible lifecycle:** BIMM owns only Mods/BIMM; other Mods files, saves and settings remain untouched. Each transaction stages outside Mods, archives old managed files and state, uses same-filesystem directory renames, verifies hashes and keeps an interrupted-transaction journal.
- **Approved-pin reconciliation:** user pins an exact release identity to an exact build/platform and separately opts in. Reconcile is initiated explicitly and requires an affirmative game-stopped attestation. It is not a daemon or unattended patch monitor.
- **Complete product feature map:** contracts/bimm-feature-map.v1.json currently covers 65 capabilities and their implemented-candidate, existing-owner, partial, unknown and pending gates, with exact issue owners.

## Run the desktop UI

From a Python 3.11+ repository checkout:

    python -m scripts.bimm gui

Curated discovery cards appear without local folder access. Select the actual Sims 4 Mods folder, and a different BIMM library root **on the same filesystem**. Type the game's observed exact four-field version and platform. Import publisher-provided local .package/.ts4script files, label the actual release version and only verified supported game builds; blank means unknown. Select a cached version and use the preview/install controls. BIMM asks you to attest that Sims is stopped. It cannot verify the game process from this portable environment.

## Command-line example

Use real operator-selected paths and the actual observed build. The following build is a *format example only*, not the latest or certified patch:

    python -m scripts.bimm --mods-root "/chosen/Mods" --library-root "/chosen/BIMM-Library" --game-build 1.121.342.1030 sources

    python -m scripts.bimm --mods-root "/chosen/Mods" --library-root "/chosen/BIMM-Library" --game-build 1.121.342.1030 import --mod-id sample --version 2.0 --file "/chosen/sample.package" --supports-build 1.121.342.1030

    python -m scripts.bimm --mods-root "/chosen/Mods" --library-root "/chosen/BIMM-Library" --game-build 1.121.342.1030 preview --mod-id sample --version 2.0

    python -m scripts.bimm --mods-root "/chosen/Mods" --library-root "/chosen/BIMM-Library" --game-build 1.121.342.1030 install --mod-id sample --version 2.0 --game-stopped

    python -m scripts.bimm --mods-root "/chosen/Mods" --library-root "/chosen/BIMM-Library" --game-build 1.121.342.1030 pin --mod-id sample --version 2.0

    python -m scripts.bimm --mods-root "/chosen/Mods" --library-root "/chosen/BIMM-Library" --game-build 1.121.342.1030 auto on

    python -m scripts.bimm --mods-root "/chosen/Mods" --library-root "/chosen/BIMM-Library" --game-build 1.121.342.1030 reconcile --game-stopped

Use --ack-unknown on **manual install** only for an explicitly acknowledged unknown build. A nonmatching declared build is denied even with that acknowledgment. For an interrupted journal, invoke recover --game-stopped to restore the previous archived managed set.

## Read-only Mods map

Press **Map Mods** to enumerate package files and script-module overlap candidates under the explicitly selected Sims Mods directory using the existing bounded Mod Lab scanner, without modifying installations. The CLI equivalent is map --mods-root /your/Mods. This inventory is not a compatibility certificate; candidate conflicts and unknowns remain visibly unverified.

## Multi-mod bootstrap and repository visibility

The UI also has **Install cohort**. Supply comma-separated ID=version pairs, such as dependency=1.0,dependent=2.0; use ID=REMOVE to remove a managed mod. BIMM validates the entire proposed exact-version dependency graph before swapping the complete BIMM-owned directory as one recoverable transaction. No preexisting dependency ordering or partial intermediate installation is necessary. The CLI accepts profile --select dependency=1.0 --select dependent=2.0 as a dry-run, or add --apply --game-stopped to install. It never runs source-repository build scripts.

Choose **Inspect GitHub** on a catalog card with a GitHub repo link, or use the repos command, to read a bounded page of public publisher release tags/assets; the result is purely advisory. The operator still imports actual publisher-provided binaries with verified patches locally. This ensures several real project/repo choices are visible from first launch without fabricating installable versions.

## Source trust / product limitations

Local imports are user-supplied, not authenticated publisher releases. No static scan certifies gameplay, and one compatible mod does not certify a combination. The Mod Lab/Mod Manager in #356 and PR #357 owns hash-bound inventory, dependency and coexistence reports; BIMM's installed version selection does not replace those authorities.

The application includes opt-in, read-only public GitHub release-tag/asset inspection for the curated repositories. A GitHub tag or asset checksum does not establish Sims build compatibility, a license or permission to download; the returned metadata cannot trigger an install. The application does not download third-party binaries or clone/untrusted execute Git repositories. Publisher-specific adapters, independent version/license provenance and safe remote release ingestion remain #368. Background autonomous game-build detection and unattended installer are **not implemented**; approved-pin reconciliation happens only when the player clicks or invokes it. The current source cards intentionally have no installable binary before a local import.

A selected library and Mods root must reside on the same filesystem so the managed directory can be atomically moved. Previous files and state remain in the library's immutable history directory. After a crash, never launch the game until an unfinished BIMM transaction has been recovered with the game stopped; the manager fails closed on its journal. Do not purge history or foreign files. No app can establish Sims compatibility by extrapolating a file name.

## Verification

    python -m unittest discover -s tests -p test_bimm.py -v
    python -m unittest discover -s tests -p test_mod_manager.py -v
    python -m unittest discover -s tests -v
    python -m scripts.semantic_preflight --consultation contracts/consultations/BI-BIMM-20261211.v1.json --operation repo_mutation --file betterinstincts/bimm.py --file betterinstincts/bimm_ui.py --file tests/test_bimm.py
    python -m scripts.check_native_gameplay_authority --base-ref <actual-pr-base-sha>

The repository CI, independent code review, host UI test, installed-game Sims A/B and rollback certification are distinct gates. No CI result substitutes for a host/game certification.

## Owners

- #364 — BIMM Eighth Gear parent and installed mod lifecycle
- #356/PR #357 — release identity, Mod Lab and coexistence evidence
- #358/PR #359 — cross-host Feature Atlas
- #360 — authenticated local Sims host/live certification
- #361 — trusted remote publisher / release adapter
- #362/PR #363 — Strangler feedback, durable deterministic recurrence tests
- BI-002/#171 — native gameplay and protected player saves

Preserve all prior functionality and verify each implementation against its own evidence class before integration.

## Eighth Gear follow-on: Mod Health and ecosystem interoperability (#366)

The candidate adds bounded, read-only Mod Health reporting, including archives in Mods, broken/unreadable packages or scripts, duplicate SHA-256 contents, script-depth and resource/module collision *candidates*, exact build/pack/dependency warnings, managed-folder integrity, and explicit unknown/partial coverage. The UI exposes **Health scan** and **Import advice** (local normalized JSON only); CLI exposes `health` with optional `--external-report`. Observed local findings and untrusted third-party advice are separate. No cache deletion, file fixing, external report upload, official Mod Hound/PlumbBuddy API adapter or game/saves mutation is included. This advances selected health parity but does not claim full PlumbBuddy feature equivalence. See [BIMM Mod Health and competitive gap register](BIMM_HEALTH.md) and the 60-feature [machine Atlas](../contracts/bimm-feature-map.v1.json). Native integration/host certifications remain #360/#361.

**Issue ownership correction (2026-12-11):** #361 is the trusted Feature Atlas GitHub publisher and coverage owner. Mod creator/download provider authentication, approved binary acquisition and third-party ecosystem API integration belong to #368. The local normalized report reader in #366 is NOT a native integration.

## Eighth Gear additional features — dependency graph and patch forecast (#364)

Read-only `graph` and `migrate` CLI commands plus **Dependency graph** and **Patch forecast** desktop views now explain which exact cached releases depend on which other releases, transitive reverse-dependency impact, missing packs/build declarations, and candidate changes for an exact future Sims 4 patch. Unknown or ambiguous patch claims never trigger a guessed automatic switch. No game/Mods/save edits occur during planning; the existing BIMM-owned atomic transaction remains the only player-directed installer. See [BIMM planner](BIMM_PLANNER.md) and the 63-feature candidate [Atlas](../contracts/bimm-feature-map.v1.json). Source/CI/review/merge/host-game states remain separate.

## Named player-controlled BIMM profiles (#364)

BIMM now includes **Save preset** and **Restore preset**. A named preset captures exact BIMM-owned mod versions with manifest SHA and build/pack/platform context; it neither captures a Sims save nor changes installed Mods until the user explicitly restores it. Restoration shows a dependency/diff preview and then requires the stopped-game acknowledgment before calling the existing atomic, recoverable cohort installer. CLI: `preset-save --name ID`, `preset-list`, `preset-preview --name ID`, and `preset-restore --name ID --game-stopped`. No preset overwrite/delete, background switching or patch inference. See [planner and preset contract](BIMM_PLANNER.md).
