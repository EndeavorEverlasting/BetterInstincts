"""Offline regression fixture for household NAP planning; never drives The Sims."""
import copy
import unittest

from betterinstincts.neighborhood_action_plans import (
    NeighborhoodActionPlanError, plan_neighborhood_action_turn,
    reconcile_single_vote, voting_window,
)


class NeighborhoodActionPlanTests(unittest.TestCase):
    def setUp(self):
        self.cascade = {"schema": "betterinstincts.domain-cascade-result/v1",
                        "capture_ref": "test:nap", "state": "DOMAIN_CASCADE_POLLED"}
        self.goals = [{"id": "garden", "domain": "gardening", "priority": 8},
                      {"id": "fabricate", "domain": "fabrication", "priority": 5}]
        self.obs = {
            "schema": "betterinstincts.nap-observation/v1", "capture_ref": "test:nap",
            "player_directed": False, "eco_lifestyle_installed": True,
            "game_build": "1.121.361.1020", "game_build_verified": True,
            "sim_ref": "sim:1", "household_ref": "home:1", "neighborhood_ref": "zone:1",
            "cycle_ref": "week:1", "neighborhood_verified": True,
            "game_weekday": "FRI", "game_minute": 8*60,
            "candidate_plans": [
                {"plan_ref": "green-gardening", "eligible": True, "effect_build": "1.121.361.1020",
                 "effect_evidence": "SOURCE_INSPECTED", "effect_source_ref": "fixture:source1",
                 "aligned_domains": ["gardening"], "opposed_domains": []},
                {"plan_ref": "tech-support", "eligible": True, "effect_build": "1.121.361.1020",
                 "effect_evidence": "SOURCE_INSPECTED", "effect_source_ref": "fixture:source2",
                 "aligned_domains": ["fabrication"], "opposed_domains": []},
            ],
            "active_plans": [], "voting_window_native_observed": True,
            "player_authorized_nap_delegation": True, "sim_vote_eligible": True,
            "game_paused": False, "pending_vote_outcome": "NONE",
            "active_plan_count": 0, "plan_slot_limit": 4,
            "influence_points": 306, "influence_reserve": 106,
            "vote_cost": 10, "vote_cost_build": "1.121.361.1020",
            "vote_cost_source_ref": "fixture:cost", "weekly_vote_limit": 6,
        }

    def plan(self, **updates):
        return plan_neighborhood_action_turn(self.cascade, self.goals, dict(self.obs, **updates))

    def test_window_boundaries_are_sim_time_not_wall_time(self):
        for day, minute, expected in [("THU", 1439, False), ("FRI", 479, False),
                                      ("FRI", 480, True), ("SUN", 1439, True),
                                      ("MON", 1079, True), ("MON", 1080, False),
                                      ("TUE", 10, False)]:
            self.assertEqual(voting_window(day, minute), expected)
        with self.assertRaises(NeighborhoodActionPlanError):
            voting_window("NOTADAY", 120)

    def test_uses_existing_cascade_and_chooses_goal_alignment_only(self):
        original = copy.deepcopy(self.obs)
        result = self.plan()
        self.assertEqual(self.obs, original)
        self.assertEqual(result["selected_plan_ref"], "green-gardening")
        self.assertEqual(result["proposed_votes"], 6)
        self.assertEqual(result["affordable_votes"], 20)
        self.assertFalse(result["dispatch_authorized"])

    def test_weekday_prepares_without_voting(self):
        r = self.plan(game_weekday="WED", game_minute=727)
        self.assertEqual(r["gate"], "PREPARE_FOR_NEXT_VOTING_WINDOW")
        self.assertEqual(r["proposed_votes"], 0)

    def test_opt_in_and_player_and_pause_yield(self):
        self.assertEqual(self.plan(player_authorized_nap_delegation=False)["gate"], "OPT_IN_REQUIRED")
        self.assertEqual(self.plan(player_directed=True)["gate"], "PLAYER_FIRST")
        self.assertEqual(self.plan(game_paused=True)["gate"], "PAUSED_OR_UNKNOWN_GAME")
        self.assertEqual(self.plan(sim_vote_eligible=False)["gate"], "SIM_ELIGIBILITY_UNVERIFIED")

    def test_reserve_and_unknown_cost(self):
        self.assertEqual(self.plan(influence_reserve=300)["gate"], "PRESERVE_INFLUENCE_RESERVE")
        self.assertEqual(self.plan(vote_cost_source_ref=None)["gate"], "NATIVE_VOTE_COST_UNVERIFIED")
        self.assertEqual(self.plan(influence_points=9, influence_reserve=0)["gate"], "PRESERVE_INFLUENCE_RESERVE")
        self.assertEqual(self.plan(influence_points=10, influence_reserve=0)["proposed_votes"], 1)

    def test_missing_pack_build_or_capture_cannot_vote(self):
        self.assertEqual(self.plan(eco_lifestyle_installed=False)["gate"], "PACK_UNAVAILABLE_OR_UNKNOWN")
        self.assertEqual(self.plan(game_build_verified=False)["gate"], "EXACT_BUILD_REQUIRED")
        self.assertEqual(self.plan(capture_ref="test:stale")["gate"], "FRESH_SAME_CAPTURE_REQUIRED")
        self.assertEqual(self.plan(neighborhood_verified=False)["gate"], "NEIGHBORHOOD_REOBSERVE")

    def test_full_slots_and_uncertain_attempt(self):
        self.assertEqual(self.plan(active_plans=["a", "b"], active_plan_count=2, plan_slot_limit=2)["gate"],
                         "NAP_CAPACITY_FULL_REPEAL_REVIEW")
        self.assertEqual(self.plan(pending_vote_outcome="UNKNOWN")["gate"], "RECONCILE_PRIOR_VOTE_FIRST")
        self.assertEqual(self.plan(pending_vote_outcome=None)["gate"], "RECONCILE_PRIOR_VOTE_FIRST")
        self.assertEqual(self.plan(pending_vote_outcome="INVALID")["gate"], "RECONCILE_PRIOR_VOTE_FIRST")
        self.assertEqual(self.plan(voting_window_native_observed=False)["gate"], "NATIVE_VOTING_WINDOW_UNVERIFIED")

    def test_unknown_effect_and_tie_abstain(self):
        plan = copy.deepcopy(self.obs["candidate_plans"])
        plan[0]["effect_evidence"] = "GUESSED"
        self.assertEqual(self.plan(candidate_plans=plan)["selected_plan_ref"], "tech-support")
        plan[1]["effect_evidence"] = "GUESSED"
        self.assertEqual(self.plan(candidate_plans=plan)["gate"], "NO_EVIDENCE_BACKED_UNIQUE_GOAL_ALIGNMENT")
        tie_goals = [{"id": "a", "domain": "gardening", "priority": 5},
                     {"id": "b", "domain": "fabrication", "priority": 5}]
        self.assertEqual(plan_neighborhood_action_turn(self.cascade, tie_goals, self.obs)["gate"],
                         "NO_EVIDENCE_BACKED_UNIQUE_GOAL_ALIGNMENT")

    def test_vote_readback_requires_distinct_capture_and_one_vote_cost(self):
        before = {"game_build": "1.121.361.1020", "household_ref": "home:1",
                  "sim_ref": "sim:1", "neighborhood_ref": "zone:1", "cycle_ref": "week:1",
                  "plan_ref": "green", "capture_ref": "before:1",
                  "vote_cost": 10, "influence_points": 100, "plan_votes": 4}
        after = dict(before, capture_ref="after:1", influence_points=90, plan_votes=5)
        self.assertEqual(reconcile_single_vote(before, after, native_acknowledged=True)["gate"],
                         "ONE_VOTE_REPORTED_CONFIRMED")
        self.assertEqual(reconcile_single_vote(before, after, native_acknowledged=False)["gate"], "UNKNOWN_EFFECT_HOLD")
        self.assertFalse(reconcile_single_vote(before, dict(after, plan_votes=6), native_acknowledged=True)["can_retry"])
        self.assertEqual(reconcile_single_vote(before, dict(after, cycle_ref="week:2"), native_acknowledged=True)["gate"], "UNKNOWN_EFFECT_HOLD")
        self.assertEqual(reconcile_single_vote(before, dict(after, capture_ref="before:1"), native_acknowledged=True)["gate"], "UNKNOWN_EFFECT_HOLD")
        self.assertEqual(reconcile_single_vote(None, after, native_acknowledged=True)["gate"], "UNKNOWN_EFFECT_HOLD")

    def test_negative_canaries_for_invalid_domain_data(self):
        with self.assertRaises(NeighborhoodActionPlanError):
            plan_neighborhood_action_turn(self.cascade, self.goals + [self.goals[0]], self.obs)
        with self.assertRaises(NeighborhoodActionPlanError):
            plan_neighborhood_action_turn(self.cascade, [dict(self.goals[0], priority=float("nan"))], self.obs)
        with self.assertRaises(NeighborhoodActionPlanError):
            self.plan(candidate_plans=self.obs["candidate_plans"] * 40)

if __name__ == "__main__":
    unittest.main()
