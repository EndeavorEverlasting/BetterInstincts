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


    def test_337_storm_images_are_batched_with_no_descendant_tree_or_other_images(self):
        control.request_stop(self.root, "SPAWN_STORM")
        inventory = {n: "TS4_x64_fpb.exe" for n in range(100, 437)}
        calls = []

        def fake_run(command, **kwargs):
            calls.append(command)
            from types import SimpleNamespace
            return SimpleNamespace(returncode=0, stdout="done", stderr="")

        with patch.object(quiesce, "_inventory", side_effect=[inventory, {}]):
            with patch.object(quiesce.subprocess, "run", side_effect=fake_run):
                result = quiesce.quiesce(self.root, execute=True)
        self.assertEqual(result["state"], "STORM_PROCESSES_QUIESCED")
        self.assertEqual(result["before_count"], 337)
        self.assertEqual(result["after_count"], 0)
        self.assertEqual(len(calls), 11)
        self.assertTrue(all(command[0] == "taskkill.exe" and command[-1] == "/F"
                            and "/T" not in command for command in calls))
        self.assertTrue(all(1 <= command.count("/PID") <= 32 for command in calls))
        self.assertEqual(sum(c.count("/PID") for c in calls), 337)
        self.assertTrue(all("/FI" in c and c[c.index("/FI") + 1] ==
                            "IMAGENAME eq ts4_x64_fpb.exe" for c in calls))
        self.assertEqual(control.status(self.root)["reason"], "SPAWN_STORM")

    def test_batch_partial_command_failure_not_claimed_as_zero(self):
        control.request_stop(self.root, "SPAWN_STORM")
        inventory = {n: "TS4_x64.exe" for n in range(100, 133)}
        from types import SimpleNamespace
        with patch.object(quiesce, "_inventory", side_effect=[
            inventory, inventory, inventory, inventory, inventory, inventory, inventory
        ]), patch.object(quiesce.subprocess, "run", return_value=SimpleNamespace(
            returncode=1, stdout="", stderr="access denied"
        )), patch.object(quiesce.time, "sleep"):
            result = quiesce.quiesce(self.root, execute=True)
        self.assertEqual(result["state"], "STORM_QUIESCE_PARTIAL_REMAINING")
        self.assertEqual(result["after_count"], 33)
        self.assertEqual(control.status(self.root)["reason"], "SPAWN_STORM")

    def test_batch_rejects_invalid_pid_or_unbounded_argv(self):
        for targets in ([], [0], [1, "2"], list(range(1, 34))):
            with self.subTest(targets=targets):
                with self.assertRaisesRegex(quiesce.StormQuiesceError, "INVALID_STORM"):
                    quiesce._terminate_batch("ts4_x64.exe", targets)


    def test_batch_filters_mixed_sims_images_before_pid_selection(self):
        control.request_stop(self.root, "SPAWN_STORM")
        inventory = {100: "TS4_x64.exe", 101: "TS4_x64_fpb.exe",
                     102: "TS4_x64.exe", 103: "TS4_x64_fpb.exe"}
        from types import SimpleNamespace
        commands = []
        def fake_run(command, **_kwargs):
            commands.append(command)
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        with patch.object(quiesce, "_inventory", side_effect=[inventory, {}]):
            with patch.object(quiesce.subprocess, "run", side_effect=fake_run):
                result = quiesce.quiesce(self.root, execute=True)
        self.assertEqual(result["state"], "STORM_PROCESSES_QUIESCED")
        self.assertEqual(len(commands), 2)
        self.assertEqual({command[2] for command in commands},
                         {"IMAGENAME eq ts4_x64.exe", "IMAGENAME eq ts4_x64_fpb.exe"})
        for command in commands:
            self.assertNotIn("/T", command)
            self.assertEqual(command.count("/PID"), 2)

    def test_batch_does_not_admit_arbitrary_windows_image(self):
        with self.assertRaisesRegex(quiesce.StormQuiesceError, "INVALID_STORM"):
            quiesce._terminate_batch("explorer.exe", [100])


    def test_global_quiesce_budget_expires_without_abandoning_cleanup_receipt(self):
        control.request_stop(self.root, "SPAWN_STORM")
        running = {pid: "TS4_x64.exe" for pid in range(100, 133)}
        with patch.object(quiesce, "_inventory", side_effect=[running, running]):
            with patch.object(quiesce.time, "monotonic", side_effect=[0.0, 0.0, 121.0]):
                with patch.object(quiesce.subprocess, "run") as spawned:
                    with patch.object(quiesce.time, "sleep"):
                        report = quiesce.quiesce(self.root, execute=True)
        spawned.assert_not_called()
        self.assertEqual(report["state"], "STORM_QUIESCE_BUDGET_EXCEEDED")
        self.assertTrue(report["quiesce_budget_exceeded"])
        self.assertEqual(report["after_count"], 33)
        self.assertEqual(control.status(self.root)["reason"], "SPAWN_STORM")
        self.assertTrue(Path(report["receipt"]).is_file())


if __name__ == "__main__":
    unittest.main()
