# Offline-first Sims content boundary — Gallery/Rune red zone (#402)

**Owner:** [issue #402](https://github.com/EndeavorEverlasting/BetterInstincts/issues/402), machine owner [contracts/offline-content-boundary.v1.json](../contracts/offline-content-boundary.v1.json), source-only policy `betterinstincts/offline_content_boundary.py`. Preserve `contracts/host-menu.v1.json#offline_guard`, `AGENTS.md`, `docs/BUILD_LIBRARY_CHECKPOINT.md`, BIB [#371](https://github.com/EndeavorEverlasting/BetterInstincts/issues/371), architecture [#375](https://github.com/EndeavorEverlasting/BetterInstincts/issues/375), native source intelligence [#376](https://github.com/EndeavorEverlasting/BetterInstincts/issues/376), and source-only [PR #399](https://github.com/EndeavorEverlasting/BetterInstincts/pull/399).

## Operator decision / correction

No BetterInstincts operator, agent, learner, recommendation, UI route, lifecycle or business-building plan may **assume access to EA Gallery, Rune/account creator/profile, Marketplace, Store or EA Connect**, or transition there during agent-controlled game sessions. These are **online red zones**, not a menu-discovery fallback. Never click Gallery/F4, Rune, Connect, sign-in, Store or Marketplace to acquire a build. This is a restriction on agent-driven behavior; it does **not** revoke the human player's right to use their own account or decide their own content.

The screenshots show `Movers & Shakers` in **My Library**; a different search for Infinity returned no matching local lot. The two screenshots are not proof of any native/hidden Infinity asset. Likewise a public Gallery web listing is **not** an independent downloadable Tray archive or evidence of local installation.

**My Library is local**, even though its user-facing chrome is shared with Gallery. The `library_home` and `library_detail` scene identities and `gallery.my_library_search_*` controls remain distinguishable from `gallery_home`/`gallery_detail`. An agent may evaluate already observed local My Library content without any network connection, but may not use a Gallery-online entry button as an assumed way to get there. When not already on verified local Library UI, only an operator-selected local route may establish access. The `Save to My Library` building checkpoint remains authorized through its separate player-first, scene/save, whole-lot and before/after proof gates.

## Enforcement and non-admission

- `scenes.propose_transition` rejects destination `gallery_home`, `gallery_detail`, `marketplace_home`, Rune/profile, EA Connect and online-account scene tokens, even though the historical scene graph describes manual-only transitions. An older graph entry is documentation, never permission.
- `fixed_ui_click_map.is_forbidden_target` marks `live.top_gallery` and similar online controls denied, even when an old cached click ledger lists the hit as verified. `contracts/fixed-ui-click-map.v1.json` marks the Gallery target **FORBIDDEN_AGENT_ONLINE** while preserving `gallery.my_library_search_field` and `gallery.my_library_search_clear`.
- `assess_navigation` never grants gameplay, UI input or network authority; local Library assessment requires a fresh, independently qualified local view. A reported OPEN/AVAILABLE screen does not override consent, control ownership, save classification, patch/focus checks or on-screen red zones.
- The current source checks cover these route owners, **not every external third-party browser, native game callback, runtime hook or mouse actuator**. The Windows lab must certify effect-adapter enforcement separately and add any newly discovered entrypoints to the same owner, not create a parallel policy.

## Source acquisition order (strict, no online-game dependency)

1. **Already installed game / pack resources:** host-owned, explicitly scoped read-only native resource and lot metadata inspection on exact supported build. No EA resource copying/republication, save modification or guesses about hidden Gallery builds. `NATIVE_INSTALLED_RESOURCE` is read-only metadata evidence only.
2. **Existing local My Library / Tray:** enumerate an authorized, scoped local candidate; do not scan entire profiles or copy unrelated files. An operator screenshot may establish that a lot appears in their Library, not its exact file hash, compatibility, alterability or pack dependencies.
3. **Creator-distributed offline Tray archive:** from an independently verifiable creator or legitimate community mirror **outside the game**, never by opening Gallery/Rune or logging in via the game. Capture creator, title, original page, license/reuse rights, pack dependencies, published archive URL and acquisition timestamp; only a successfully downloaded, manually selected ZIP can be inspected. `inspect_tray_archive` validates structure/CRC/hashes in place, rejects traversal, duplicates, executable/script/CC formats, symlinks, oversize or incomplete lots. **It never extracts, imports, copies, installs or approves actual gameplay.**
4. **Authorized new build:** only if reuse/compatible local lot is unsuitable, after complete lot/stories/rooms census, confirmed pre-mutation My Library backup + readback, verified target and funds, and existing native or host-lab effect admission.

A site can offer online information and an offline installer without becoming a game-online requirement. External web research or a direct creator download remains an explicit separate source-acquisition operation, not a Sims game effect. A webpage carrying only **Add to Library / Gallery download** is not a Tray file. Creator attribution and permission are not inferred from file extensions or hashes.

### Current public candidate ledger

The machine-readable [offline lot candidates](../contracts/offline-lot-candidates.v1.json) preserves each item independently:

- **Movers & Shakers** — user screenshot shows Maxis item in offline My Library; inspect local game build and actual layout before changing it.
- **Gym + Pool: Base Game — lwiwanto** — real [EA listing](https://www.ea.com/games/the-sims/the-sims-4/gallery/item/FV7t3u1ZTCy2a0HdlX7cdQ%3D%3D) with pool/boxing, 30×20 and listed Get to Work dependency. A creator-authorized **independent Tray archive is NOT verified**; do not direct agent to EA Gallery.
- **Modern Small Gym — jeisse197** — [The Sims Resource item 1347491](https://www.thesimsresource.com/downloads/1347491) describes outdoor pool, 2 fitness floors, reading and computer gaming space, no CC, 30×20. Publisher says it was designed using all expansion/stuff packs; local pack compatibility and archive are **unverified**. This is a more directly relevant *offline creator-download candidate* than an unverified Infinity Gallery search.
- **Community Gym & Pool — Create4Sims** — independently verified [publisher-hosted CurseForge ZIP file ID 7239279](https://www.curseforge.com/sims4/rooms-lots/community-gym-pool/files/7239279), posted November 19, 2025 (listed size 218.4 KB), and the [creator's Patreon post](https://www.patreon.com/create4sims/posts/community-gym-no-140522772). Creator lists Base Game + Adventure Awaits. **All Rights Reserved; do not reupload or claim the build.** Direct binary download failed in this runtime: ZIP bytes, local hashes and installed game/pack compatibility are NOT certified. Official independent creator download is a route *outside the Sims in-game Gallery* and no in-game login is required.

These are discovery candidates, **not** assets copied into Git, installed into anyone's game or tested playable.


### Local agent executable entrypoint

For safe read-only target checking and creator ZIP inspection, local agents run:

```powershell
py -3 -m scripts.offline_content_boundary route --target gallery_home
py -3 -m scripts.offline_content_boundary route --target rune.tab
py -3 -m scripts.offline_content_boundary route --target library_home --local-library-verified
py -3 -m scripts.offline_content_boundary inspect --archive "C:\\staging\\reviewed-lot.zip"
```

Red-zone commands return nonzero and a typed `DENY_ONLINE_RED_ZONE` receipt. A passing Library or ZIP receipt is not an input, install, copyright, pack compatibility, source authenticity, or game-effect permit. `inspect` accepts only an explicitly supplied offline ZIP path; the program performs no network lookup, browser authentication, extraction, or Tray installation. The file path is merely a command example, not evidence of a file existing on a host.

## Quality gates

Source canaries: `python -m unittest tests.test_offline_content_boundary tests.test_scene_map tests.test_fixed_ui_click_map -v`; `python -m scripts.check_ontology --base-ref origin/main`; `python -m scripts.check_native_gameplay_authority --base-ref origin/main`; `python -m scripts.check_scene_contract`; full repository suite and independent exact-head review. Preserve red-zone and local-library negative tests as mandatory recurrence safeguards.

Windows native gate: exact installed Sims build + packs + local Library metadata; read-only presence of candidate in installed game; successfully inspected original ZIP archive, checked creator rights, independent private hashes, and verified My Library appearance; only then consider an authorized local import or construction. Existing `Save to My Library` pre-mutation checkpoint, independent playable lot proof, and positive gaming-corner net-income A/B remain separate acceptance dimensions.

**Proof ceiling:** Offline policy/source tests cannot prove a downloaded lot, current native game assets, installed mod, business profit, native UI interception, Gallery accessibility, operator import or Windows gameplay. No online game action, EA login, live save, Windows settings or mods installation occurred in this source change.


## 2026-12-13 — Local extracted ZIP → Tray readback (stacked #402)

The operator reported a successful ZIP extraction to their Windows Sims 4 Tray and wanted to test local My Library *without restarting first*. This new portable source-only capability closes the reproducibility gap: [Tray audit module](../betterinstincts/tray_install_audit.py), [read-only CLI](../scripts/tray_install_audit.py), [unit canaries](../tests/test_tray_install_audit.py), [Windows native handoff](handoff/BI-OFFLINE-TRAY-NATIVE-LIBRARY-2026-12-13.md), [typed execution lanes](../plans/active/BI-OFFLINE-TRAY-NATIVE-LIBRARY-402.execution.v1.json).

Use `python -m scripts.tray_install_audit known-folder` to propose the current Windows Documents KnownFolder (honoring OS redirection), **not** to claim an authoritative active game folder. Use `inventory --tray <VERIFIED_TRAY>` for counts only; use `audit --tray <VERIFIED_TRAY> --archive <EXPLICIT_ZIP>` for direct-root component SHA matches or one-level wrapper detection. No extract/move/overwrite, game restart, player-input grant, EA service, Rune or Gallery navigation, automatic profile scan, or native game callback assumption. Component hash matches, local in-game My Library readback, real native callback and successful lot placement are independent proof dimensions. A game restart is a human-controlled fallback if the active game's Library does not refresh from newly copied files.
