# Strangler Commons — next time it will be easier

Parent: #349; shared implementation: #350; Tandem Pilot consumer: #348. This is the repository-wide engineering and gameplay graduation discipline, not a new effect authority. MoonWake upstream: [workflow governance](https://github.com/EndeavorEverlasting/Moonwake/blob/main/docs/agent/WORKFLOW-STRANGLER-GOVERNANCE.md), [recurrence dividend](https://github.com/EndeavorEverlasting/Moonwake/issues/877). The exact baseline pins and distinction from open upstream candidates live in `contracts/strangler-commons.v1.json`.

## Operate, do not narrate

Use the existing authority, semantic preflight, native responder, control-discovery and lifecycle owners. Continue the ready parent before unrelated opportunities; do not stop admitted work because another lane needs proof. Prefer the known qualified deterministic recipe over another model judgment. Novel judgment is useful; mandatory consent, HOLD and unknown effects are not optimization targets. Reuse still-valid approval without new forms. A classifier cannot grant that approval.

For every material admitted step, use the owning workflow's stable parent/step IDs and capture a private opaque evidence reference for OBSERVED or a justified NO_OPPORTUNITY. Repeated commands, rule-bound judgment errors, redundant discovery, repeated reports, recoveries and genuine spare admitted capacity are candidates. Do not manufacture observations or duplicate gameplay receipts: use control-discovery and the native-responder backlog when available. Keep raw data local, never paste a private transcript in Git. Missing annotation means capture coverage incomplete, not an excuse to block unrelated safe work or a proof of failure. Required reports must still be delivered.

## Executable common decisions

Feed the actual owning-workflow JSON input through stdin to `python -m scripts.strangler_commons classify`. Fields: authority (ADMITTED/HOLD/DENIED/UNKNOWN/OPERATOR_DECISION), evidence (CURRENT/MISSING/STALE/CONFLICT), effect (NONE/RECONCILED/UNKNOWN), signal (REPEATED_COMMAND/RULE_BOUND_JUDGMENT/REPEATED_REPORT/RECOVERY/IDLE_CAPACITY/NOVEL_WORK/KNOWN_RECIPE), ready_parent (boolean), required_report (boolean, optional). Each input is a classification from the existing owner, not a self-issued grant. The CLI emits a deterministic disposition, never an input permit.

`python -m scripts.strangler_commons coverage` takes parent_id, expected_steps (unique material step IDs from the actual workflow), and annotations (objects with parent_id, step_id, kind, evidence_ref). Exit 2 means invalid input or incomplete capture. Exit 0 means recorded coverage only; authenticate the actual expected denominator and evidence separately. Do not use synthetic annotations to claim real completion.

`python -m scripts.strangler_commons compare` takes recipe_digest, candidate_digest and cases. Each case has a unique case_id, kind NORMAL or RECOVERY, matching recipe_digest and candidate_digest, baseline and candidate trial. Digest the exact qualified recipe and environment/capability inputs; a material change requires fresh trials. Each trial has output_digest (canonical accepted work product, not incidental timestamp), protected_outcomes_equal (boolean), distinct evidence_ref, and metrics object: model_tokens_including_fallback, avoidable_human_gates, repeated_judgments, elapsed_ms (nonnegative integers or null). Both normal and recovery cases are mandatory. Output drift or any comparable per-case regression defeats aggregate savings; unknown telemetry cannot qualify. Report necessary consent, deterministic runtime and maintenance costs separately before promotion. Compare is advisory and cannot authenticate trial claims or grant cutover. A valid comparison may yield no material opportunity.

## Graduate gradually

Observe -> code in the actual owning module -> focused regression and real input/output test -> shadow parity -> applicable independent native/provider verification -> authorized cutover. Preserve fallback and rollback, requalify after source/capability drift, reconcile unknown effects before retry. No cross-parent transfer of authority or evidence. Existing native and gameplay protections remain intact; no new scheduler, hidden telemetry, game permission or parallel ledger. Review the specific accepted product before claiming completion. Native host, harness installation, provider merge and real yield each require separate proof.

Run `python -m unittest discover -s tests -p test_strangler_commons.py -v` and the repository's semantic preflight/chronology and applicable independent validators before promotion. This common classifier is a source-level first slice; automatic workflow and host consumption and actual paired trials are separate acceptance gates in #350.

## 2026-12-11 — Closers regression repair

A ready parent takes priority over an unrelated known recipe. When the primary
effect is held, denied, or requires reconciliation/evidence recovery, retain
`required_report_pending` as a separate advisory obligation; it grants no
communication or effect authority. Compare matched normal/recovery trials only
for applicable graduation candidates; no missing-trial veto on unrelated parent
work. Preserve original consultation history. The prior CI failure on this PR
used stale PR_BASE_SHA a850e85a... and audited unrelated mainline squash
5f5fca025... (#354); the provider base was refreshed to ec4636f297... before
this revision. Fresh CI must validate the actual candidate and current base.
