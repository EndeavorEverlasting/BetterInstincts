# Native Mod Manager — BI-MODLAB extension (#356)

## Product direction and ownership
BetterInstincts is both a game-native autonomy product and an ecosystem-aware first-party mod manager. Reuse Mod Lab (#7, #8, #9, #10) and the exact game-build compatibility authority (#3, #4); preserve BI-002/#171. Do not implement gameplay through a desktop scanner. Do not overwrite older certified profiles.

## Lifecycle
| Stage | Output | State |
| --- | --- | --- |
| Discover | Explicit Mods inventory, package TGI and script module indexes | implemented |
| Identify | Full release file-set SHA-256 match; partial, ambiguous, unknown | implemented |
| Assess | Exact build/platform and required-pack catalog claims; dependencies; overlap candidates | implemented |
| Compare | Compare two supplied reports; latest observed release vs installed identity | implemented |
| Review | Publisher/source validation, freshness, exact configuration evidence and triage | pending |
| Preview | Proposed changes with immutable old/new hashes and affected dependencies | pending |
| Admit | Explicit operation scope, review, backup verification, game stopped | pending |
| Stage | Dedicated BetterInstincts subfolder only under existing install doctrine | pending |
| Verify / rollback | Readback plus disposable vanilla, individual and combined A/B; restore previous verified artifacts | pending |
| Record | Preserve version history and exact configuration evidence, no private path publication | pending |

Do not claim source authenticity from an operator-supplied catalog. Do not infer installed versions from filenames. A TGI/module overlap is a candidate, not a proven conflict. An empty/no-blocker report is not evidence of coexistence; scan is not atomic, large indexes can be truncated, catalog coverage may be incomplete. New game/mod builds require new evidence. Never start the game, change another mod, delete or execute archive members, or persist a private inventory in Git.

## Run
```text
python -m scripts.mod_manager --mods-root "C:/explicit/Mods" --catalog "dist/mod-catalog.json" --game-build FULL.FOUR.FIELD.BUILD --platform windows
python -m unittest discover -s tests -p test_mod_manager.py -v
```
The build argument must be a real four-field numeric game version observed on the host; pass each installed pack as --pack ID. Supply --previous for a previously saved report, and --as-of for reproducible assessments. Output is stdout; exit 0 means no static blocker observed, 1 review required, 2 invalid or unreadable input. No files are changed by this command.

## Catalog
Root schema: betterinstincts.mod-manager.catalog/v1; releases is a list. Each row requires mod_id, version, sha256 (list of exact constituent file SHA-256 digests), source_url (HTTPS), observed_on (ISO date). Optional latest_observed is explicitly recorded, not a guessed semantic version order. requires lists mod_id and versions (exact allowed release strings). game_claims lists build, platform, packs, status (compatible/incompatible), source_url and observed_on. Sources must be reviewed independently; this engine only checks structure and freshness. Example with no verified sources: {"schema":"betterinstincts.mod-manager.catalog/v1","releases":[]}. No fabricated real-world claims.

## Sixth Gear evidence
Pinned MoonWake 1.2.0 / ef5a296be78df95c6209a41fd0435c2cc24606256c0e142b3c4e41137071a571. P141 selects extending Mod Lab rather than a new crawler, embedded unverified game API, or silent updater. P95 and P82: portable report engine and focused fixture tests. P08: portable isolated Python test run is distinct from actual installed-game proof. P07: isolated branch with consultation preceding source; P124: reuse original scan/index owners and keep compatibility authority separate. P83 independent review and post-review P07 landing remain gated. Canonical Python semantic_preflight CLI not executed; provider-backed replica checked ontology and consultation against actual tree. The full native MoonWake walker was not run. No Windows game or installed mod inventory available in this runtime.

## Pair and complete-configuration evidence
Optional catalog `coexistence_claims`: each claim carries `scope` (`pair` or `configuration`), `members` (exact mod_id, version and constituent sha256 list per release), exact build/platform/packs (full pack set), status, source_url and observed_on. Pair claims are reported for BetterInstincts (or --focus-mod ID) against every identified other release. Any applicable incompatibility or contradictory claim requires review. Whole-configuration claims apply only to an exact, completely identified, non-truncated inventory with no unknown or partial releases. Pair claims never promote a whole configuration; all claims remain operator-supplied rather than independently certified. No combinatorial all-pairs enumeration. 14 focused tests passed in isolated Python; provider CI and live host separate.
