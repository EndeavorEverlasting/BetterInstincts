# Native experience and resource portal — issue #424

**Source-only prototype; no installed native UI or gameplay certification.**

## Designated entrypoints
- **Active Sim**: Needs · goals · autonomy · skills · career · queue
- **Other Sims**: Relationships · social opportunities
- **Computer**: Household · finances · resource library · BIMM
- **Phone**: Goals · notifications · resources · BIMM
- **Pause menu**: Settings · privacy · compatibility · BIMM
- **Website**: Discovery · bootstrap · launch

One capability registry and shared settings model; delegate BIMM to #356/#364 rather than inventing another manager. Prefer inspected EA tuning; exact-build script hooks only if tuning cannot express the surface. Pause-menu extension requires verified UI extension points, never overwriting the base menu.

## Website and local handoff
The existing launcher is the fixed launch destination. The site cannot detect local installations or open a local game itself. A later separately approved local protocol bridge may accept only a fixed open-manager action, no arbitrary URL/command, no anonymous localhost writes and no automatic OS protocol registration. Explicit user intent may offer the existing launcher if stopped; no duplicate game. If running, native open requires exact build, session-bound capability and actual native menu readback. Desktop fallback read-only while running. Unknown/multiple processes abstain. Resource installs, reload and saved+idle restart remain under #410/#411. No EA Connect, save edits, OS changes or forced restart.

## Resource provenance
Original BIMM seed catalog blob 664a17df155416dd572b079b8408e73c335f464d on PR #365; portal is a discovery projection pending integration with that catalog, not a competing owner. Community Gym & Pool by Create4sims: https://www.curseforge.com/sims4/rooms-lots/community-gym-pool; link only, no ZIP redistribution or inferred compatibility. Maps and CC categories have explicit empty states.

## Source evidence
12/12 deterministic routing cases executed in JavaScript authoring runtime against exact route function in download/native-experience-route.cjs. This is a pure routing prototype, not a native runtime integration. Canonical Python semantic_preflight and repository suite not run here; provider consultation shape/ontology blob/owner paths checked independently. Browser rendering, process observation, protocol registration, native EA tuning and full suite remain unproven.

## Local successor
Fetch branch and run canonical semantic_preflight before integrating product behavior. Reconcile #357/#365/#370/#411/#423 with their owners; preserve BI-002. Build an exact-patch EA interaction/phone/settings package, register only source-proven hooks, bind one BIMM service and verify five in-game surfaces on a disposable save. Verify website-to-local start and already-running reuse without a duplicate process. Use current content refresh owner for staged install/restart. Run full offline suite, security negatives, independent review and final-head live canaries. Update canonical ledger/roadmap/Feature Atlas after concurrent writers converge. No trust credit without measured tokens and independent live acceptance.
