import unittest
import json
import subprocess
import sys
from scripts.tandem_source_continuation import assess


def shared(**overrides):
    s = dict(schema_version="moonwake.boundary-to-work/v1", disposition="CONTINUE_ADMITTED_WORK",
             admitted=[{"id": "code", "action": "IMPLEMENT_ADMITTED_SOURCE", "transport": "CONNECTED_PROVIDER"}],
             proof_ceiling="CALLER_ATTESTED_POLICY_ONLY_NO_RUNTIME_OR_PROVIDER_EFFECT",
             approval_granted=False, game_effect_performed=False)
    s.update(overrides)
    return s


def run(**overrides):
    p = dict(shared=shared(), consultation_pass=True, writer_verified=True,
             game_effect_unknown=False, player_busy=False, operator_stop=False,
             exact_parent_open=True)
    p.update(overrides)
    return assess(**p)


class TandemSourceContinuationTests(unittest.TestCase):
    def test_positive_source_lane_preserves_game_authority(self):
        x = run()
        self.assertEqual(x["decision"], "CONTINUE_BOUNDED_SOURCE_WORK")
        self.assertEqual(x["candidate_source_actions"][0]["action"], "IMPLEMENT_ADMITTED_SOURCE")
        self.assertIsNone(x["game_effect_permit"])
        self.assertFalse(x["source_execution_performed"])

    def test_missing_consultation_is_next_executable_gate(self):
        x = run(consultation_pass=False)
        self.assertEqual(x["decision"], "RUN_EXISTING_SEMANTIC_PREFLIGHT")
        self.assertEqual(x["candidate_source_actions"], [])

    def test_writer_conflict_not_permission_theater(self):
        self.assertEqual(run(writer_verified=False)["decision"], "VERIFY_ONE_WRITER_LANE")

    def test_player_busy_still_allows_source(self):
        x = run(player_busy=True)
        self.assertEqual(x["decision"], "CONTINUE_BOUNDED_SOURCE_WORK")
        self.assertEqual(x["game_gate"], "YIELD_GAME_INPUT_TO_PLAYER")

    def test_unknown_effect_cannot_replay_but_code_proceeds(self):
        x = run(game_effect_unknown=True)
        self.assertEqual(x["game_gate"], "RECONCILE_GAME_EFFECT_BEFORE_RETRY")
        self.assertEqual(x["decision"], "CONTINUE_BOUNDED_SOURCE_WORK")

    def test_stop_closes_source_lane(self):
        for patch in (dict(operator_stop=True), dict(exact_parent_open=False),
                      dict(shared=shared(disposition="STOP"))):
            self.assertEqual(run(**patch)["decision"], "STOP_NO_SOURCE_OR_GAME_EFFECT")

    def test_existing_startup_assessor_receipt_is_preserved(self):
        x = run(startup_result=dict(schema="betterinstincts.startup-recovery-assessment/v1",
                                    next_gate="VERIFY_CURRENT_HOST_WIN32_CAPABILITY", control_permit=None))
        self.assertEqual(x["game_gate"], "VERIFY_CURRENT_HOST_WIN32_CAPABILITY")
        with self.assertRaises(ValueError):
            run(startup_result=dict(schema="betterinstincts.startup-recovery-assessment/v1", control_permit=True))

    def test_reject_self_grant_and_unknown_actions(self):
        for data in (shared(approval_granted=True), shared(game_effect_performed=True),
                     shared(admitted=[{"id": "x", "action": "CLICK_ALLOW", "transport": "LOCAL_NATIVE"}]),
                     shared(schema_version="moonwake.unknown/v9"),
                     shared(admitted=[{"id": "code", "action": "IMPLEMENT_ADMITTED_SOURCE", "transport": "LOCAL_NATIVE"}]*2)):
            with self.assertRaises(ValueError):
                run(shared=data)

    def test_cli_positive_and_preflight_exit_codes(self):
        packet = dict(shared=shared(), consultation_pass=True, writer_verified=True,
                      game_effect_unknown=False, player_busy=True, operator_stop=False,
                      exact_parent_open=True)
        for accepted, code in ((True, 0), (False, 20)):
            packet["consultation_pass"] = accepted
            proc = subprocess.run([sys.executable, "-m", "scripts.tandem_source_continuation"],
                                  input=json.dumps(packet), text=True, capture_output=True)
            self.assertEqual(proc.returncode, code, proc.stderr)
            self.assertIsNone(json.loads(proc.stdout)["game_effect_permit"])
        bad = subprocess.run([sys.executable, "-m", "scripts.tandem_source_continuation"],
                             input="not-json", text=True, capture_output=True)
        self.assertEqual(bad.returncode, 2)

    def test_bad_boolean_and_parent_input(self):
        for patch in (dict(consultation_pass=1), dict(operator_stop="no")):
            with self.assertRaises(ValueError):
                run(**patch)

if __name__ == '__main__':
    unittest.main()
