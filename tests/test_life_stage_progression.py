import unittest
from betterinstincts.life_stage_progression import CATALOG, evaluate_life_stage

class LifeStageTests(unittest.TestCase):
    def setUp(self):
        self.obs = {"enabled": True, "capture_ref": "fixture", "sim_id": "synthetic",
                    "game_build": "fixture", "packs": {"seasons": True, "parenthood": True,
                    "high_school_years": True}, "progress": {
                    key: "earned" if kind == "reward" else "target_met" if kind == "transition" else "clear"
                    for key, _, _, kind, _ in CATALOG}}

    def evaluate(self, **kwargs):
        return evaluate_life_stage(self.obs, life_stage=kwargs.pop("life_stage", "teen"),
                                   capture_ref=kwargs.pop("capture_ref", "fixture"), **kwargs)

    def test_complete_is_review_not_authority(self):
        r = self.evaluate()
        self.assertEqual(r["state"], "REVIEW_PREPARED")
        self.assertFalse(r["age_up_authorized"])
        self.assertIsNone(r["control_permit"])
        self.assertEqual(len(r["opportunities"]), 17)
        self.assertEqual(next(x["state"] for x in r["opportunities"] if x["id"] == "graduation"),
                         "PREPARED_NOT_AWARDED")

    def test_precedence_and_scope(self):
        self.assertEqual(self.evaluate(life_stage="young_adult")["state"], "STAGE_NOT_COVERED")
        self.assertEqual(self.evaluate(capture_ref="stale")["state"], "OBSERVATION_REQUIRED")
        self.assertEqual(self.evaluate(player_directed=True)["state"], "DEFER_PLAYER_OR_NEEDS")
        self.assertEqual(self.evaluate(needs_urgent=True)["state"], "DEFER_PLAYER_OR_NEEDS")
        self.obs["enabled"] = False
        self.assertEqual(self.evaluate()["state"], "OBSERVATION_REQUIRED")

    def test_expiring_priority(self):
        self.obs["progress"].update(scouting="missing", live_fast="missing", responsibility="below_target")
        self.assertEqual(self.evaluate()["next_opportunity"], "scouting")

    def test_unknown_pack_or_progress(self):
        del self.obs["packs"]["seasons"]
        del self.obs["progress"]["live_fast"]
        self.obs["progress"]["chess"] = []
        r = self.evaluate()
        self.assertEqual(set(r["unknown_ids"]), {"scouting", "live_fast", "chess"})
        self.assertEqual(r["state"], "OBSERVATION_REQUIRED")

    def test_absent_pack(self):
        self.obs["packs"]["seasons"] = False
        self.obs["progress"]["scouting"] = "missing"
        self.assertEqual(self.evaluate()["opportunities"][0]["state"], "NOT_APPLICABLE")

    def test_graduation_unavailable(self):
        self.obs["progress"]["graduation"] = "unavailable"
        self.assertEqual(self.evaluate()["state"], "REVIEW_UNAVAILABLE")

    def test_acne(self):
        self.obs["progress"]["acne"] = "present"
        self.assertEqual(self.evaluate()["next_opportunity"], "acne")
        self.obs["progress"]["acne"] = "fix_verified"
        self.assertEqual(self.evaluate()["state"], "REVIEW_PREPARED")


