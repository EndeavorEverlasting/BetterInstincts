"""A supervised production agent is distinct from the historical dev cert."""

from contextlib import nullcontext, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from types import SimpleNamespace
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from betterinstincts.first_run import FirstRunError
from scripts import production_hour_certification as hour
from scripts.smart_start import GameProcess
from scripts.windows_agent_job import AgentRun
from tests.test_production_lifecycle import sample


class ProductionHourCertificationTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve() / "betterinstincts"
        self.root.mkdir()
        (self.root / ".git").write_text("gitdir: ../gitdir\n", encoding="utf-8")
        for name in ("docs/AGENT_OPERATING_RULES.md",
                     "plans/active/BI-002.execution.v1.json"):
            f = self.root / name
            f.parent.mkdir(parents=True, exist_ok=True)
            f.touch()
        task = self.root / "docs/PRODUCTION_HOUR_CERTIFICATION.md"
        task.write_text(
            "PRODUCTION most-recently-played save; Save As NEW then shutdown. "
            "No newest-to-oldest fallthrough.\n", encoding="utf-8")
        # Offline dispatch fixtures replace the real Windows runtime watcher.
        # Dedicated storm watchdog tests exercise its actual admission logic.
        watchdog = patch.object(
            hour, "StormWatchdog",
            return_value=nullcontext(SimpleNamespace(state="TEST_WATCHDOG", events=[], note_owned_launch=lambda: None)),
        )
        watchdog.start()
        self.addCleanup(watchdog.stop)

    def test_runtime_proof_scope_is_capability_specific_not_linux_veto(self):
        contract = json.loads((
            Path(__file__).resolve().parents[1]
            / "contracts/production-certification-lifecycle.v1.json"
        ).read_text(encoding="utf-8"))
        runtime = contract["runtime_evidence"]
        self.assertFalse(runtime["linux_prerequisite_for_windows_game_proof"])
        self.assertEqual(
            runtime["windows_host_game_test"],
            "REQUIRED_FOR_WINDOWS_GAME_LAUNCH_EFFECT_CLAIM",
        )
        self.assertIn("ONE_BOUNDED_NATIVE_START", runtime["live_cert_dispatch"])
        self.assertIn("NOT_ALL_OPERATING_SYSTEMS", runtime["portability_principle"])
        self.assertEqual(
            contract["merge_eligibility"]["host_proof"],
            "FRESH_SAME_REVISION_EFFECT_AND_CONTROL",
        )

    def test_process_snapshot_and_production_objective_without_side_effects(self):
        process = GameProcess(6124, "638987600000000000",
                              "c:\\sims\\game\\bin\\ts4_x64.exe")
        with patch.object(hour, "read_game_processes", return_value=(process,)):
            task = hour.build_handoff(self.root, run_id="a" * 32)
        self.assertIn("UNIQUE_GAME_PROCESS_OBSERVED", task)
        self.assertIn('"pid": 6124', task)
        self.assertIn('"creation_ticks": "638987600000000000"', task)
        self.assertIn("Agent wall-clock limit: 3600", task)
        self.assertIn("attention floor: 1800", task)
        self.assertIn("NOT THE OLDEST-LAB", task)
        self.assertIn("Save As NEW then shutdown", task)
        self.assertIn("a" * 32 + ".json", task)
        self.assertFalse((self.root / "dist").exists())

    def test_empty_inventory_not_a_live_claim(self):
        with patch.object(hour, "read_game_processes", return_value=()):
            task = hour.build_handoff(self.root)
        self.assertIn("NO_GAME_PROCESS_OBSERVED", task)
        self.assertIn("DRY_INSPECTION_ONLY", task)

    def test_missing_host_inventory_holds(self):
        with patch.object(hour, "read_game_processes",
                          side_effect=FirstRunError("TASKLIST_UNAVAILABLE")):
            task = hour.build_handoff(self.root)
        self.assertIn("PROCESS_INVENTORY_UNAVAILABLE", task)

    def test_ambiguous_process_identity_holds(self):
        processes = (
            GameProcess(1, "1", "c:\\sims\\ts4_x64.exe"),
            GameProcess(2, "2", "c:\\sims\\ts4_x64.exe"),
        )
        with patch.object(hour, "read_game_processes", return_value=processes):
            task = hour.build_handoff(self.root)
        self.assertIn("HOLD_MULTIPLE_GAME_PROCESSES", task)

    def test_agent_budget_and_unique_private_reconciliation(self):
        installed = self.root.parent / "codex.cmd"
        fake_id = type("FakeUUID", (), {"hex": "f" * 32})()
        with (
            patch.object(hour.sys, "platform", "win32"),
            patch.object(hour, "_ensure_production_profile", return_value={"launch": {"mode": "production"}}),
            patch.object(hour, "installed_codex", return_value=installed),
            patch.object(hour, "checkout_dispatch", return_value=nullcontext()) as lock,
            patch.object(hour, "_prepare_game_outside_agent_job", return_value={"pid": 123, "creation_ticks": "t"}),
            patch.object(hour, "uuid4", return_value=fake_id),
            patch.object(hour, "build_handoff", return_value="production one-hour"),
            patch.object(hour, "_reconcile_shutdown",
                         return_value={"game_process_exited": True,
                                       "independent_new_save_proven": True}) as shutdown,
            patch.object(hour, "read_receipt", return_value=sample()) as read,
            patch.object(hour, "run_agent_job",
                         return_value=AgentRun(0, False, True)) as run,
        ):
            self.assertEqual(hour.dispatch(self.root), 0)
        lock.assert_called_once_with(self.root)
        run.assert_called_once_with(
            installed, self.root, b"production one-hour", 3600,
        )
        expected = self.root / "dist/game-host/production-hour" / ("f" * 32 + ".json")
        shutdown.assert_called_once_with(expected, "f" * 32)
        read.assert_called_once_with(expected)

    def test_existing_game_is_adopted_before_agent_job_start(self):
        process = GameProcess(123, "638987600000000000",
                              "c:\\sims\\game\\bin\\ts4_x64.exe")
        with (
            patch.object(hour, "read_game_processes", return_value=(process,)),
            patch.object(hour.subprocess, "run") as starter,
        ):
            identity = hour._prepare_game_outside_agent_job(self.root)
        self.assertEqual(identity["pid"], 123)
        starter.assert_not_called()

    def test_ambiguous_game_processes_cannot_start_agent(self):
        first = GameProcess(123, "one", "c:\\sims\\ts4_x64.exe")
        second = GameProcess(124, "two", "c:\\sims\\ts4_x64.exe")
        with patch.object(hour, "read_game_processes",
                          return_value=(first, second)):
            with self.assertRaisesRegex(hour.HandoffError, "AMBIGUOUS_SIMS_PROCESSES"):
                hour._prepare_game_outside_agent_job(self.root)

    def test_transient_single_game_process_latches_instead_of_adopting(self):
        first = GameProcess(321, "638987600000000000",
                            "c:\\sims\\game\\bin\\ts4_x64.exe")
        second = GameProcess(322, "638987600000000001",
                             "c:\\sims\\game\\bin\\ts4_x64.exe")
        with (
            patch.object(hour, "read_game_processes",
                         side_effect=[(first,), (second,)]),
            patch.object(hour.time, "sleep") as wait,
            patch.object(hour.subprocess, "run") as launcher,
        ):
            with self.assertRaisesRegex(hour.HandoffError, "UNSTABLE_STOP_LATCHED"):
                hour._prepare_game_outside_agent_job(self.root)
        wait.assert_called_once()
        launcher.assert_not_called()
        from scripts.activity_control import status
        self.assertEqual(status(self.root)["reason"], "SPAWN_STORM")

    def test_clean_windows_production_launch_once_and_observe_stability(self):
        process = GameProcess(321, "638987600000000000",
                              "c:\\sims\\game\\bin\\ts4_x64.exe")
        with (
            patch.object(hour, "read_game_processes",
                         side_effect=[(), (process,), (process,), (process,)]),
            patch.object(hour.time, "sleep") as sleeper,
            patch.object(hour.subprocess, "run",
                         return_value=subprocess.CompletedProcess(
                             ["play"], 0, stdout='{"status":"ok"}', stderr="")) as launch,
        ):
            owned_dispatch = __import__("unittest.mock", fromlist=["Mock"]).Mock()
            result = hour._prepare_game_outside_agent_job(
                self.root, on_native_dispatch=owned_dispatch)
        self.assertEqual(result["pid"], 321)
        owned_dispatch.assert_called_once_with()
        launch.assert_called_once()
        args = launch.call_args.args[0]
        self.assertIn("--native-start", args)
        self.assertIn("--profile-launch", args)
        self.assertEqual(sleeper.call_count, 2)

    def test_clean_prelaunch_failure_does_not_poison_subsequent_host_attempt(self):
        # No Sims was spawned. A missing/invalid executable or setup defect
        # is not evidence of a process storm.
        with (
            patch.object(hour, "read_game_processes", return_value=()),
            patch.object(hour.time, "sleep") as wait,
            patch.object(hour.subprocess, "run",
                         return_value=subprocess.CompletedProcess(
                             ["play"], 2, stdout='{"status":"blocked"}', stderr="")) as launch,
        ):
            with self.assertRaisesRegex(hour.HandoffError, "NO_RUNNING_GAME"):
                hour._prepare_game_outside_agent_job(self.root)
        launch.assert_called_once()
        wait.assert_called_once()
        from scripts.activity_control import status
        self.assertEqual(status(self.root)["state"], "RUN_PERMITTED")

    def test_launch_error_latches_stop_with_no_blind_retry(self):
        with (
            patch.object(hour, "read_game_processes", return_value=()),
            patch.object(hour.subprocess, "run",
                         side_effect=subprocess.TimeoutExpired(["play"], 180)) as launch,
        ):
            with self.assertRaisesRegex(hour.HandoffError, "STOP_LATCHED"):
                hour._prepare_game_outside_agent_job(self.root)
            with self.assertRaisesRegex(ValueError, "AUTOMATION_STOP_LATCH_ACTIVE"):
                hour._prepare_game_outside_agent_job(self.root)
        launch.assert_called_once()

    def test_live_host_inventory_failure_after_dispatch_latches_stop(self):
        with (
            patch.object(hour, "read_game_processes",
                         side_effect=[(), FirstRunError("TASKLIST_UNAVAILABLE")]),
            patch.object(hour.subprocess, "run",
                         return_value=subprocess.CompletedProcess(
                             ["play"], 0, stdout='{"status":"ok"}', stderr="")) as launch,
        ):
            with self.assertRaisesRegex(hour.HandoffError, "STOP_LATCHED"):
                hour._prepare_game_outside_agent_job(self.root)
        launch.assert_called_once()

    def test_ambiguous_existing_sims_latches_stop_no_agent(self):
        process = GameProcess(321, "638987600000000000",
                              "c:\\sims\\game\\bin\\ts4_x64.exe")
        with patch.object(hour, "read_game_processes", return_value=(process, process)):
            with self.assertRaisesRegex(hour.HandoffError, "STOP_LATCHED"):
                hour._prepare_game_outside_agent_job(self.root)
        from scripts.activity_control import status
        self.assertEqual(status(self.root)["reason"], "SPAWN_STORM")

    def test_game_exit_without_independent_new_save_does_not_pass(self):
        with (
            patch.object(hour.sys, "platform", "win32"),
            patch.object(hour, "_ensure_production_profile", return_value={"launch": {"mode": "production"}}),
            patch.object(hour, "installed_codex", return_value=self.root.parent / "codex.cmd"),
            patch.object(hour, "checkout_dispatch", return_value=nullcontext()),
            patch.object(hour, "_prepare_game_outside_agent_job",
                         return_value={"pid": 123, "creation_ticks": "t"}),
            patch.object(hour, "build_handoff", return_value="production one-hour"),
            patch.object(hour, "_reconcile_shutdown",
                         return_value={"game_process_exited": True,
                                       "independent_new_save_proven": False}),
            patch.object(hour, "read_receipt", return_value=sample()),
            patch.object(hour, "run_agent_job",
                         return_value=AgentRun(0, False, True)),
        ):
            self.assertEqual(hour.dispatch(self.root), 2)

    def test_agent_timeout_is_not_reported_as_success(self):
        fake_id = type("FakeUUID", (), {"hex": "f" * 32})()
        with (
            patch.object(hour.sys, "platform", "win32"),
            patch.object(hour, "_ensure_production_profile", return_value={"launch": {"mode": "production"}}),
            patch.object(hour, "installed_codex", return_value=self.root.parent / "codex.cmd"),
            patch.object(hour, "checkout_dispatch", return_value=nullcontext()),
            patch.object(hour, "_prepare_game_outside_agent_job", return_value={"pid": 123, "creation_ticks": "t"}),
            patch.object(hour, "uuid4", return_value=fake_id),
            patch.object(hour, "build_handoff", return_value="production one-hour"),
            patch.object(hour, "_reconcile_shutdown",
                         return_value={"game_process_exited": True,
                                       "independent_new_save_proven": True}),
            patch.object(hour, "read_receipt", return_value=sample()),
            patch.object(hour, "run_agent_job",
                         return_value=AgentRun(124, True, True)),
        ):
            self.assertEqual(hour.dispatch(self.root), 124)

    def test_zero_attention_floor_cannot_pass_even_if_game_closed(self):
        record = sample(focus_ms=1000)
        with (
            patch.object(hour.sys, "platform", "win32"),
            patch.object(hour, "_ensure_production_profile", return_value={"launch": {"mode": "production"}}),
            patch.object(hour, "installed_codex", return_value=self.root.parent / "codex.cmd"),
            patch.object(hour, "checkout_dispatch", return_value=nullcontext()),
            patch.object(hour, "_prepare_game_outside_agent_job", return_value={"pid": 123, "creation_ticks": "t"}),
            patch.object(hour, "build_handoff", return_value="production one-hour"),
            patch.object(hour, "_reconcile_shutdown",
                         return_value={"game_process_exited": True,
                                       "independent_new_save_proven": True}),
            patch.object(hour, "read_receipt", return_value=record),
            patch.object(hour, "run_agent_job",
                         return_value=AgentRun(0, False, True)),
        ):
            self.assertEqual(hour.dispatch(self.root), 2)

    def test_non_windows_refused_before_lookup(self):
        with (patch.object(hour.sys, "platform", "linux"),
              patch.object(hour, "installed_codex") as lookup):
            with self.assertRaisesRegex(hour.HandoffError, "Windows Sims host"):
                hour.dispatch(self.root)
        lookup.assert_not_called()

    def test_dev_profile_refuses_agent_dispatch_without_mutating_settings(self):
        with (
            patch.object(hour.sys, "platform", "win32"),
            patch.object(hour, "view",
                         return_value={"launch": {"mode": "dev"}}),
            patch.object(hour, "installed_codex") as lookup,
        ):
            with self.assertRaisesRegex(hour.HandoffError,
                                        "ACTIVE_PROFILE_IS_NOT_PRODUCTION"):
                hour.dispatch(self.root)
        lookup.assert_not_called()

    def test_invalid_checkout_refused(self):
        invalid = self.root.parent / "invalid"
        invalid.mkdir()
        with (patch.object(hour.sys, "platform", "win32"),
              patch.object(hour, "installed_codex") as lookup):
            with self.assertRaises(hour.HandoffError):
                hour.dispatch(invalid)
        lookup.assert_not_called()

    def test_print_handoff_never_dispatches_agent(self):
        output = StringIO()
        with (
            patch.object(hour.sys, "argv", [
                "hour", "--checkout", str(self.root), "--print-handoff"]),
            patch.object(hour, "read_game_processes", return_value=()),
            patch.object(hour, "dispatch") as dispatch,
            redirect_stdout(output),
        ):
            self.assertEqual(hour.main(), 0)
        self.assertIn("DRY_INSPECTION_ONLY", output.getvalue())
        dispatch.assert_not_called()


    def test_watchdog_wraps_launch_agent_and_shutdown_without_new_operator_gate(self):
        from scripts import activity_control
        calls = []
        class Watch:
            state = "WATCHING_OWNED_LAUNCH"
            events = []
            def note_owned_launch(self):
                calls.append("OWNED_LAUNCH_ADMITTED")
            def __enter__(self):
                calls.append("WATCH_START")
                return self
            def __exit__(self, *_args):
                calls.append("WATCH_END")

        with (
            patch.object(hour.sys, "platform", "win32"),
            patch.object(hour, "evidence_checkout", return_value=self.root),
            patch.object(hour, "_ensure_production_profile", return_value={"launch": {"mode": "production"}}),
            patch.object(hour, "installed_codex", return_value=self.root / "codex.cmd"),
            patch.object(hour, "checkout_dispatch", return_value=nullcontext()),
            patch.object(hour, "StormWatchdog", side_effect=lambda root, **kwargs: Watch()),
            patch.object(hour, "_prepare_game_outside_agent_job",
                         side_effect=lambda root, **kwargs: calls.append("GAME_PREPARED")),
            patch.object(hour, "build_handoff", return_value="bounded production test"),
            patch.object(hour, "run_agent_job",
                         side_effect=lambda *args: (calls.append("AGENT_RUNNING") or AgentRun(0, False, True))),
            patch.object(hour, "_reconcile_shutdown",
                         side_effect=lambda *args: (calls.append("SHUTDOWN_CHECKED") or
                                                    {"game_process_exited": False, "independent_new_save_proven": False})),
        ):
            self.assertEqual(hour.dispatch(self.root), 2)
        self.assertEqual(calls, [
            "WATCH_START", "GAME_PREPARED", "AGENT_RUNNING", "SHUTDOWN_CHECKED", "WATCH_END"
        ])
        self.assertEqual(activity_control.status(self.root)["state"], "RUN_PERMITTED")

    def test_runtime_storm_stop_skips_any_poststorm_game_exit_attempt(self):
        from scripts import activity_control
        def latch_in_job(*_args):
            activity_control.request_stop(self.root, "SPAWN_STORM")
            return AgentRun(125, False, True)
        with (
            patch.object(hour.sys, "platform", "win32"),
            patch.object(hour, "evidence_checkout", return_value=self.root),
            patch.object(hour, "_ensure_production_profile", return_value={"launch": {"mode": "production"}}),
            patch.object(hour, "installed_codex", return_value=self.root / "codex.cmd"),
            patch.object(hour, "checkout_dispatch", return_value=nullcontext()),
            patch.object(hour, "_prepare_game_outside_agent_job", return_value={}),
            patch.object(hour, "build_handoff", return_value="bounded production test"),
            patch.object(hour, "run_agent_job", side_effect=latch_in_job),
            patch.object(hour, "_reconcile_shutdown") as unsafe_exit,
        ):
            self.assertEqual(hour.dispatch(self.root), 125)
        unsafe_exit.assert_not_called()
        self.assertEqual(activity_control.status(self.root)["reason"], "SPAWN_STORM")


if __name__ == "__main__":
    unittest.main()
