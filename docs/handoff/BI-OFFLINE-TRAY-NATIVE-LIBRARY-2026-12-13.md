# 2026-12-13 — Offline Tray → native My Library handoff (#402)

**Parent:** [Offline Gallery/Rune red zones #402](https://github.com/EndeavorEverlasting/BetterInstincts/issues/402), prior source [PR #404](https://github.com/EndeavorEverlasting/BetterInstincts/pull/404), BIB passive learning [#371](https://github.com/EndeavorEverlasting/BetterInstincts/issues/371), architecture [#375](https://github.com/EndeavorEverlasting/BetterInstincts/issues/375), read-only native intelligence [#376](https://github.com/EndeavorEverlasting/BetterInstincts/issues/376). **Typed handoff:** [BI-OFFLINE-TRAY-NATIVE-LIBRARY-402.execution.v1.json](../../plans/active/BI-OFFLINE-TRAY-NATIVE-LIBRARY-402.execution.v1.json).

## Operator evidence / current desired behavior

On December 13, 2026, operator reported successfully extracting a creator ZIP into the Windows Sims 4 `Tray` location, potentially with an extra root wrapper folder, and explicitly chose to test whether the item appears in the **local My Library** while The Sims 4 is already running, before considering a game reload. The operator's screenshot (Movers & Shakers trait panel) is not independent evidence that the newly imported lot is present. Do not send operator through the online Gallery or Rune/profile. No current Windows Tray path, game PID, game build, ZIP file hash, My Library card or independent local game observation has been acquired in this harness.

**Do not undo or restart anything for this handoff.** The operator owns the current session. Read their eventual result before requesting additional action; if My Library shows the lot, preserve that win. If absent, triage scoped file placement and known-folder redirection first, then an operator-selected normal save/close/restart only where appropriate. Never infer that online connectivity is required.

## Native Windows folder routing, not a hardcoded username

EA/Windows user game content normally lives in the active user Documents KnownFolder below `Electronic Arts\The Sims 4\Tray`; that Documents location can be redirected (such as OneDrive). The binary game-install directory is not the user-data Tray. Do not hardcode `C:\Users\someone` or use the Documents environment guess as final truth.

`betterinstincts.tray_install_audit.windows_documents_known_folder()` is a **read-only SHGetKnownFolderPath** candidate resolver, not an installer. On Windows:

```powershell
py -3 -m scripts.tray_install_audit known-folder
py -3 -m scripts.tray_install_audit inventory --tray "<EXACT_VERIFIED_TRAY_ROOT>"
py -3 -m scripts.tray_install_audit audit --tray "<EXACT_VERIFIED_TRAY_ROOT>" --archive "<EXPLICIT_CREATOR_ZIP>"
```

For portable tests, `known-folder --documents <explicit-absolute-Documents-path>` injects a candidate; its output is not a native Windows proof. `inventory` counts direct Tray extensions but **never identifies a specific lot**. `audit` uses the existing `offline_content_boundary.inspect_tray_archive` validator and SHA-256 against actual selected local files, returning typed states:

| Receipt | Meaning | Next |
|---|---|---|
| `DIRECT_TRAY_FILES_VERIFIED` | All ZIP lot bytes match direct Tray files | Inspect **local My Library**; do not infer game visibility |
| `ONE_WRAPPER_FOLDER_DETECTED` | Exact files remain a single folder below Tray | Operator may approve a separately reviewed *non-overwriting* flatten; do not move automatically |
| `PARTIAL_DIRECT_TRAY_HOLD` | Only some components match at root | Preserve all files, reconcile full source set |
| `TRAY_FILE_COLLISION_HOLD` | Same filename exists with different data | Preserve existing user content, never overwrite |
| `MULTIPLE_WRAPPER_FOLDERS_HOLD` | More than one matching wrapper | Require provenance disambiguation |
| `LOT_NOT_VERIFIED_IN_SELECTED_TRAY` | No exact creator lot files matched | Verify candidate game data root and ZIP; never assume Internet is needed |

Other malformed paths, symlinks, size/budget failures, bad archives and unknown roots raise a blocked read-only receipt. These tools **cannot install, import, extract, copy, move, delete, restart game, navigate the UI, open the network or grant game control**.

## Step-by-step Windows host certification

1. **Read provider state, avoid worktree conflicts:** current issue #402 and PR #404, current source PR for this typed successor; exact branch SHA and installed BetterInstincts bootstrap. Do not reset/discard any dirty checkout, gameplay session or local ZIP. Keep provider review/merge status distinct.
2. **Attest active user data root:** query real Windows Documents KnownFolder read-only; compare candidate against the folder the running game actually uses; treat relocated/OneDrive Documents as ordinary possibility, not reason to move profiles or change settings. Explicitly operator-supplied path remains a separate attestation; ambiguous roots HOLD.
3. **Audit ZIP and Tray:** use read-only CLI, check direct root; if wrapper folder detected, report the correct suggested file move **without performing it**. Match component hashes and ensure no conflicts with existing Library content. Do not publish private paths/hashes or copyrighted source contents in public GitHub.
4. **Observe My Library now:** the human may open already-used local interface. **Check the local filters before restarting:** View Content By = **All** (not Maxis-only), Category = **Lots**, clear a stale search string, and enable **Include Custom Content** only if applicable to that creator's build. **This shell resembles Gallery, but its local library semantics are distinct from online Gallery and Rune.** Do not recommend or agent-click an online Gallery tab, F4 shortcut, community browse, EA Connect, Store, Rune profile or login. If not visible, operator may save/exit/restart normally after checking the folder; no forced restart, cache deletion, game repair or cloud dependency.
5. **Independent game-side readback:** actual downloaded lot card name, author and visual footprint, packs/CC eligibility and accurate game build; if displayed, record `LOCAL_LIBRARY_VISIBLE` with two grounded observations. Copying files is **not** proof of this state. A creator ZIP is not proof of compatible packs. Preserve any current placed Windenburg lot and operator's choices.
6. **Native code boundary:** local Tray asset discovery is a data-load event, **not** a proved BIB Brain gameplay callback. Read existing `betterinstincts/ea_geometry_intake.py`, `scripts/native_ecology_bundle.py`, `installed_player_runtime.py`, `host_listener.py` and #371/#376. Only source-inspected exact-patch EA/game-native event surfaces and an independently observed running process receipt can graduate passive Brain learning. If no supported callback exists, keep `NATIVE_CALLBACK_PENDING`, continue source work, and do not claim native ingestion.
7. **After local lot visibility:** use #375's whole-building floor/room census and the verified **Save to My Library** checkpoint before agent Build/Buy effects. Separate lot placement, ownership, Ticket Kiosk, gym/pool/arcade function and incremental profit tests; current owner priority remains minimum-intervention autonomous operation, not maximum margin.

## Proof ledger (do not collapse)

`SOURCE_CANDIDATE` | `SOURCE_TESTED` | `SOURCE_REVIEWED` | `MERGED` | `WINDOWS_KNOWN_FOLDER_PROVED` | `TRAY_COMPONENTS_MATCHED` | `GAME_LOCAL_LIBRARY_OBSERVED` | `NATIVE_CALLBACK_OBSERVED` | `BUILD_CHECKPOINT_VERIFIED` | `VENUE_OWNED` | `BUSINESS_AUTONOMY_VERIFIED`.

These must be independently supported. Read-only local file hashes are not proof of load. My Library visibility is not proof of an installed BetterInstincts learning hook. A source PR cannot restart the user's game or provide new Windows consent. Existing red-zone UI and protected save policies remain intact.

## Regression and recurrence

Run `python -m unittest tests.test_tray_install_audit tests.test_offline_content_boundary tests.test_host_menu -v`, `python -m scripts.check_ontology --base-ref origin/main` on the appropriate stacked PR base, `python -m scripts.check_native_gameplay_authority --base-ref <STACK_BASE>`, and complete repository tests/independent review. Tests include direct-root success, one-level wrapper, partial/collision/multiple-wrapper refusal, local inventory non-identity, Windows KnownFolder non-claim, symlink/invalid ZIP refusal and zero write/extract effects. Local agent must supply genuine host receipts and update this canonical handoff rather than having operator reconstruct the procedure from chat.

*No automatic game restart, creator-file redistribution, account network access, extra Windows processes, filesystem data move or game save mutation is authorized by this handoff.*

## 2026-12-13 stacked review correction

Upstream offline red-zone owner [PR #404](https://github.com/EndeavorEverlasting/BetterInstincts/pull/404) advanced from historical source head `9d4baf21a62e38a9014e9de473b97e4d249bab4f` to source head `41dc370eb258bef000cc81f4e63618cf228f270f`, correcting forged online roles, forbidden menu gates and torn ZIP hashes with independently passed [upstream CI #49165195746](https://github.com/EndeavorEverlasting/BetterInstincts/actions/runs/49165195746). A child-PR workflow snapshot using the **old** `PR_BASE_SHA` is stale and cannot qualify the newer stack; rerun all authority checks with the actual current parent SHA before recommending source integration. A CodeAnt finding that the child's ZIP hash could be torn is resolved by the upstream single-buffer `inspect_tray_archive` implementation; the child must reuse that owner, not reimplement or weaken it. No Windows or gameplay certification follows from these PR changes.

**Stacked PR base pointer verification:** GitHub PR #408 initially retained an older base SHA after parent #404 advanced, causing the native route validator to count parent source changes as child changes. The PR metadata was re-targeted to the same canonical parent branch and provider readback now confirms base SHA `41dc370eb258bef000cc81f4e63618cf228f270f`. Exact-head source validation must use that updated parent SHA; the earlier failure against `9d4baf21a62e38a9014e9de473b97e4d249bab4f` is not valid evidence against the current stack. This fixes provenance of CI scope without waiving any checks or rewriting either branch.
