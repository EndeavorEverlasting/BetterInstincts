# NeuroForge — BetterInstincts Brain AutoBuilder

**Owner:** BetterInstincts Brain (BIB) #371/#373, architecture owner #375.
**Current maturity:** OFFLINE SEMANTIC POLICY ONLY. Neither a shipped Sims 4 mod
nor an actual builder, auto-installation, native hook, scheduled task or saved lot.

## Purpose

Convert an operator brief such as "Build an apartment complex in Casa Verde
style" or "Build a gym with The Meridian style" into a versioned, readable
candidate. Learn the architecture domain from demonstrated builds and independently
reviewed outcomes, *not* from made-up objects, unverified screenshots or
unattributed success claims.

NeuroForge's eight Brain learning domains are registered in
`contracts/neuroforge.v1.json`: architectural grammar, spatial layout, style composition,
catalog affordances, construction sequence, functional quality, taste and
feedback, and sampling/generalization. Deterministic code owns catalog
validation, parsing, geometry constraints, dependencies, budget checks and
idempotent outcome identities. Subjective style, player taste and
ambiguous architecture tradeoffs use evidence-calibrated **decision models**,
with abstention. A decision model never becomes an effect permit.

## Operator dispatch surfaces

- **Build/Buy panel (future):** a NeuroForge entry with lot type, style, editable
  envelope, budget, observed pack availability and plan preview.
- **Native Sims interaction (future):** only through exact-build read-only
  source-inspected tuning/scripts and reviewed reversible adapter.
- **Repository / CLI (implemented):** source-only machine dispatch, quality
  review and due-pulse suggestion. No desktop controls or save modifications.

No engine assumes online Gallery, EA Connect or Rune/profile access.
Local My Library/Tray reuse is preferred and must be independently verified.
The existing #399 demonstration learning route, once integrated, is the
candidate sample-source seam; never launch a competing recorder or daemon.

## Offline CLI

```bash
python -m scripts.neuroforge plan \
  --command "Build a gym with The Meridian style" \
  --context-json '{"game_build":"LAB_FIXTURE_BUILD","source_build":"LAB_FIXTURE_BUILD","source_state":"LOCAL_OBSERVED","source_ref":"fixture-only","available_lot_types":["gym"],"editable_envelope":"WHOLE_LOT","installed_features":[],"budget":100000,"estimated_cost":45000}'
```

The example is synthetic test data, not Sims evidence. A successful response
is `PLAN_READY_FOR_INDEPENDENT_NATIVE_REVIEW` with `execute_allowed:false`.

```bash
python -m scripts.neuroforge review --sample-json '{"sample_id":"example","source_ref":"independent","before_ref":"before","after_ref":"after","game_build":"LAB_FIXTURE_BUILD","lot_type":"gym","style_id":"meridian","source_state":"LOCAL_OBSERVED","review_origin":"INDEPENDENT_HUMAN","outcome_confirmed":true,"holdout":true,"reviewed":true,"scores":{"functional":5,"routing":4,"aesthetic":5,"budget":3,"accessibility":4}}'
python -m scripts.neuroforge pulse --consent --now 2026-12-14T00:00:00+00:00 --candidates-json '[{"sample_id":"example","source_state":"LOCAL_OBSERVED"}]'
```

`pulse` proposes only; it never creates a timer, loop, automation,
training job or gameplay action. Never automatically transform a source-derived
quality score into player preferences or native authority.

## Architecture and Strangler path

1. **SEMANTIC POLICY:** typed lot/style contract, conservative command parser,
   source-verified capability gates and advisory plan. **This branch.**
2. **SHADOW LEARNING:** consume opted-in BIB #371/#399 verified human Build/Buy
   semantic events and independent samples, comparing generalizable patterns
   with holdout evidence. Keep personal profiles local/private.
3. **NATIVE SOURCE:** source-inspect installed EA patch/pack assets, catalog
   IDs, fixed-shell and Residential Rental constraints, true Build/Buy callbacks.
   Support ordinary home, gym, community and allowed rental lot types.
4. **QUALIFIED EXECUTOR:** per-effect admission using exact scene, player
   presence, authorized disposable save, entire-floor/room census, attested
   My Library pre-mutation backup and readback via existing #136 owner.
   Every action has before/after proof and rollback; unknown abstains.
5. **SHADOW PARITY → CUTOVER:** independently test a full small home and
   permitted apartment interior, then gyms and other lot types with source-
   compatible objects. Keep fallback until real host parity, human approval
   and tested rollback. No uncontrolled periodic construction.

Residential Rental and fixed-shell apartment interiors are different lot
contexts. EA's official For Rent FAQ documents six units per Residential
Rental and restrictions on eligible lots; the exact installed version and
entitlements still control admission:
https://www.ea.com/games/the-sims/the-sims-4/news/for-rent-faq-with-devs

## Final quality and sampling gates

Final acceptance is multi-axis rather than a single pretty-building score:
source-qualified room/floor census, useful routes, safe accessibility,
available catalogue items, budget/reserve, actual object usability, independent
visual aesthetic assessment, and pre-edit rollback proof. Style targets
and functional requirements may be Pareto compared; missing evidence
means NO SCORE / NO EFFECT.

Periodic sampled sprints are an opt-in **review opportunity**, not a scheduler.
Only source-qualified, bounded candidates enter review. A quality score
needs a distinct independent holdout assessment, and an approved BIB learning
promotion separately from any game effect.

## Integration, validation and known boundary

Run `python -m unittest tests.test_neuroforge -v` and the repository
ontology/native/structure/sovereignty gates. Consultation-first receipt:
`contracts/consultations/BI-NEUROFORGE-20261214.v1.json`.
Native route: `POLICY_ONLY`, successor issue #375. Source tests
are not a native Sims installation, game lot, or Eleventh Gear trust
certification. The Windows source-inspection + disposable game host remains
necessary for real construction.

Do not alter fixed apartment shells, other occupants' spaces, or floor/room
structure. Never use cheat shortcuts to bypass denied permissions or
overwrite a protected save. The existing BI-002 live hunger gate remains
independent.
