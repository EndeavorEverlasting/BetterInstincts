# BIMM × TwistedMexi Better Exceptions — independent diagnostic integration

**Scope:** Issue [#422](https://github.com/EndeavorEverlasting/BetterInstincts/issues/422); source-only, read-only candidate stacked above BIMM #364/#366. This is **not** a TwistedMexi source patch, native BE API integration, Sims live certification, or a third-party automatic mod installer.

## Ownership & provenance

- **Better Exceptions** is TwistedMexi's separately authored Sims 4 diagnostics mod. Its report is diagnostic evidence, not proof that the reporter caused the failure.
- **BetterInstincts** owns its game-autonomy implementation. Existing exception issue [#394](https://github.com/EndeavorEverlasting/BetterInstincts/issues/394) and source triage PRs #395/#396 separately investigate the Fairy CarryWingProxy stack; do not replace them with this general-purpose BIMM adapter.
- **BIMM** owns local mod inventory, health presentation and explicitly admitted reversible management in the existing managers. Reuse `betterinstincts.modlab` and `betterinstincts.bimm_health`; no second scanner or gameplay exception hook.
- **Publisher rights and updates** remain #368. **Native game-host trials** remain #360 and BI-002/#171. No third-party files are altered, uploaded, executed, or implicitly adopted as BIMM-owned.

## Installed vs reported vs blamed — independent claims

| Question | Adapter evidence | Meaning |
| --- | --- | --- |
| Is a recognizable script archive in the selected Mods inventory? | Exact case-insensitive `tmex-BetterExceptions.ts4script` filename candidate; Mod Lab parser issues/depth | `ONE_FILE_CANDIDATE_NOT_RUNTIME_LOADED`, `MULTIPLE_FILES_AMBIGUOUS`, or `CANDIDATE_NOT_SEEN`. Name is not authenticated creator identity. |
| Did Sims load it? | No game event observation from this adapter | `UNKNOWN`. |
| Which version is installed? | No verified creator manifest/hash | `UNKNOWN_UNTIL_PUBLISHER_VERIFIED`. |
| Is a report supplied? | An explicitly selected local HTML file, bounded and sanitized | Report version, time, game build, signature are self-reported text, not independently authenticated. |
| Does the report resemble Fairy wing/proxy failure? | A narrow Reason/category-window match of `si_SatisfyConstraint_Fairy`, `object_CarryWingProxy`, `NoneType`, `attach_interaction`, and `satisfy_constraint_interaction` | Related to #394 **only as matching signature**, not a proven root cause. |
| Did BE, MCCC, WickedWhims or BI cause the exception? | No isolated game baseline and load-order trials | `UNKNOWN`. |

## Run on a user-selected local Windows (or other supported Python) machine

Use the actual exact four-part game build and **explicit** Mods and separate BIMM library roots. These commands do not discover a user folder, collect hidden logs, or modify game files.

```powershell
python -m scripts.bimm --mods-root "C:\<selected>\Mods" --library-root "C:\<selected>\BIMM-Library" --game-build 1.121.361.1020 better-exceptions --report "C:\<selected>\BE-ExceptionReport.html"
python -m scripts.bimm --mods-root "C:\<selected>\Mods" --library-root "C:\<selected>\BIMM-Library" --game-build 1.121.361.1020 health --better-exceptions-report "C:\<selected>\BE-ExceptionReport.html"
python -m scripts.bimm gui
```

The **GUI** Mod Health panel always shows a Better Exceptions evidence tab using existing inventory. **Better Exceptions** button chooses a local report HTML (no upload) and opens the same tab with its diagnostic summary. The above game build is the *screenshot's reported build*, not automatically the currently running installation's build; operator verifies current build independently.

## Diagnostic boundaries & privacy

- Input: one explicit absolute `.html` path, regular file, max 2 MiB, max 200,000 parsed text characters. Symlink/junction report or ancestor paths fail closed. Decodes UTF-8 or Windows-1252 fallback; parses only visible HTML text, ignoring script/style/template contents, without rendering or running scripts.
- Output: fixed-schema categorical fields, bounded counts, sanitized reporter and game versions, incident classification, and deterministic fingerprint from *date + game build + category*. It does **not** echo raw HTML, local paths, Sim/household identity, free-form exception stack, creator URLs from untrusted content, or identifiable user records.
- Report only establishes its own **claims**; installed archive detection, creator release validation, actual loaded module, observed failure and causal responsibility remain separate. `gameplay_certified=false`, `third_party_mod_mutation_authorized=false`.
- This is operator-invoked. No service, watcher, EA Connect, cache deletion, mods toggling, game closure/restart, peripheral changes, OS settings, screenshots, network upload, or protected save access.
- Future deliberate management of a foreign installed BE release requires its publisher-authenticated source/license, exact file hashes and build evidence, a preview, explicit player admission, a recoverable transaction within BIMM-owned scope and final host proof. The existing foreign copy is **not** forcibly made BIMM-owned.

## Observed motivating incident (user screenshot, 2026-12-14 report)

Better Exceptions v3.17 report with an exception dated 2026-12-12 19:30:10, Sims build 1.121.361.1020, `satisfy_constraint_interaction.py:161`, Fairy carry-wing proxy, `NoneType.attach_interaction`. Report stated **10% possible-cause confidence** and gave **no validated culprit**. The screenshots/report cannot prove installed creator archive, loaded runtime module, or a user-host reproduction. Do not claim culprit attribution or “Better Exceptions is broken” from this alone.

## Validation gates

```sh
python -m scripts.semantic_preflight --consultation contracts/consultations/BI-BIMM-BETTER-EXCEPTIONS-20261214.v1.json --operation repo_mutation --file betterinstincts/bimm_better_exceptions.py
python -m unittest tests.test_bimm_better_exceptions -v
python -m unittest tests.test_bimm_health tests.test_bimm -v
python -m scripts.check_native_gameplay_authority --base-ref <actual-stacked-PR-base-sha>
python -m unittest discover -s tests -v
```

These are **offline** gates, not automatic declarations of passing checks. Review and PR merge are separate; Windows source provenance, game-loaded identity and disposable Sims trials remain future host work. Source proof statuses tracked with #422.
