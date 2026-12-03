"""SPAWN_STORM quiesce: Sims-only termination, latch preserved, no relaunch."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import activity_control as control
from scripts import storm_quiesce as quiesce


class StormQuiesceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_refuses_without_spawn_storm_latch(self):
        with self.assertRaisesRegex(quiesce.StormQuiesceError, "REQUIRES_ACTIVE_SPAWN_STORM"):
            quiesce.quiesce(self.root, execute=False)
        control.request_stop(self.root, "OPERATOR_REQUEST")
        with self.assertRaisesRegex(quiesce.StormQuiesceError, "REQUIRES_ACTIVE_SPAWN_STORM"):
            quiesce.quiesce(self.root, execute=False)

    def test_execute_terminates_only_inventoried_sims_and_keeps_latch(self):
        control.request_stop(self.root, "SPAWN_STORM")
        inventory = {101: "TS4_x64.exe", 202: "TS4_x64_fpb.exe"}
        calls = []

        def fake_run(command, **kwargs):
            calls.append(command)
            class Result:
                returncode = 0
                stdout = "SUCCESS"
                stderr = ""
            return Result()

        with patch.object(quiesce, "_inventory", side_effect=[inventory, {}]):
            with patch.object(quiesce.subprocess, "run", side_effect=fake_run):
                with patch.object(quiesce.sys, "platform", "win32"):
                    result = quiesce.quiesce(self.root, execute=True)
        self.assertEqual(result["state"], "STORM_PROCESSES_QUIESCED")
        self.assertEqual(result["before_count"], 2)
        self.assertEqual(result["after_count"], 0)
        self.assertEqual(control.status(self.root)["reason"], "SPAWN_STORM")
        self.assertEqual(
            [tuple(c[:3]) for c in calls],
            [("taskkill.exe", "/PID", "101"), ("taskkill.exe", "/PID", "202")],
        )
        self.assertTrue(Path(result["receipt"]).is_file())

    def test_single_pid_timeout_never_escalates_to_tree_kill(self):
        from subprocess import TimeoutExpired

        calls = []

        def timeout(command, **kwargs):
            calls.append(command)
            raise TimeoutExpired(command, kwargs["timeout"])

        with patch.object(quiesce.subprocess, "run", side_effect=timeout):
            result = quiesce._terminate(123)
        self.assertEqual(calls, [["taskkill.exe", "/PID", "123", "/F"]])
        self.assertEqual(len(result["attempts"]), 1)
        self.assertTrue(result["attempts"][0]["timed_out"])
        self.assertNotIn("/T", str(result))

    def test_unavailable_post_inventory_cannot_be_reported_as_zero(self):
        control.request_stop(self.root, "SPAWN_STORM")
        with patch.object(quiesce, "_inventory", side_effect=[
            {101: "TS4_x64.exe"}, quiesce.StormQuiesceError("inventory lost")
        ]), patch.object(quiesce, "_terminate", return_value={"pid": 101, "attempts": []}), patch.object(quiesce.time, "sleep"):
            result = quiesce.quiesce(self.root, execute=True)
        self.assertEqual(result["state"], "STORM_QUIESCE_INVENTORY_UNVERIFIED")
        self.assertIsNone(result["after_count"])
        self.assertIsNone(result["after"])
        self.assertEqual(result["after_inventory_state"], "UNAVAILABLE_AFTER_QUIESCE")
        self.assertEqual(control.status(self.root)["reason"], "SPAWN_STORM")
        receipt = __import__("json").loads(Path(result["receipt"]).read_text(encoding="utf-8"))
        self.assertIsNone(receipt["after_count"])

    def test_cli_returns_failure_for_unverified_inventory(self):
        with patch.object(quiesce, "quiesce", return_value={
            "state": "STORM_QUIESCE_INVENTORY_UNVERIFIED"
        }):
            self.assertEqual(quiesce.main(["--execute"]), 2)

    def test_same_second_repeated_quiesce_has_distinct_receipts(self):
        control.request_stop(self.root, "SPAWN_STORM")
        with patch.object(quiesce, "_inventory", return_value={}), patch.object(quiesce.time, "time", return_value=1000), patch.object(quiesce.time, "time_ns", side_effect=[1001, 1002]):
            first = quiesce.quiesce(self.root, execute=True)
            second = quiesce.quiesce(self.root, execute=True)
        self.assertNotEqual(first["receipt"], second["receipt"])
        self.assertEqual(first["state"], "STORM_ALREADY_ABSENT")
        self.assertEqual(second["state"], "STORM_ALREADY_ABSENT")
        self.assertTrue(Path(first["receipt"]).is_file())
        self.assertTrue(Path(second["receipt"]).is_file())


if __name__ == "__main__":
    unittest.main()
