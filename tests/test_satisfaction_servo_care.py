"""Offline proof for exact Satisfaction target and Servo tune-up policy."""
import unittest
import contextlib
import io
import json

from scripts.satisfaction_servo_care import main as eval_cli_main

from betterinstincts.satisfaction_points import (
    SatisfactionTargetError, plan_satisfaction_target, verify_satisfaction_outcome,
)
from betterinstincts.servo_care import (
    ServoCareError, evaluate_servo_care,
)

BUILD = "patch:local-unverified"
BEFORE = dict(actor_ref="sim:one", game_build=BUILD, source="EA_NATIVE",
              capture_ref="capture:before", observed_at=100, points=500)


def satisfaction(target=200, **kwargs):
    opts = dict(actor_ref="sim:one", target_points=target, observed=BEFORE,
                game_build=BUILD, now=110, player_requested=True)
    opts.update(kwargs)
    return plan_satisfaction_target(**opts)


def servo(sim_ref="sim:one", **kwargs):
    row = dict(sim_ref=sim_ref, game_build=BUILD, life_state="SERVO",
               life_state_source="EA_NATIVE", life_state_capture_ref="capture:servo",
               observed_at=100, motive_schema="SERVO_FOUR",
               durability_source="EA_NATIVE", durability_capture_ref="capture:need",
               durability_observed_at=100, durability=0.3, charge=0.5,
               player_queue_owned=False, verified_self_maintenance=False, queue=[])
    row.update(kwargs)
    return row


def carer(**kwargs):
    row = dict(actor_ref="sim:one", game_build=BUILD,
               native_tune_up_verified=True, available=True,
               player_queue_owned=False, observed_at=100, queue=[])
    row.update(kwargs)
    return row


def care(**kwargs):
    opts = dict(roster=[servo()], caregivers=[carer()], game_build=BUILD,
                now=110, roster_complete=True, player_active=False)
    opts.update(kwargs)
    return evaluate_servo_care(**opts)


class SatisfactionTests(unittest.TestCase):
    def test_exact_targets_delta_not_absolute_cheat(self):
        self.assertEqual(satisfaction(10000)["suggested_command"],
                         "sims.give_satisfaction_points 9500")
        self.assertEqual(satisfaction(1000000)["delta"], 999500)
        self.assertEqual(satisfaction(200)["state"], "NATIVE_SET_SOURCE_REQUIRED")
        self.assertIsNone(satisfaction(200)["suggested_command"])

    def test_native_exact_set_only_with_source(self):
        result = satisfaction(200, native_exact_set_verified=True,
                              native_source_ref="ea:source-verified")
        self.assertEqual(result["state"], "NATIVE_EXACT_SET_CANDIDATE")
        self.assertEqual(result["native_operation"]["target_points"], 200)
        self.assertFalse(result["effect_authorized"])
        self.assertEqual(satisfaction(200, native_exact_set_verified=True)["state"],
                         "NATIVE_SET_SOURCE_REQUIRED")

    def test_exact_noop(self):
        result = satisfaction(500)
        self.assertEqual(result["state"], "ALREADY_AT_TARGET")
        self.assertIsNone(result["suggested_command"])

    def test_no_player_request_or_wrong_actor(self):
        self.assertEqual(satisfaction(200, player_requested=False)["state"],
                         "PLAYER_REQUEST_REQUIRED")
        self.assertEqual(satisfaction(200, actor_ref="sim:two")["state"],
                         "OBSERVATION_SCOPE_UNVERIFIED")

    def test_stale_unknown_source_not_actionable(self):
        self.assertEqual(satisfaction(200, now=300)["state"], "OBSERVATION_STALE")
        self.assertEqual(satisfaction(200, observed=None)["state"], "OBSERVATION_REQUIRED")
        self.assertEqual(satisfaction(200, observed={**BEFORE, "source": "HUD"})["state"],
                         "OBSERVATION_SCOPE_UNVERIFIED")

    def test_reject_bad_numbers(self):
        for value in (-1, True, 5.5, 2_000_000_001, "200"):
            with self.subTest(value=value), self.assertRaises(SatisfactionTargetError):
                satisfaction(value)

    def test_readback_exact_and_wrong_target(self):
        plan = satisfaction(10000)
        after = {**BEFORE, "points": 10000, "capture_ref": "capture:after",
                 "observed_at": 111}
        self.assertTrue(verify_satisfaction_outcome(plan=plan, observed=after,
                                                     now=112)["verified"])
        self.assertFalse(verify_satisfaction_outcome(plan=plan,
            observed={**after, "actor_ref": "sim:two"}, now=112)["verified"])
        self.assertEqual(verify_satisfaction_outcome(plan=plan,
            observed={**after, "points": 9000}, now=112)["state"], "TARGET_NOT_REACHED")

    def test_replay_not_outcome(self):
        plan = satisfaction(500)
        after = {**BEFORE, "points": 500}
        self.assertEqual(verify_satisfaction_outcome(plan=plan, observed=after,
                                                      now=110)["state"],
                         "REPLAYED_CAPTURE")


