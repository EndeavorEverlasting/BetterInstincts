# BI-LIFE-STAGE — age-expiring opportunities

Source-only advisory, not native gameplay. The existing skills_whims receipt in domain_cascade.poll_cascade accepts optional life_stage_observation. It retains existing cascade order and yields on player activity or urgent needs. No new scheduler, queue, save effect, lifespan change or aging command.

Observation is explicitly enabled and must supply capture_ref matching the caller, opaque sim_id, game_build, pack booleans (seasons, parenthood, high_school_years) and progress by CATALOG ID. Unknown/absent data is not a missing reward. For immediate traits use earned/missing; transition targets use target_met/below_target/unavailable; acne uses clear/present/fix_verified. A transition target is NOT an awarded trait. Verify character-value targets against current game thresholds (community suggests 90% positive; aim higher for margin), and recheck after conflicting aspiration actions. Graduation target means A-grade and enrollment; never assume a guaranteed valedictorian, and do not auto-select early graduation. Acne fix_verified requires actual patch evidence, not date alone. The fixed catalog order prioritizes scouting, teen aspirations and extracurriculars, then transition preparations; it is a heuristic, not a calibrated Bellman policy or measured bonus. The evaluator does not assert interaction availability, actual Sim identity, or pack state; the native observation adapter must independently bind those to the selected actor and current game build before adoption. All age-up decisions remain player-owned even when all items are prepared.

Community evidence:
- https://www.carls-sims-4-guide.com/supersim.php (scouting and character values)
- https://simscommunity.info/2022/08/01/the-sims-4-high-school-years-aspiration-guide/ (teen aspirations)
- https://sims.fandom.com/wiki/Career_rewards (team rewards)
- https://simscommunity.info/2022/07/30/every-trait-and-fear-in-the-sims-4-high-school-years/ (reward traits)
- https://sims.fandom.com/wiki/School (contingent graduation)
- https://www.ea.com/games/the-sims/the-sims-4/news/update-5-12-2026 (acne fix)

Run from checkout: python -m unittest tests.test_life_stage_progression -v; python -m unittest discover -s tests -v; python -m scripts.semantic_preflight --consultation contracts/consultations/BI-LIFE-STAGE-20261130.json --operation repo_mutation --file betterinstincts/life_stage_progression.py --file betterinstincts/domain_cascade.py.
CLI: python -m betterinstincts.life_stage_progression reads JSON from stdin with observation, life_stage, capture_ref (optional player_directed and needs_urgent). Use sanitized synthetic inputs only in tracked fixtures.

Native successor: #171, exact-build read-only actor/pack/trait/character-value/school/acne observation, then compare against independently observed Simology before any native policy adoption. Do not change protected saves or run forced aging. BI-002 remains independently active. Future child/toddler stages require separate evidence.
