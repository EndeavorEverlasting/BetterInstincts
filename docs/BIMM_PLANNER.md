# BIMM Dependency Impact & Patch Migration Planner — #364

**Candidate state:** Offline, read-only source feature stacked after PR #367. No provider-authenticated patch compatibility, Windows/macOS GUI certification, gameplay proof, download or automatic install is implied.

## Why this exists

Version switching without a legible dependency graph leaves the player uncertain which other installed mods may be affected. Game updates also change the applicable patch context without proving which newer mod releases are compatible. BIMM now uses its **existing** immutable, hash-verified local release library (not a competing Mods scan) for an explainable, player-controlled forecast.

## Features

1. **Dependency graph:** Select existing installed mod state or a reversible *what-if* cohort. Show exact mod/release nodes, declared game-build matches/unknowns/mismatches, missing packs, version-constrained dependency edges, detected cycles, transitive reverse dependents, proposed adds/removals/switches, and explicit blockers. A missing edge or unverified claim cannot become a green compatibility certificate.
2. **Future patch matrix:** Select an exact four-field target Sims 4 build plus player-reported enabled target packs. Check cached versions of every BIMM-installed mod. Retain the currently installed release only if it declares the target patch and packs. Offer one unique local matching alternative for manual evaluation; if multiple alternatives or none exist, **do not guess**. Evaluate the entire proposed cohort's dependency graph again; a mismatched dependent vetoes readiness.
3. **CLI + desktop:** The two views are exposed as offline CLI `graph` / `migrate` and read-only Tkinter buttons **Dependency graph** and **Patch forecast**. Both include blockers and evidence ceilings. They never install, uninstall or launch the game.

## How to inspect

Replace the paths and sample build values with your **actual selected Mods folder, separate BIMM library and observed game builds**. The example build strings below illustrate syntax only, not a latest/verified patch.

```sh
python -m scripts.bimm --mods-root "/selected/Mods" --library-root "/selected/BIMM-Library" --game-build 1.121.342.1030 graph
python -m scripts.bimm --mods-root "/selected/Mods" --library-root "/selected/BIMM-Library" --game-build 1.121.342.1030 graph --select dependent=2.0 --select helper=1.0
python -m scripts.bimm --mods-root "/selected/Mods" --library-root "/selected/BIMM-Library" --game-build 1.121.342.1030 migrate --target-build 1.122.1.1000 --target-pack EP01
python -m scripts.bimm gui
```

For `graph`, `--select mod_id=REMOVE` previews removing an installed mod without changing files. A graph's `DECLARED_MATCH_NOT_GAME_CERTIFIED` status means only that local, user-supplied declarations have no currently known rule conflict; it is **not** certification. `migrate` never writes or emits executable action authority. `MANUAL_REVIEW_REQUIRED` means at least one change needs deliberate player choice and independent patch evidence. `BLOCKED` means selected requirements are unmet, candidates are ambiguous/missing, or the target exact build is not declared compatible. Unknown claims remain a review state, not an inferred compatibility guarantee.

## Safety and source ownership

- `betterinstincts.bimm.BIMM` owns installed state and SHA256 verification of all BIMM-owned files. `betterinstincts.modlab` remains the only selected Mods-root inventory authority; the planner does not crawl arbitrary folders.
- Patch/build/pack metadata in a locally imported manifest is **user supplied**, never publisher authenticated by this source. A matching claim is not an installed Sims 4 game result.
- An active transaction journal, changed managed file, altered release hash, malformed manifest or linked local library fails closed. Foreign Mods files, saves and settings are not read or changed.
- Plans are bounded (100 selected mods, 2,000 cached releases and 2,000 dependency edges). Nothing is scheduled, background-enabled or downloaded. The existing `apply_profile` transactional mod installer remains the only owner of user-admitted BIMM-owned changes; the planning feature cannot silently call it.
- #368 owns verified creator/provider binaries. #360 owns actual game-host evidence. #361 owns the unrelated Feature Atlas trusted publisher, not third-party mod download.
- Historical rollback and operator gameplay permissions are never inferred from a planning receipt.

## Tests and proof

```sh
python -m unittest discover -s tests -p test_bimm_planner.py -v
python -m unittest discover -s tests -v
python -m scripts.semantic_preflight --consultation contracts/consultations/BI-BIMM-PLAN-EXPLAIN-20261211.v1.json --operation repo_mutation --file betterinstincts/bimm_planner.py --file betterinstincts/bimm_ui.py
python -m scripts.check_native_gameplay_authority --base-ref <exact-stacked-PR-base-sha>
```

Tests cover preserved saves/foreign Mods, unknown vs incompatible builds, missing/wrong dependencies, reverse impact, cycles, target DLC, ambiguity, exact cached upgrades, aggregate cohort veto, hash tampering, incomplete transactions, CLI wiring and no silent install. **Provider CI and review results must be observed at the exact PR head before claiming passing status.** Windows/macOS Tkinter interaction and Sims 4 installation/game behavior remain host-only evidence.

This follows the existing Strangler pattern: each recurring error is a typed decision + adversarial fixture in the owning codebase; no chat-only exception or parallel registry.

## Named immutable local mod presets

Save a chosen **BIMM-managed** configuration under a stable user-selected name in the separate BIMM library's `profiles/` directory. Each snapshot is an exclusive-create JSON file (no overwrite), binding its selected Mods-root digest, exact game build, platform, enabled pack set, every mod ID/version and the SHA-256 digest of that cached release's manifest. No raw save contents, foreign Mods inventory, telemetry, network request or game hook are stored. This is separate from native Sims save selection.

```sh
python -m scripts.bimm --mods-root "/selected/Mods" --library-root "/selected/BIMM-Library" --game-build 1.121.342.1030 --pack EP01 preset-save --name my_household_setup
python -m scripts.bimm --mods-root "/selected/Mods" --library-root "/selected/BIMM-Library" --game-build 1.121.342.1030 --pack EP01 preset-list
python -m scripts.bimm --mods-root "/selected/Mods" --library-root "/selected/BIMM-Library" --game-build 1.121.342.1030 --pack EP01 preset-preview --name my_household_setup
python -m scripts.bimm --mods-root "/selected/Mods" --library-root "/selected/BIMM-Library" --game-build 1.121.342.1030 --pack EP01 preset-restore --name my_household_setup --game-stopped
```

`preset-preview` never writes. `preset-restore` requires affirmative stopped-game acknowledgment and revalidates the entire target cohort and all exact release SHA identities, existing installed-state hash integrity, named snapshot scope, patch/platform/packs, dependencies and unknown claims. It delegates to existing `BIMM.apply_profile` for one recoverable all-or-nothing BIMM-owned folder swap. Mod versions not in the selected preset are removed **only from BIMM's managed folder** after the preview and user confirmation; arbitrary third-party Mods remain intact. Game and publisher compatibility remain unproven. A missing/corrupt preset, symlink, foreign extra profile file, changed manifest, unknown patch, ambiguous dependency or incomplete transaction journal is a HOLD. Immutable named profiles have no delete/overwrite UI and no unattended auto-reapply.

The desktop offers **Save preset** and **Restore preset**, with a human-readable dependency/diff viewer before the game-stopped confirmation. Testing: `python -m unittest discover -s tests -p test_bimm_presets.py -v`. Snapshot writes are explicit local-library work; actual game effects are never inferred.
