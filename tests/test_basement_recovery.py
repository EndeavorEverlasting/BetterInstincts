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



class BasementBlockClusterVideoTests(unittest.TestCase):
    """Replay user-visible evidence, not an EA native engine snapshot."""

    def clip(self):
        import json
        from pathlib import Path
        return json.loads(
            (Path(__file__).parent / "fixtures" / "basement_block_cluster_case_412.json")
            .read_text(encoding="utf-8")
        )

    def test_exact_recorded_rejection_delete_retry(self):
        out = br.assess_reproduction(self.clip())
        self.assertEqual(out["status"], "OBSERVED_BEFORE_AFTER_MANUAL_REPRODUCTION")
        self.assertEqual([e["kind"] for e in out["events"]],
                         ["WALL_PLACEMENT_REJECTED", "NEIGHBOR_SEGMENT_REMOVED",
                          "WALL_PRESENT_AFTER_RETRY"])
        self.assertEqual(out["same_grid_segment"], "OPERATOR_REPORTED_NOT_GEOMETRY_CALIBRATED")
        self.assertEqual(out["root_cause"], "UNKNOWN_EA_BLOCK_CLUSTER_CLASSIFICATION")
        self.assertFalse(out["native_game_fix"])
        self.assertFalse(out["room_floor_stair_certified"])
        self.assertFalse(out["game_input_authorized"])
        self.assertFalse(out["level_change_allowed"])

    def test_missing_delete_cannot_prove_causal_replay(self):
        case = self.clip()
        case["events"].pop(1)
        with self.assertRaisesRegex(br.BasementRecoveryError, "REPRO_EVENTS_INCOMPLETE"):
            br.assess_reproduction(case)

    def test_same_spot_claim_stays_uncertified(self):
        case = self.clip()
        case["same_target_operator_claimed"] = False
        out = br.assess_reproduction(case)
        self.assertEqual(out["same_grid_segment"], "NOT_ESTABLISHED")

    def test_reversed_order_is_rejected(self):
        case = self.clip()
        case["events"][1], case["events"][2] = case["events"][2], case["events"][1]
        with self.assertRaisesRegex(br.BasementRecoveryError, "REPRO_EVENT_ORDER_INVALID"):
            br.assess_reproduction(case)

    def test_nonmonotonic_timestamps_are_rejected(self):
        case = self.clip()
        case["events"][2]["at_ms"] = 15000
        with self.assertRaisesRegex(br.BasementRecoveryError, "REPRO_TIME_ORDER_INVALID"):
            br.assess_reproduction(case)

    def test_wrong_failure_string_does_not_count(self):
        case = self.clip()
        case["events"][0]["error"] = "Action not possible here"
        with self.assertRaisesRegex(br.BasementRecoveryError, "REPRO_EXACT_ERROR_MISSING"):
            br.assess_reproduction(case)

    def test_evidence_requires_actual_video_frames_not_self_report(self):
        case = self.clip()
        case["events"][2]["source"] = "OPERATOR_REPORTED"
        with self.assertRaisesRegex(br.BasementRecoveryError, "REPRO_VIDEO_SOURCE_REQUIRED"):
            br.assess_reproduction(case)

    def test_reject_public_leak_of_private_source_url(self):
        case = self.clip()
        case["capture_provenance"]["raw_source_urls"] = "https://drive.google.com/file/d/foo"
        with self.assertRaisesRegex(br.BasementRecoveryError, "REPRO_RAW_LINK_EXPOSURE"):
            br.assess_reproduction(case)

    def test_do_not_self_certify_unsupported_grid_coordinates(self):
        case = self.clip()
        case["capture_provenance"]["exact_grid_coordinates"] = "(4,6)"
        with self.assertRaisesRegex(br.BasementRecoveryError, "REPRO_GRID_CANNOT_SELF_CERTIFY"):
            br.assess_reproduction(case)

    def test_other_floor_does_not_satisfy_same_story_proof(self):
        case = self.clip()
        case["story"] = "FLOOR_1"
        with self.assertRaisesRegex(br.BasementRecoveryError, "REPRO_EXISTING_BASEMENT_REQUIRED"):
            br.assess_reproduction(case)

    def test_invalid_capture_ref_denied(self):
        case = self.clip()
        case["events"][0]["capture_ref"] = "../../private"
        with self.assertRaisesRegex(br.BasementRecoveryError, "REPRO_CAPTURE_REFERENCE_INVALID"):
            br.assess_reproduction(case)

    def test_unknown_error_cannot_be_certified_as_block_cluster(self):
        case = self.clip()
        del case["events"][0]["error"]
        with self.assertRaisesRegex(br.BasementRecoveryError, "REPRO_EXACT_ERROR_MISSING"):
            br.assess_reproduction(case)


