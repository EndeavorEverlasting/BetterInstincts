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


if __name__ == "__main__":
    unittest.main()
