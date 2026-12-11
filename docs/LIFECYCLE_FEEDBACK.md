# Lifecycle feedback — Feature Atlas and Strangler Commons (#362)

Status: isolated portable advisory candidate. No automatic producer, dispatcher,
trusted publisher, native host certification or cutover is installed by this
change. #349 owns governance, #350 owns Strangler Commons, #358 owns Feature
Atlas, #360 owns native host evidence, #361 owns inventory and trusted publisher.
The existing open candidates #351 and #359 remain separate writer lanes.

## Capture and route

Every material BUILD, EVALUATION, IMPLEMENTATION, LIVE_CERT, REVIEW,
INTEGRATION, RECOVERY or OTHER workflow supplies an explicit expected-step
inventory and sanitized observations from its original producer. The adapter
reports coverage and distinct occurrences, rather than creating a second
ledger. Missing steps are unresolved. Use opaque IDs and SHA-256 receipts;
do not publish private raw evidence, saves, screenshots, logs or credentials.

`python -m scripts.lifecycle_feedback --registry contracts/feature-atlas.v1.json --run <sanitized-run.json>`

The registry must come from the existing Atlas owner, not a replacement.
The run object contains run_id, source_sha, phase, expected_steps and
observations. An observation has step, feature, function, gap, signal,
authority, evidence, effect, evidence_digest, ready_parent and required_report.
The code declares bounded accepted enums. An evidence digest is a reference,
not authentication. Independent producer readback is mandatory before any
trusted consumer treats it as real. A complete capture is not a complete sprint.

The route separates missing/ambiguous owner (#361), unrun CI infrastructure,
missing native evidence (#360), mandatory reports, HOLD/denied/operator
decisions, unknown effects, evidence recovery and justified no-opportunity
annotations. For applicable gaps the emitted strangler_input is compatible
with the existing #350 classify interface. Recurrence key joins feature,
function, step and gap; occurrence is distinct for run and source. Identical
step replay deduplicates; conflicting step or reused evidence refuses the run.

## Close the loop through existing owners

1. Original producer emits bounded source-bound steps and evidence; closeout
   checks coverage using #350. Preserve independent actor/provenance.
2. Atlas #358 validates scope/owner; #361 fills unmapped paths and resolves
   ambiguity without manufacturing an issue for every file. #360 authenticates
   applicable game-build/config/package/host evidence.
3. Existing Strangler classifier consumes qualified inputs and existing
   dispatch owner admits the next task; required reports, parent work,
   actual HOLD/OFF and unresolved effects retain precedence. No new daemon,
   effect permission or dispatch queue. Keep the original fallback.
4. Existing authorized CI/CD reproduces the defect, adds code and tests,
   independently evaluates parity and yield, reviews, then performs qualified
   exact-head integration and main readback. Failed executed applicable
   checks remain vetoes; source proof is not live proof.
5. Reproject actual repaired evidence into the same Atlas cell and issue.
   Recurrence or stale evidence reopens the affected scope without deleting
   history. Measure accepted outputs, repeat occurrence, tokens including
   fallback, avoidable intervention and latency. Unknown is not zero.

## Verification and dependencies

Focused fixture suite: `python -m unittest discover -s tests -p test_lifecycle_feedback.py -v`.
Run full semantic preflight and consultation chronology on an exact checkout
before promotion. Local focused 12/12 tests passed; exact tested source blob
592c2d66bc23d2023aab0566da61ab37c12eb453 and test blob
b475eec29814ae1e2b2d37ea65e7f852d6f0fa28.
This does not certify original input, real producer integration or game effects.
The actual Atlas registry and Strangler producer candidates are not yet merged;
wire them after their protected review and integration. Do not infer authority
from this document or classifier. Native full checkout was unavailable in the
isolated Linux runtime (GitHub DNS); full preflight, CI, independent review,
protected merge, real closure canary and host certification remain separate.

## 2026-12-11 — Closers review continuation

The source projection retains `required_report_pending` separately from any
primary HOLD or evidence-recovery route, without granting permission to send
or execute anything. `owner_issue` is the feature owner; `routing_issue` names
the actual next classifier or certification/triage owner where applicable.
The previous 12/12 report pertains only to the original source revision; the
revised candidate requires fresh exact-head CI and independent review. Canonical
continuity is now linked from `docs/LEDGER.md`, `docs/ROADMAP.md`, and
`plans/active/BI-LIFECYCLE-FEEDBACK.md`. No completion or live effect is inferred.
