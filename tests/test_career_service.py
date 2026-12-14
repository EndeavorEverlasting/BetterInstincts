import unittest

from betterinstincts.career_service import (
    CareerServiceError,
    compact_career_service,
    evaluate_career_service,
    load_contract,
    should_attach_career_service,
    evaluate_work_shift_tone,
)

GREEN = dict(hunger=0.9, bladder=0.9, energy=0.9, hygiene=0.9, fun=0.9, social=0.9)
HUNGRY = {**GREEN, "hunger": 0.2}


class CareerServiceTests(unittest.TestCase):
    def _shift(self, **updates):
        row = {
            "schema": "betterinstincts.work-shift.observation/v1",
            "member_key": "sim:one",
            "capture_ref": "capture:work001",
            "shift_ref": "shift:career001",
            "state": "AT_WORK",
            "work_mode": "RABBIT_HOLE",
            "promotion_requirements": "MET",
            "daily_task": "COMPLETE",
            "performance": "BELOW_TARGET",
            "current_tone": "NORMAL",
            "tone_owner": "GAME",
            "work_hard_available": True,
        }
        row.update(updates)
        return row

    def _tone(self, shift, **kwargs):
        return evaluate_work_shift_tone(
            shift, member_key="sim:one", capture_ref="capture:work001",
            wellbeing_ready=kwargs.get("wellbeing_ready", True),
            player_reserved=kwargs.get("player_reserved", False),
        )

    def test_work_hard_is_a_proposal_not_a_promotion_or_effect(self):
        report = self._tone(self._shift())
        self.assertEqual(report["gate"], "WORK_HARD_ADMISSION_REQUIRED")
        self.assertEqual(report["recommended_tone"], "WORK_HARD")
        self.assertFalse(report["handoff_ready"])
        self.assertFalse(report["execute_allowed"])
        self.assertFalse(report["promotion_guaranteed"])

    def test_confirmed_work_hard_releases_actor_attention_without_reapplying(self):
        report = self._tone(self._shift(current_tone="WORK_HARD"))
        self.assertEqual(report["gate"], "WORK_HARD_OBSERVED_HANDOFF_READY")
        self.assertTrue(report["handoff_ready"])
        self.assertIsNone(report["recommended_tone"])

    def test_preserves_player_owned_other_and_unknown_tones(self):
        for row in (
            self._shift(tone_owner="PLAYER"),
            self._shift(tone_owner="UNKNOWN"),
            self._shift(current_tone="OTHER"),
            self._shift(current_tone="UNKNOWN"),
        ):
            with self.subTest(tone=row):
                report = self._tone(row)
                self.assertEqual(report["gate"], "PRESERVE_EXISTING_OR_UNKNOWN_WORK_TONE")
                self.assertTrue(report["handoff_ready"])
                self.assertIsNone(report["recommended_tone"])

    def test_promotion_unmet_daily_task_or_performance_blocks_work_hard(self):
        for change in (
            {"promotion_requirements": "UNMET"},
            {"promotion_requirements": "UNKNOWN"},
            {"daily_task": "INCOMPLETE"},
            {"daily_task": "UNKNOWN"},
            {"performance": "READY"},
            {"performance": "UNKNOWN"},
        ):
            with self.subTest(change=change):
                report = self._tone(self._shift(**change))
                self.assertEqual(report["gate"], "PROMOTION_OPPORTUNITY_NOT_PROVEN")
                self.assertTrue(report["handoff_ready"])
        self.assertEqual(
            self._tone(self._shift(daily_task="NOT_REQUIRED"))["gate"],
            "WORK_HARD_ADMISSION_REQUIRED",
        )

    def test_low_wellbeing_or_unavailable_tone_skips_not_retries(self):
        self.assertEqual(
            self._tone(self._shift(), wellbeing_ready=False)["gate"],
            "WELLBEING_FIRST_SKIP_WORK_HARD",
        )
        self.assertEqual(
            self._tone(self._shift(work_hard_available=False))["gate"],
            "WORK_HARD_NOT_OBSERVED_AVAILABLE",
        )

    def test_active_career_and_player_reservation_are_not_rabbit_holes(self):
        self.assertEqual(
            self._tone(self._shift(work_mode="ACTIVE_CAREER"))["gate"],
            "ACTIVE_OR_UNKNOWN_CAREER_HOLD",
        )
        self.assertFalse(
            self._tone(self._shift(work_mode="UNKNOWN"))["handoff_ready"],
        )
        self.assertFalse(
            self._tone(self._shift(), player_reserved=True)["handoff_ready"],
        )

    def test_incomplete_or_stale_shift_observation_fails_closed(self):
        cases = [
            self._shift(member_key="sim:other"),
            self._shift(capture_ref="capture:stale"),
            self._shift(work_mode="INVALID"),
            self._shift(state="LEAVING"),
            self._shift(work_hard_available="yes"),
        ]
        missing = self._shift()
        missing.pop("shift_ref")
        cases.append(missing)
        for shift in cases:
            with self.subTest(shift=shift), self.assertRaises(CareerServiceError):
                self._tone(shift)

    def test_contract_loads(self):
        cfg = load_contract()
        self.assertEqual(cfg["schema"], "betterinstincts.career-service/v1")
        self.assertIn("high_school_student", cfg["career_tracks"])

    def test_survival_suspends_action_but_holds_obligation(self):
        report = evaluate_career_service(
            HUNGRY,
            homework_pending=True,
            inventory_has_homework=True,
            location_kind="home",
            life_stage="teen",
        )
        self.assertTrue(report["obligation_held"])
        self.assertEqual(report["microsystem_state"], "SUSPENDED_FOR_SURVIVAL")
        self.assertEqual(report["gate"], "SUSPENDED_FOR_SURVIVAL")
        self.assertEqual(report["next_actions"], [])
        self.assertIn("SURVIVAL_SUSPENDS_CAREER_ACTION_NOT_OBLIGATION", report["findings"])

    def test_prior_suspended_obligation_resumes_when_survival_green(self):
        suspended = evaluate_career_service(
            HUNGRY,
            homework_pending=True,
            inventory_has_homework=True,
            location_kind="home",
            life_stage="teen",
            capture_ref="capture:prior",
        )
        resumed = evaluate_career_service(
            GREEN,
            homework_pending=True,
            inventory_has_homework=True,
            location_kind="home",
            life_stage="teen",
            prior_state=suspended,
            capture_ref="capture:resume",
        )
        self.assertTrue(resumed["obligation_held"])
        self.assertEqual(resumed["microsystem_state"], "READY")
        self.assertEqual(resumed["gate"], "CAREER_READY_AFTER_NEEDS")
        self.assertTrue(resumed["next_actions"])
        self.assertIn("CAREER_RESUMED_AFTER_SURVIVAL_OR_CONTINUITY", resumed["findings"])

    def test_completed_homework_clears_even_with_prior_and_book_tokens(self):
        suspended = evaluate_career_service(
            HUNGRY,
            homework_pending=True,
            inventory_has_homework=False,
            homework_on_lot=True,
            available_objects=["homework"],
            location_kind="home",
            life_stage="teen",
        )
        done = evaluate_career_service(
            GREEN,
            homework_pending=False,
            inventory_has_homework=True,
            available_objects=["homework"],
            location_kind="home",
            life_stage="teen",
            prior_state=suspended,
        )
        self.assertFalse(done["obligation_held"])
        self.assertEqual(done["microsystem_state"], "COMPLETE")
        self.assertIn("CAREER_OBLIGATION_CLEARED_EXPLICIT_COMPLETE", done["findings"])

    def test_premises_block_holds_obligation(self):
        report = evaluate_career_service(
            GREEN,
            homework_pending=True,
            location_kind="school",
            school_day_active=True,
            life_stage="teen",
        )
        self.assertTrue(report["obligation_held"])
        self.assertEqual(report["microsystem_state"], "PREMISES_BLOCKED")

    def test_player_yield_preserves_tracking_flag_path(self):
        report = evaluate_career_service(
            GREEN,
            homework_pending=True,
            inventory_has_homework=True,
            location_kind="home",
            life_stage="teen",
            player_directed=True,
        )
        self.assertEqual(report["microsystem_state"], "YIELDED")
        self.assertTrue(report["obligation_held"])
        self.assertEqual(report["next_actions"], [])

    def test_attach_from_prior_without_fresh_homework_flag_still_tracks_when_pending(self):
        prior = {
            "obligation_held": True,
            "microsystem_state": "SUSPENDED_FOR_SURVIVAL",
            "obligation": {
                "track": "high_school_student",
                "daily_task": "homework",
                "source": "prior",
                "resume_condition": "FRESH_SURVIVAL_GREEN_HOME_REVALIDATION",
            },
        }
        self.assertTrue(should_attach_career_service(prior_state=prior))
        # Without homework_pending the obligation clears (explicit complete).
        cleared = evaluate_career_service(GREEN, prior_state=prior, life_stage="teen")
        self.assertEqual(cleared["microsystem_state"], "COMPLETE")

    def test_ready_inventory_missing_recovery_ladder(self):
        report = evaluate_career_service(
            GREEN,
            homework_pending=True,
            inventory_has_homework=False,
            homework_on_lot=True,
            available_objects=["homework book"],
            location_kind="home",
            life_stage="teen",
        )
        self.assertEqual(report["microsystem_state"], "READY")
        self.assertTrue(report["next_actions"])
        self.assertEqual(report["lanes"]["teen_homework"]["gate"], "HOMEWORK_INVENTORY_MISSING")

    def test_compact_strips_lane_bulk(self):
        report = evaluate_career_service(
            GREEN,
            homework_pending=True,
            inventory_has_homework=True,
            location_kind="home",
            life_stage="teen",
        )
        compact = compact_career_service(report)
        self.assertTrue(compact["compacted"])
        self.assertTrue(compact["obligation_held"])
        self.assertIn("teen_homework", compact["lanes"])

    def test_six_needs_required(self):
        with self.assertRaises(CareerServiceError):
            evaluate_career_service({"hunger": 0.5}, homework_pending=True, life_stage="teen")




class ShiftReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.scope = dict(
            game_build="1.121.361.1020", process_instance_ref="process:1",
            session_ref="session-one", save_ref="save:1", zone_ref="zone:1",
            sim_ref="sim:1", career_ref="career:1", shift_ref="shift:1", state_revision="state:1",
        )
        self.attendance = dict(
            self.scope, source="EA_CAREER_TRACKER", capture_ref="attendance:1",
            captured_at_epoch_ms=4_900, currently_at_work=True,
            regular_rabbit_hole_shift=True, in_shift_window=True, on_leave=False,
            working_from_home=False, active_career_event=False,
            rabbit_hole_id_retained=True, ever_attended_this_shift=True,
        )
        self.presence = dict(
            self.scope, source="EA_ZONE_AND_INTERACTION_STATE", capture_ref="presence:1",
            captured_at_epoch_ms=4_950, paused=False, player_active=False,
            player_owned_queue=False, pending_transition=False,
            rabbit_hole_service_record=False, career_interaction_present=False,
            physically_on_lot=True,
        )

    def assess(self, **kwargs):
        from betterinstincts.career_service import assess_shift_reconciliation

        return assess_shift_reconciliation(
            self.scope, self.attendance | kwargs.get("attendance", {}),
            self.presence | kwargs.get("presence", {}), now_epoch_ms=5_000,
        )

    def test_attendance_contradiction_and_orphan_reference_are_distinct(self):
        self.assertEqual(self.assess(), "ATTENDANCE_CONTRADICTION_REVIEW_REQUIRED")
        self.assertEqual(self.assess(attendance={
            "currently_at_work": False, "ever_attended_this_shift": False,
        }), "INACTIVE_RABBIT_HOLE_REFERENCE_REVIEW_REQUIRED")
        self.assertEqual(self.assess(attendance={"currently_at_work": False}),
                         "NO_CONFIRMED_SHIFT_CONTRADICTION")

    def test_scope_freshness_and_independence(self):
        for overrides in (
            {"sim_ref": "sim:2"}, {"shift_ref": "shift:2"}, {"save_ref": "save:2"},
            {"state_revision": "state:2"}, {"process_instance_ref": "process:2"}, {"game_build": "1.121.361.1030"},
            {"captured_at_epoch_ms": 2_999}, {"captured_at_epoch_ms": 5_001},
        ):
            with self.subTest(overrides=overrides):
                self.assertEqual(self.assess(presence=overrides), "SHIFT_OBSERVATION_UNVERIFIED")
        self.assertEqual(self.assess(presence={"capture_ref": "attendance:1"}),
                         "SHIFT_OBSERVATION_PROVENANCE_UNVERIFIED")

    def test_player_queue_pause_and_actual_rabbit_hole_hold(self):
        for field in ("paused", "player_active", "player_owned_queue", "pending_transition",
                      "rabbit_hole_service_record", "career_interaction_present"):
            with self.subTest(field=field):
                self.assertEqual(self.assess(presence={field: True}),
                                 "SHIFT_PRESENCE_OR_OWNERSHIP_HOLD")
        self.assertEqual(self.assess(presence={"physically_on_lot": None}),
                         "SHIFT_PRESENCE_OR_OWNERSHIP_HOLD")

    def test_exempt_shift_and_shift_boundary(self):
        for field in ("on_leave", "working_from_home", "active_career_event"):
            with self.subTest(field=field):
                self.assertEqual(self.assess(attendance={field: True}), "SHIFT_NOT_ELIGIBLE")
        self.assertEqual(self.assess(attendance={"in_shift_window": False}), "SHIFT_NOT_ELIGIBLE")

    def test_brain_requires_active_matching_session_and_returns_no_permit(self):
        from unittest.mock import patch
        from betterinstincts import host_listener

        from pathlib import Path
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as directory, patch.multiple(
            host_listener, ROOT=Path(directory).resolve(),
            OUTPUT=Path(directory).resolve() / "dist" / "host-listener",
        ):
            host_listener.activate("session-one")
            host_listener.activate("session-two")
            self.assertEqual(host_listener.assess_native_shift(
                "session-one", self.scope, self.attendance, self.presence, now_epoch_ms=5_000,
            ), {"state": "SHIFT_ASSESSMENT_NOT_ENABLED", "control_permit": None})
            for session, expected in (
                ("session-two", "SHIFT_SCOPE_UNVERIFIED"),
                ("session-one", "ATTENDANCE_CONTRADICTION_REVIEW_REQUIRED"),
            ):
                self.assertEqual(host_listener.assess_native_shift(
                    session, self.scope, self.attendance, self.presence, now_epoch_ms=5_000,
                    explicit_opt_in=True,
                ), {"state": expected, "control_permit": None})
            host_listener.deactivate("session-one")
            with self.assertRaises(host_listener.HostListenerError):
                host_listener.assess_native_shift(
                    "session-one", self.scope, self.attendance, self.presence, now_epoch_ms=5_000,
                    explicit_opt_in=True,
                )



if __name__ == "__main__":
    unittest.main()