class ServoCareTests(unittest.TestCase):
    def test_detects_native_servo_and_proposes_native_action(self):
        r = care()
        self.assertEqual(r["state"], "TUNE_UP_PROPOSED")
        self.assertEqual(r["candidate"]["target_ref"], "sim:one")
        self.assertEqual(r["candidate"]["actor_ref"], "sim:one")
        self.assertFalse(r["effect_authorized"])

    def test_normal_sim_and_simbot_label_not_servo(self):
        for life in ("HUMAN", "SIMBOT"):
            with self.subTest(life=life):
                self.assertIsNone(care(roster=[servo(life_state=life)])["candidate"])

    def test_not_when_durable_or_charge_critical(self):
        self.assertIsNone(care(roster=[servo(durability=0.7)])["candidate"])
        self.assertIsNone(care(roster=[servo(charge=0.08)])["candidate"])

    def test_queued_tuneup_is_not_duplicated(self):
        queued = {"semantic": "SERVO_TUNE_UP", "target_ref": "sim:one"}
        self.assertIsNone(care(roster=[servo(queue=[queued])])["candidate"])

    def test_player_owned_queue_and_takeover_yield(self):
        self.assertIsNone(care(roster=[servo(player_queue_owned=True)])["candidate"])
        self.assertEqual(care(player_active=True)["state"], "YIELD_TO_PLAYER")

    def test_unverified_caregiver_no_action(self):
        self.assertEqual(care(caregivers=[carer(native_tune_up_verified=False)])["state"],
                         "NO_ELIGIBLE_CAREGIVER")
        self.assertEqual(care(caregivers=[])["state"], "NO_ELIGIBLE_CAREGIVER")

    def test_missing_roster_and_stale_motive_no_action(self):
        self.assertEqual(care(roster_complete=False)["state"], "ROSTER_INCOMPLETE")
        self.assertIsNone(care(roster=[servo(durability_observed_at=-100)])["candidate"])
        self.assertIsNone(care(roster=[servo(life_state_source="HUD")])["candidate"])

    def test_portrait_rotation_and_multi_sim_roster(self):
        r = care(roster=[servo("sim:one", life_state="HUMAN"),
                         servo("sim:two", verified_self_maintenance=True)],
                 next_portrait_index=1)
        self.assertEqual(r["roster_size"], 2)
        self.assertEqual(r["candidate"]["target_ref"], "sim:two")
        self.assertEqual(r["next_portrait_index"], 0)

    def test_carer_queue_dedupe_and_unknown_queue_hold(self):
        duplicate = {"semantic": "SERVO_TUNE_UP", "target_ref": "sim:one"}
        self.assertEqual(care(caregivers=[carer(queue=[duplicate])])["state"],
                         "NO_ELIGIBLE_CAREGIVER")
        self.assertEqual(care(caregivers=[carer(queue=None)])["state"],
                         "NO_ELIGIBLE_CAREGIVER")


    def test_reject_duplicate_and_unbounded_rosters(self):
        with self.assertRaises(ServoCareError):
            care(roster=[servo(), servo()])
        with self.assertRaises(ServoCareError):
            care(roster=[servo("sim:" + str(i)) for i in range(33)])


class LocalCLITests(unittest.TestCase):
    def test_points_cli_produces_bounded_advisory_only(self):
        raw = json.dumps(dict(actor_ref="sim:one", target_points=10000,
                              observed=BEFORE, game_build=BUILD,
                              now=110, player_requested=True))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = eval_cli_main(["points", "--input-json", raw])
        self.assertEqual(code, 0)
        report = json.loads(buf.getvalue())
        self.assertEqual(report["state"], "LAB_ADD_ONLY_CANDIDATE")
        self.assertFalse(report["effect_authorized"])

    def test_servo_cli_uses_roster_evidence(self):
        raw = json.dumps(dict(roster=[servo()], caregivers=[carer()],
                              game_build=BUILD, now=110, roster_complete=True))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = eval_cli_main(["servo", "--input-json", raw])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(buf.getvalue())["state"], "TUNE_UP_PROPOSED")

    def test_cli_blocks_unrecognized_fields_and_oversize(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = eval_cli_main(["servo", "--input-json",
                                  '{"unrecognized":true}'])
        self.assertEqual(code, 2)
        self.assertFalse(json.loads(buf.getvalue())["effect_authorized"])
        with contextlib.redirect_stdout(io.StringIO()):
            code = eval_cli_main(["servo", "--input-json", "a" * 48001])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