class LifeStageBellmanTests(unittest.TestCase):
    """Independent synthetic Bellman fixtures, not inherited checklist tests."""

    def setUp(self):
        # Reuse the sample factory only; do not inherit LifeStageTests' methods.
        LifeStageTests.setUp(self)
        self.obs["progress"].update(scouting="missing", live_fast="missing")
        self.obs["bellman_packet"] = {
            "schema": "betterinstincts.life-stage-bellman-packet/v1",
            "capture_ref": "fixture", "sim_id": "synthetic", "game_build": "fixture",
            "evidence_state": "LOCAL_OBSERVED", "independent_reviewed": True,
            "producer_ref": "synthetic-producer", "reviewer_ref": "synthetic-reviewer",
            "age_window_capture_ref": "fixture",
            "age_window_evidence_ref": "synthetic-age-window",
            "minutes_until_transition": 3, "horizon_minutes": 3,
            "snapshot": {
                "schema": "betterinstincts.activity-chain/v1",
                "capture_ref": "fixture", "mode": "PLANNING", "game_build": "fixture",
                "sim_ref": "synthetic", "selected_sim_ref": "synthetic",
                "household_ref": "synthetic-house", "location": "home",
                "scene_verified": True, "queue_verified": True,
                "player_directed": False, "player_active": False,
                "queue_owner": "AUTONOMY", "queue_depth": 0, "queue_capacity": 2,
                "needs_safe": True, "needs": {"energy": 75, "hunger": 85},
                "need_rates": {"energy": -0.1, "hunger": -0.1},
                "need_floors": {"energy": 20, "hunger": 30},
                "skills": {"gardening": 1}, "inventory": {},
                "minutes_until_work": 60, "minutes_until_need_floor": 60,
                "reserve_minutes": 0, "available_funds": 1000100,
                "blocked_resources": [], "completed": [],
            },
            "steps": [
                {"id": "scouting", "domain": "skills_whims", "kind": "ACTIVITY",
                 "location": "home", "evidence_ref": "synthetic-scout",
                 "after": [], "resources": [], "upper_minutes": 5,
                 "deadline_minutes": 3, "value": 10, "cost": 0,
                 "success_probability": 1},
                {"id": "live_fast", "domain": "aspirations", "kind": "ACTIVITY",
                 "location": "home", "evidence_ref": "synthetic-aspiration",
                 "after": [], "resources": [], "upper_minutes": 1,
                 "deadline_minutes": 3, "value": 7, "cost": 0,
                 "success_probability": 1},
            ],
            "routes": [],
        }

    def evaluate(self, **kwargs):
        return LifeStageTests.evaluate(self, **kwargs)

    def test_bellman_selects_feasible_later_catalog_option(self):
        result = self.evaluate()
        self.assertEqual(result["ranking_mode"], "BELLMAN_FORECAST")
        self.assertEqual(result["next_opportunity"], "live_fast")
        self.assertFalse(result["bellman"]["execute_allowed"])
        self.assertIsNone(result["bellman"]["control_permit"])
        self.assertFalse(result["age_up_authorized"])

    def test_no_packet_preserves_existing_fallback(self):
        del self.obs["bellman_packet"]
        result = self.evaluate()
        self.assertEqual(result["next_opportunity"], "scouting")
        self.assertEqual(result["ranking_mode"], "ORDINAL_FALLBACK")

    def test_stale_or_unreviewed_never_promotes_model(self):
        packet = self.obs["bellman_packet"]
        for field, value in [
            ("capture_ref", "stale"),
            ("game_build", "old"),
            ("sim_id", "different"),
            ("independent_reviewed", False),
            ("age_window_capture_ref", "different"),
            ("reviewer_ref", packet["producer_ref"]),
        ]:
            previous = packet[field]
            packet[field] = value
            self.assertEqual(self.evaluate()["ranking_mode"], "ORDINAL_FALLBACK", field)
            packet[field] = previous

    def test_transition_window_and_deadline_reject(self):
        p = self.obs["bellman_packet"]
        p["minutes_until_transition"] = 0
        self.assertEqual(self.evaluate()["bellman"]["gate"], "TRANSITION_WINDOW_INVALID")
        p["minutes_until_transition"] = 3
        p["steps"][0]["deadline_minutes"] = 4
        self.assertEqual(self.evaluate()["bellman"]["gate"], "BELLMAN_STEP_NOT_EXPIRING_OR_UNSAFE")

    def test_absent_safe_path_abstains_instead_of_ordinal_promotion(self):
        p = self.obs["bellman_packet"]
        p["minutes_until_transition"] = p["horizon_minutes"] = 0.5
        p["steps"][0]["deadline_minutes"] = 0.5
        p["steps"][1]["deadline_minutes"] = 0.5
        result = self.evaluate()
        self.assertEqual(result["ranking_mode"], "BELLMAN_ABSTAIN")
        self.assertIsNone(result["next_opportunity"])

    def test_unknown_reward_or_transition_effect_cannot_enter_model(self):
        p = self.obs["bellman_packet"]
        p["steps"][0]["id"] = "graduation"
        self.assertEqual(self.evaluate()["bellman"]["gate"], "BELLMAN_STEP_NOT_EXPIRING_OR_UNSAFE")
        p["steps"][0]["id"] = "scouting"
        p["steps"][0]["kind"] = "AGE_UP"
        self.assertEqual(self.evaluate()["bellman"]["gate"], "BELLMAN_STEP_NOT_EXPIRING_OR_UNSAFE")

    def test_invalid_planner_model_uses_read_only_fallback(self):
        self.obs["bellman_packet"]["snapshot"]["needs"] = {"energy": "not-a-measure"}
        result = self.evaluate()
        self.assertEqual(result["ranking_mode"], "ORDINAL_FALLBACK")
        self.assertEqual(result["bellman"]["gate"], "BELLMAN_MODEL_REJECTED")

    def test_player_and_urgent_needs_precede_math(self):
        self.assertEqual(self.evaluate(player_directed=True)["state"], "DEFER_PLAYER_OR_NEEDS")
        self.assertEqual(self.evaluate(needs_urgent=True)["state"], "DEFER_PLAYER_OR_NEEDS")

if __name__ == "__main__":
    unittest.main()
