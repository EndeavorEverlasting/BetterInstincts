# ADR 0013 — cumulative ontology and operator-local sovereignty

Status: source candidate, #381. Base main ec4636f2971e95b0025ba23efbdd45495a66db20; previous machine blob 7956c3c69b2c520cd0fdbca1ba3f34fe693738b6. Historical revision 12 remains recoverable by exact Git blob; no semantic deletions or redefinitions. Source governance is not runtime certification.

## Decision
Extend the existing graph and glossary, not a parallel ontology or profile store. Keep the existing semantic preflight as the deep admission module; interface checks active revision, historic floor and exact receipt scope while historical Git checks preserve original evidence. External authority claims, consent, local data, publication and execution are distinct. Refuse unauthorized external effects, respect binding legal/platform/safety constraints, do not use another provider to bypass them. Local operator control and data minimization are the architectural floor; generalizable mechanisms only may be exported through reviewed publication admission. Actual enforcement belongs to #377 and PR #379; historical remediation #380. No actual egress, profile reads, game effects or changes to external account settings are authorized by this ADR.

## Provenance and seams
Verified Matt Pocock upstream skills at exact GitHub blobs: domain-modeling 310b16e0b7147a1f566921273829574c11e02b39, codebase-design 3f63c8146dd2604b419c929e9876b90c30d410e9, improve-codebase-architecture db3607813c0ed43f546253376f7389a091f39ca7. Adapt shared domain vocabulary and one deep interface, not copied implementation. A separately named Coda artifact was not verified. MoonWake upstream issues #1127 (privacy) and #1025 (authority) define cross-product ownership. Main tree inventory 1217 entries, not truncated; existing contracts and modules were verified at base. Unmerged owners are not mainline.

| Domain | Main source / candidate owner |
|---|---|
| Profile | contracts/installation-profiles.v1.json |
| Learning | betterinstincts/player_learning.py, host_listener.py; expansion #371/#373/#376 |
| Native | contracts/native-gameplay-authority.v1.json |
| Math | contracts/decision-horizon.v1.json, contracts/markov-transition.v1.json |
| Mod manager | #356/#364/#366; candidate PRs #357/#365/#367/#370 |
| Atlas | #358/#362; candidate PRs #359/#363 |
| Workflow graduation | #349/#350; candidate PR #351 |
| Publication | #377/#380; candidate PR #379, review findings unresolved |

## Retirement and non-regression
Original records retain prior IDs; new operational preflight rejects a receipt from a different ontology blob. A stale branch must integrate the current mainline and consult changed scope, never rewrite historical receipts. Four ontology-named branches have zero commits ahead of baseline main; retain historical refs until verified archival and authorized deletion are available. No active issue is closed merely because it mentions an older revision. Reconcile all active PRs with source and effect evidence, close only proven supersession. A valid graph is not a privacy enforcement or gameplay result.

## Alternatives
Reject wholesale ontology replacement (destroys accumulated semantics and receipt provenance); reject separate parallel ontology (creates competing authority); choose additive graph and current-consultation seam. A complete module refactor and writer coverage remain separately owned by the privacy and feature owners; no unsupported runtime claims.

An active-main integration gate separately checks the base graph floor and new or changed current-blob consultations covering every changed behavioral path. Existing historic per-commit checks remain in place. The current gate does not legitimize a missing historical consultation. Existing feature branches need an additive scope reconciliation rather than rebinding original receipts.
