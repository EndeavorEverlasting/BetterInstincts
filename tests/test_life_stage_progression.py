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

if __name__ == "__main__":
    unittest.main()
