# Neighborhood Action Plans — weekly household behavior lifecycle (#390)

## Verified observation and semantics
The operator's Eco Lifestyle UI shows voting **Friday 8:00 AM–Monday 6:00 PM**, 10 Influence Points per vote, with 306 Influence in an example Wednesday 12:07 PM frame. The visible active plan is Promote Creative Arts. These are **screen observations**, not authenticated EA tuning, source signatures or game effect receipts. Reference: [EA Eco Lifestyle](https://www.ea.com/ea-studios/motive/news/eco-lifestyle-gameplay) and a [community schedule description](https://ftp.carls-sims-4-guide.com/expansionpacks/ecolifestyle/neighborhood-action-plans.php). The exact installed build is not inferred from screenshot.

The relevant goal is *maximizing household opportunity without maximizing spend or suppressing personality*. Any neighborhood plan can influence Sims differently. The Brain should learn from version-scoped native effects and household's actual selected interests instead of hardcoding a universal best NAP.

## Composition, not another agent
- **Evidence inputs**: existing \`domain_cascade\` receipt and \`semantic_advisory\` goal rows (skills, careers, needs, ecology, relationships, aspirations), plus a separate version-bound NAP/Influence observation.
- **Policy owner**: \`betterinstincts/neighborhood_action_plans.py\`. It consumes matching \`capture_ref\`, existing goal \`id/domain/priority/status\` and *source-attested* plan benefit/risk domain mappings; no private Sim data persisted.
- **Economy & autonomy**: preserve player delegation opt-in, influence reserves, ongoing needs and queue commitments. Candidate plan scores are **relative goal alignment**, not promised probability, money, happiness, enactment, or autonomous vote authority.
- **Weekly lifecycle**: outside window → prepare/reobserve; Friday 08:00 through Monday 17:59 in in-game time → revalidate window/actor/zone/cost/cap/consent and select review candidate; Monday 18:00 onward → observe real winner and enacted benefits; next cycle → reconsider and, when source warranted, use separate native repeal/petition path.
- **One effect at a time**: a *future* reviewed EA-native adapter binds exact cost and vote interaction; after one attempt, fresh acknowledgement, tally and Influence readback must agree. Unknown effect holds. No double vote, invented EA IDs, timed OS macro, background service or UI clicker.
- **Multiple Sims**: goal weights can aggregate bounded per-domain priorities; conflicting effects subtract weights; equal top candidates abstain. Do not suppress social/leisure preferences to optimize material output.
- **NPC voting setting**: a source observation, not a setting this policy can change. Do not infer a live setting or player vote from a screenshot.
- **Slots**: if plan capacity is reached, emit a repeal-review gate instead of adding an impossible fifth plan. Source bound the actual cap in a future native adapter.

## Determinism vs native proof
The policy is \`POLICY_ONLY\`: **all outputs carry \`dispatch_authorized: false\`**. \`SOURCE_INSPECTED\` is a *caller assertion* in an offline receipt, not independently authenticated. The exact installed game data/pack and EA source identity remain to be established on the approved local host under #376. BIB #371 is the later opt-in semantic observation source. The existing mechanics registry is the Atlas; the source module must be listed as SOURCE_PRESENT / NOT GAME_CERTIFIED, with issue #390 as the live successor.

### Validation
\`\`\`bash
python -m scripts.semantic_preflight --consultation contracts/consultations/BI-NAP-390-20261212.v1.json --operation repo_mutation --file betterinstincts/neighborhood_action_plans.py --file contracts/mechanics-registry.v1.json --file tests/test_neighborhood_action_plans.py
python -m unittest tests.test_neighborhood_action_plans tests.test_mechanics_registry -v
python -m scripts.check_native_gameplay_authority --base-ref <ACTUAL_BASE_SHA>
python -m scripts.check_ontology --base-ref <ACTUAL_BASE_SHA>
python -m scripts.check_human_sovereignty --json
python -m scripts.check_peripheral_boundary
\`\`\`
These are local-agent *commands to run*, not claimed provider CI or live evidence. Exact-build native game proof requires disposable-lab vanilla vs modified runs, rollback and player takeover, no protected-save change, same household/zone, and independent final-head review. Review actual winner and observed ongoing habits after close, not merely a checkbox or successful request.

## Provenance & Strangler
1. Screenshot/operator: observed window, balance, cost, plan labels.
2. Repository policy: source present, ten synthetic/offline tests, no effects.
3. Native EA source signatures + TGI/runtime: **not inspected in this provider lane**.
4. Reversible installed callback: **not observed**.
5. Independent in-game results, rollback, code review and trust promotion: **pending**, never self-certify.

MoonWake Eleventh Gear release PR #1169 is draft/unmerged. This implementation is a scoped source advancement against #390, not an assertion that all eleven cumulative stages were executed by the installed Walker.
