"""Regression cases from lowest-basement pool/room/floor/stairs correction."""
from __future__ import annotations

import unittest

from betterinstincts import basement_recovery as br


def observation(**facts):
    return {
        "schema": "betterinstincts.basement-observation/v1",
        "story": "BASEMENT_2",
        "facts": {
            key: {"value": value, "source": "OPERATOR_REPORTED"}
            for key, value in facts.items()
        },
    }


class BasementRecoveryTests(unittest.TestCase):
    def test_contract_keeps_floor_and_elevation_separate(self):
        cfg = br.load_contract()
        self.assertIn("GRID_NOT_FLOOR_PROOF", cfg["invariants"])
        self.assertIn("LOWER_STORY", cfg["forbidden_suggestions"])
        self.assertFalse("SAVE_TO_MY_LIBRARY" in cfg["forbidden_suggestions"])

    def test_visible_walls_without_recognized_room(self):
        result = br.assess(observation(
            upper_story_exists=True, lowest_existing_basement=True,
            wall_geometry_visible=True, room_recognized=False, floor_present=False,
            stairs_blocked=True, pool_glass_intact=True))
        self.assertEqual(result["first_diagnostic_step"], "TEST_SMALL_INSET_ENCLOSED_ROOM_ON_SAME_STORY")
        self.assertIn("VISIBLE_WALLS_DO_NOT_PROVE_ENCLOSED_ROOM", result["diagnosis"])
        self.assertIn("PRESERVE_SUCCESSFUL_POOL_GLASS", result["diagnosis"])
        self.assertFalse(result["level_change_allowed"])
        self.assertFalse(result["game_input_authorized"])

    def test_grid_cannot_be_promoted_to_floored_room(self):
        result = br.assess(observation(wall_geometry_visible=True))
        self.assertIn("FLOOR_MISSING_OR_UNVERIFIED", result["diagnosis"])
        self.assertEqual(result["first_diagnostic_step"], "TEST_SMALL_INSET_ENCLOSED_ROOM_ON_SAME_STORY")
        self.assertEqual(result["proof_state"], "OPERATOR_OR_SCREENSHOT_ADVISORY_NOT_EA_NATIVE_CERT")

    def test_verified_room_missing_floor(self):
        result = br.assess(observation(room_recognized=True, floor_present=False))
        self.assertEqual(result["first_diagnostic_step"], "SELECT_EXISTING_ROOM_AND_BUILD_FLOOR_ON_SAME_STORY")

    def test_stair_blockage_after_floor_confirmed(self):
        result = br.assess(observation(
            room_recognized=True, floor_present=True,
            stairs_blocked=True, upper_landing_clear=False))
        self.assertEqual(result["first_diagnostic_step"], "CHECK_BOTH_STAIR_LANDINGS_AND_HEADROOM")
        self.assertNotIn("LOWER_ROOM", [result["first_diagnostic_step"]])
        self.assertIn("STAIRS_LINK_BLOCKED_CAUSE_NOT_YET_CERTIFIED", result["diagnosis"])

    def test_exterior_glass_failure_does_not_erase_successful_pool(self):
        result = br.assess(observation(
            exterior_glass_rejected=True, pool_glass_intact=True))
        self.assertIn("REJECTED_BASEMENT_EXTERIOR_IS_NOT_INTERIOR_WALL", result["diagnosis"])
        self.assertIn("POOL_GLASS", result["preserve"])
        self.assertIn("APPLY_GLASS_TO_REJECTED_EXTERIOR", result["never_suggest"])

    def test_library_checkpoint_is_required_before_structure_mutation(self):
        result = br.assess(observation(room_recognized=False))
        self.assertEqual(result["before_structure_change"], "SAVE_TO_MY_LIBRARY_AND_VERIFY_CHECKPOINT")
        result2 = br.assess(observation(room_recognized=False, library_checkpoint_fresh=True))
        self.assertIsNone(result2["before_structure_change"])
        self.assertFalse(result2["game_input_authorized"])

    def test_operator_screenshot_is_not_a_native_cert(self):
        item = observation(room_recognized=True, floor_present=True)
        for field in item["facts"].values():
            field["source"] = "SCREENSHOT_OBSERVED"
        result = br.assess(item)
        self.assertEqual(result["proof_state"], "OPERATOR_OR_SCREENSHOT_ADVISORY_NOT_EA_NATIVE_CERT")

    def test_native_tag_is_not_independent_live_certification(self):
        item = observation(room_recognized=True, floor_present=True)
        for field in item["facts"].values():
            field["source"] = "EA_NATIVE_OBSERVED"
        result = br.assess(item)
        self.assertEqual(result["proof_state"], "EA_NATIVE_GEOMETRY_REPORTED_NOT_INDEPENDENTLY_CERTIFIED")
        self.assertIn("NOT_NATIVE_ROOM_FLOOR_OR_STAIR_CERT", result["proof_ceiling"])

    def test_unknown_source_must_not_claim_positive_fact(self):
        item = observation(room_recognized=True)
        item["facts"]["room_recognized"]["source"] = "UNKNOWN"
        with self.assertRaisesRegex(br.BasementRecoveryError, "UNKNOWN_SOURCE"):
            br.assess(item)

    def test_unattributed_fact_rejected(self):
        item = observation()
        item["facts"]["floor_present"] = False
        with self.assertRaisesRegex(br.BasementRecoveryError, "FACT_NOT_SOURCE_TAGGED"):
            br.assess(item)

    def test_never_infer_deeper_basement_or_third_level(self):
        result = br.assess(observation(lowest_existing_basement=True))
        self.assertIn("BUILD_THIRD_BASEMENT", result["never_suggest"])
        self.assertIn("LOWER_STORY", result["never_suggest"])
        self.assertEqual(result["story"], "BASEMENT_2")

    def test_reject_unrecognized_or_unsupported_story(self):
        item = observation()
        item["story"] = "BASEMENT_3"
        with self.assertRaisesRegex(br.BasementRecoveryError, "INVALID_EXISTING_STORY"):
            br.assess(item)


if __name__ == "__main__":
    unittest.main()