class DistantPoolSpatialContextTests(unittest.TestCase):
    """Clip C corrects a local-proximity theory without proving system settings."""

    def context(self):
        import json
        from pathlib import Path
        return json.loads(
            (Path(__file__).parent / "fixtures" / "basement_spatial_context_case_412.json")
            .read_text(encoding="utf-8")
        )

    def test_video_shows_pool_on_opposite_side_and_disfavors_nearby_pool(self):
        result = br.assess_spatial_context(self.context())
        self.assertEqual(result["spatial_relation"], "OPPOSITE_SIDE")
        self.assertEqual(result["pool_proximity_assessment"],
                         "LOCAL_POOL_PROXIMITY_DISFAVORED_BY_OBSERVED_DISTANCE")
        self.assertEqual(result["status"], "LOCATION_CORRECTION_RECONCILED")
        self.assertFalse(result["game_input_authorized"])

    def test_distant_pool_does_not_rule_out_lotwide_pool_system(self):
        result = br.assess_spatial_context(self.context())
        self.assertFalse(result["pool_system_ruled_out"])
        self.assertEqual(result["cause_hypotheses"]["LOT_WIDE_POOL_SYSTEM"],
                         "HYPOTHESIS_NOT_NATIVE_CERTIFIED")

    def test_terrain_and_foundation_remain_hypotheses_not_settings_observations(self):
        result = br.assess_spatial_context(self.context())
        self.assertFalse(result["terrain_or_level_settings_verified"])
        self.assertEqual(result["cause_hypotheses"]["TERRAIN_SYSTEM_CONFIGURATION"],
                         "HYPOTHESIS_NOT_NATIVE_CERTIFIED")
        self.assertEqual(result["cause_hypotheses"]["FOUNDATION_OR_LEVEL_CONFIGURATION"],
                         "HYPOTHESIS_NOT_NATIVE_CERTIFIED")
        self.assertEqual(result["root_cause"], "UNDETERMINED")
        self.assertFalse(result["native_game_fix"])

    def test_prior_local_wall_replay_is_kept_separate_from_engine_cause(self):
        result = br.assess_spatial_context(self.context())
        self.assertEqual(result["observed_local_wall_topology_response"],
                         "PRIOR_BEFORE_AFTER_VIDEO_SUPPORTED_NOT_ROOT_CAUSE")
        self.assertEqual(result["before_structure_change"],
                         "SAVE_TO_MY_LIBRARY_AND_VERIFY_CHECKPOINT")

    def test_unknown_relation_does_not_infer_nearby_pool(self):
        case = self.context()
        case["pool_to_failure_relation"] = "UNKNOWN"
        case["relation_source"] = "UNKNOWN"
        result = br.assess_spatial_context(case)
        self.assertEqual(result["pool_proximity_assessment"], "LOCAL_POOL_PROXIMITY_UNKNOWN")

    def test_nearby_other_case_does_not_assert_pool_causality(self):
        case = self.context()
        case["pool_to_failure_relation"] = "NEARBY"
        result = br.assess_spatial_context(case)
        self.assertEqual(result["pool_proximity_assessment"],
                         "LOCAL_POOL_PROXIMITY_POSSIBLE_NOT_CAUSALITY")
        self.assertEqual(result["root_cause"], "UNDETERMINED")

    def test_unknown_source_cannot_attest_opposite_relation(self):
        case = self.context()
        case["relation_source"] = "UNKNOWN"
        with self.assertRaisesRegex(br.BasementRecoveryError, "UNKNOWN_CANNOT_ATTEST"):
            br.assess_spatial_context(case)

    def test_raw_private_google_drive_url_is_not_an_accepted_capture_alias(self):
        case = self.context()
        case["clip_alias"] = "https://drive.google.com/file/d/example"
        with self.assertRaisesRegex(br.BasementRecoveryError, "CAPTURE_ALIAS_INVALID"):
            br.assess_spatial_context(case)

    def test_malformed_candidates_fail_closed(self):
        case = self.context()
        case["candidate_systems"] = [{"config": "pool"}]
        with self.assertRaisesRegex(br.BasementRecoveryError, "CANDIDATES_INVALID"):
            br.assess_spatial_context(case)

    def test_no_overwriting_original_lot_or_accidental_third_basement(self):
        case = self.context()
        case["story"] = "BASEMENT_3"
        with self.assertRaisesRegex(br.BasementRecoveryError, "LOT_STORY_INVALID"):
            br.assess_spatial_context(case)

    def test_unexpected_fields_cannot_smuggle_engine_certification(self):
        case = self.context()
        case["native_fix_certified"] = True
        with self.assertRaisesRegex(br.BasementRecoveryError, "FIELDS_INVALID"):
            br.assess_spatial_context(case)

    def test_cli_reads_explicit_fixture_without_game_access(self):
        from pathlib import Path
        from scripts.basement_recovery import spatial_context_file
        path = Path(__file__).parent / "fixtures" / "basement_spatial_context_case_412.json"
        result = spatial_context_file(path)
        self.assertEqual(result["source"]["clip_alias"], "CLIP_C_20261213_174054")
        self.assertFalse(result["native_game_fix"])

if __name__ == "__main__":
    unittest.main()
