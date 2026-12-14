## Independent Better Exceptions diagnostics — #422 (2026-12-14)

BIMM now composes **TwistedMexi Better Exceptions** as a separate read-only diagnostic provider: a case-insensitive exact script filename candidate in the canonical Mod Lab inventory, plus *optionally* a user-selected local `BE-ExceptionReport.html`. Mod Health includes the `better_exceptions` evidence field and a GUI tab and **Better Exceptions** file-picker. CLI: `python -m scripts.bimm --mods-root <chosen Mods> --library-root <separate library> --game-build <exact build> better-exceptions --report <selected local report.html>`, or `health --better-exceptions-report <file>`. See [BIMM Better Exceptions](BIMM_BETTER_EXCEPTIONS.md).

Separate filename presence, reporter version, actual loaded mod, game build, exception signature and causal blame. The example screenshot matches Fairy carry-wing signature issue #394 but assigns no culprit; no unverified publisher version inference or automatic third-party mod change. This source candidate stacks on BIMM #364/#366, and real Windows/game checks remain #360.

# BIMM Mod Health & ecosystem interoperability — #366

Status: offline source candidate; read-only local files and user-selected third-party advice. Not a Sims compatibility certificate, official PlumbBuddy/Mod Hound integration, or live application.

## Competitive benchmark (verified 2026-12-11)
PlumbBuddy has Mod Health, searchable Personal Notes/Catalog, Mod Hound, Pack Selector, Archivist, Parlay, Manifest Editor and Runtime Mod Integration. Do not claim parity just because BIMM has a scanner.
- https://plumbbuddy.app/features
- https://plumbbuddy.app/text-guides/enthusiast-features
- https://plumbbuddy.app/text-guides/enthusiast-onboarding

## Implemented candidate
Existing Mod Lab + its Mod Manager SHA fingerprints provide the single inventory authority. The new bounded analyzer adds readable checks for compressed archives in Mods, malformed DBPF or scripts, excessive script/package nesting candidates, duplicate exact-content hashes, script module and resource TGI overlap candidates, truncated/partial indexes, linked/unreadable directories, BIMM installed-folder drift, pending transaction state, exact game patch conflicts, missing packs and missing versioned mod requirements.
Each finding carries severity, code, relative path, local evidence level, explanation and player next action. A result of NO_STATIC_FINDINGS_NOT_GAME_CERTIFIED never asserts working gameplay. Incomplete scan coverage stays visible.

## Read-only CLI
From checkout, substitute your exact observed patch, explicit Mods folder and separate BIMM library:
    python -m scripts.bimm --mods-root '/actual/Mods' --library-root '/actual/BIMM-Library' --game-build 1.121.342.1030 health
Option: health --max-files 500 to tighten the file budget. The patch shown is syntax-only, not a verified current version.

## GUI
Select Health scan for local findings, grouped with evidence and suggested actions. Import advice lets you choose a local normalized JSON file and presents its claims on a separately labeled external tab. No automatic fixes, deletions or uploads are offered.

## Explicit normalized ecosystem adapter (NOT a native provider parser)
Schema: betterinstincts.bimm.external-health/v1. Required fields source_name, observed_on (YYYY-MM-DD), entries. Each entry has status (outdated/broken/obsolete/incompatible/duplicate/missing_requirement/up_to_date/unknown/not_tracked) and optional mod_id, relative path, exact game_build, note and HTTPS source_url. This is user-supplied data, not authenticated provider evidence. A native Mod Hound/PlumbBuddy export must be transformed only after its actual schema and permissions are reviewed.
Sample:
    {"schema":"betterinstincts.bimm.external-health/v1","source_name":"My annotated community report","observed_on":"2026-12-10","entries":[{"status":"outdated","mod_id":"sample","path":"Folder/sample.package","game_build":"1.121.342.1030","note":"Unverified creator observation","source_url":"https://example.org/"}]}
Intake is 1 MB and 1000 entries maximum, rejects link files, traversal or absolute paths, malformed types, URL credentials and future dates. Any status including up_to_date remains UNVERIFIED_USER_SUPPLIED_EXTERNAL_CLAIM. Older than 30 days is stale. No data is sent to external providers.
    python -m scripts.bimm --mods-root '/actual/Mods' --library-root '/actual/BIMM-Library' --game-build 1.121.342.1030 health --external-report '/my/normalized-report.json'

## Remaining competitive gaps
PlumbBuddy-like live Mod Hound API cooperation, cache cleaning, save Archivist, manifest editor, languages/translation, optional runtime UI bridge and launcher pack switching are NOT included. Native publisher binary fetch and independent source provenance are #368; Windows/macOS host and Sims actual gameplay are #360. Only source/CI/review/merge proof can advance their own cells, not gameplay by inference.

## Tests and governance
    python -m unittest discover -s tests -p test_bimm_health.py -v
    python -m unittest discover -s tests -v
No game execution, saves, local OS setting changes or network calls by health scanner. Existing player-first/safety, previous install/rollback states and last-known-good contracts are retained. New misclassifications must produce regression tests through Strangler feedback #362. Parent #364 and parity issue #366.

**Provider-owner correction:** #361 is the Feature Atlas GitHub publisher, not a third-party mod release fetcher. Actual authenticated ecosystem APIs and legally authorized mod asset retrieval belong to #368. No direct Mod Hound/PlumbBuddy API is claimed in this candidate.

## Explicit DLC context in desktop UI

The desktop UI now has an **Enabled pack IDs** field (comma-separated, e.g. EP01, GP01). These are player-reported, not discovered from the launcher. BIMM uses the selected set in version/dependency previews and Mod Health's required-pack warnings; an empty field means no packs have been declared, **not** proof that the game has none. BIMM does not toggle packs, alter the game launcher, or assert the selected set is live-verified. Official launcher pack selection remains a separate protected host feature.
