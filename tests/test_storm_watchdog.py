"""P94 rapid detection and response tests; no Sims or Windows effects execute."""
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from betterinstincts.first_run import FirstRunError
from scripts import activity_control
from scripts import storm_watchdog as watch


def processes(count, start=100):
    return {pid: "TS4_x64_fpb.exe" for pid in range(start, start + count)}


class StormWatchdogTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        system = patch.object(watch.sys, "platform", "win32")
        system.start()
        self.addCleanup(system.stop)

    def test_clean_and_single_game_never_trigger_stop(self):
        reader = Mock(side_effect=[{}, {}, processes(1), processes(1), {}])
        cleaner = Mock()
        guard = watch.StormWatchdog(self.root, inventory=reader, quiesce=cleaner)
        guard.arm()
        self.assertTrue(guard.auto_quiesce)
        for _ in range(4):
            guard.sample_once()
        self.assertEqual(activity_control.status(self.root)["state"], "RUN_PERMITTED")
        self.assertFalse(guard.quiesce_attempted)
        cleaner.assert_not_called()
        self.assertEqual(guard.events, [])

    def test_2_3_4_4_detect_stop_and_automatic_owned_cleanup_once(self):
        reader = Mock(side_effect=[
            {}, processes(2), processes(3), processes(4), processes(4), processes(100)
        ])
        cleaner = Mock(return_value={
            "state": "STORM_PROCESSES_QUIESCED", "after_count": 0
        })
        guard = watch.StormWatchdog(self.root, inventory=reader, quiesce=cleaner)
        guard.arm()
        guard.note_owned_launch()
        self.assertEqual(guard.sample_once(), "WATCHDOG_SUSPECT_STOPPED")
        self.assertEqual(activity_control.status(self.root)["reason"], "SPAWN_STORM")
        cleaner.assert_not_called()
        guard.sample_once()
        cleaner.assert_not_called()
        self.assertEqual(guard.sample_once(), "WATCHDOG_STORM_QUIESCED")
        self.assertEqual(guard.sample_once(), "WATCHDOG_STORM_QUIESCED")
        cleaner.assert_called_once_with(self.root, execute=True)
        self.assertTrue(guard.terminal)
        self.assertEqual(activity_control.status(self.root)["reason"], "SPAWN_STORM")
        self.assertTrue(list((self.root / watch.RECEIPT_DIR).glob("watch-*.json")))
        self.assertTrue(any(e["state"] == "WATCHDOG_SEVERE_CONFIRMED" for e in guard.events))

    def test_33_100_337_all_trigger_once_without_real_kills(self):
        for count in (33, 100, 337):
            with self.subTest(count=count):
                with tempfile.TemporaryDirectory() as directory:
                    root = Path(directory)
                    cleaner = Mock(return_value={
                        "state": "STORM_PROCESSES_QUIESCED", "after_count": 0
                    })
                    guard = watch.StormWatchdog(root, inventory=Mock(
                        side_effect=[{}, processes(count), processes(count)]
                    ), quiesce=cleaner)
                    guard.arm()
                    guard.note_owned_launch()
                    self.assertEqual(guard.sample_once(), "WATCHDOG_STORM_QUIESCED")
                    cleaner.assert_called_once_with(root, execute=True)
                    self.assertEqual(activity_control.status(root)["reason"], "SPAWN_STORM")

    def test_preexisting_game_stop_but_do_not_kill_player_session(self):
        reader = Mock(side_effect=[processes(1), processes(4), processes(4)])
        cleaner = Mock()
        guard = watch.StormWatchdog(self.root, inventory=reader, quiesce=cleaner)
        guard.arm()
        self.assertFalse(guard.auto_quiesce)
        self.assertEqual(guard.sample_once(), "WATCHDOG_EXISTING_GAME_PROTECTED_NO_AUTO_KILL")
        cleaner.assert_not_called()
        self.assertEqual(activity_control.status(self.root)["reason"], "SPAWN_STORM")

    def test_initial_multiple_games_refuse_before_dispatch(self):
        guard = watch.StormWatchdog(self.root, inventory=lambda: processes(3))
        with self.assertRaisesRegex(watch.StormWatchdogError, "PREEXISTING_MULTIPLE"):
            guard.arm()
        self.assertEqual(activity_control.status(self.root)["reason"], "SPAWN_STORM")

    def test_4_then_2_is_not_confirmation_for_auto_cleanup(self):
        reader = Mock(side_effect=[{}, processes(4), processes(2)])
        cleaner = Mock()
        guard = watch.StormWatchdog(self.root, inventory=reader, quiesce=cleaner)
        guard.arm()
        self.assertEqual(guard.sample_once(), "WATCHDOG_SEVERE_NOT_CONFIRMED_STOPPED")
        cleaner.assert_not_called()
        self.assertEqual(activity_control.status(self.root)["reason"], "SPAWN_STORM")

    def test_initial_or_runtime_sensor_failure_stops_without_kill(self):
        cleaner = Mock()
        failed = watch.StormWatchdog(self.root, inventory=Mock(
            side_effect=FirstRunError("TASKLIST_TIMEOUT")
        ), quiesce=cleaner)
        with self.assertRaisesRegex(watch.StormWatchdogError, "INITIAL_INVENTORY"):
            failed.arm()
        self.assertEqual(
            activity_control.status(self.root)["reason"], "PROCESS_INVENTORY_UNTRUSTWORTHY"
        )
        cleaner.assert_not_called()
        with tempfile.TemporaryDirectory() as other:
            root = Path(other)
            guard = watch.StormWatchdog(root, inventory=Mock(
                side_effect=[{}, FirstRunError("TASKLIST_TIMEOUT")]
            ), quiesce=cleaner)
            guard.arm()
            self.assertEqual(guard.sample_once(), "WATCHDOG_INVENTORY_UNTRUSTWORTHY_STOPPED")
            self.assertEqual(activity_control.status(root)["reason"], "PROCESS_INVENTORY_UNTRUSTWORTHY")
        cleaner.assert_not_called()

    def test_existing_operator_stop_never_rewritten_as_storm(self):
        guard = watch.StormWatchdog(self.root, inventory=Mock(
            side_effect=[{}, processes(337), processes(337)]
        ), quiesce=Mock())
        guard.arm()
        activity_control.request_stop(self.root, "OPERATOR_REQUEST")
        self.assertEqual(guard.sample_once(), "WATCHDOG_EXTERNAL_STOP")
        self.assertEqual(activity_control.status(self.root)["reason"], "OPERATOR_REQUEST")
        self.assertFalse(guard.quiesce_attempted)

    def test_pid_churn_single_process_fails_closed(self):
        guard = watch.StormWatchdog(self.root, inventory=Mock(
            side_effect=[{}, processes(1, 100), processes(1, 101)]
        ), quiesce=Mock())
        guard.arm()
        guard.sample_once()
        self.assertEqual(guard.sample_once(), "WATCHDOG_GAME_PID_CHANGED_STOPPED")
        self.assertEqual(activity_control.status(self.root)["reason"], "SPAWN_STORM")

    def test_quiesce_exception_is_one_shot_and_not_false_green(self):
        cleaner = Mock(side_effect=RuntimeError("quiesce failed"))
        guard = watch.StormWatchdog(self.root, inventory=Mock(
            side_effect=[{}, processes(4), processes(4)]
        ), quiesce=cleaner)
        guard.arm()
        guard.note_owned_launch()
        self.assertEqual(guard.sample_once(), "WATCHDOG_STORM_QUIESCE_UNVERIFIED")
        self.assertEqual(guard.sample_once(), "WATCHDOG_STORM_QUIESCE_UNVERIFIED")
        cleaner.assert_called_once()
        self.assertEqual(activity_control.status(self.root)["reason"], "SPAWN_STORM")

    def test_fast_tasklist_has_two_second_probe_ceiling(self):
        simulated = SimpleNamespace(stdout='"TS4_x64.exe","113","Console","1","5 K"\n')
        with patch.object(watch.sys, "platform", "win32"), patch.object(
            watch.subprocess, "run", return_value=simulated
        ) as runner:
            self.assertEqual(watch.fast_sims_inventory(), {113: "TS4_x64.exe"})
        self.assertEqual(runner.call_args.kwargs["timeout"], 2.0)

    def test_limits_reject_unbounded_watchdog(self):
        for seconds in (0, 4201):
            with self.assertRaisesRegex(watch.StormWatchdogError, "BOUNDS_INVALID"):
                watch.StormWatchdog(self.root, max_seconds=seconds)
        for interval in (0.0, 3.0):
            with self.assertRaisesRegex(watch.StormWatchdogError, "BOUNDS_INVALID"):
                watch.StormWatchdog(self.root, interval=interval)


    def test_native_process_sensor_avoids_subprocess_for_337_images(self):
        images = processes(337)
        with patch.object(watch, "_native_sims_inventory", return_value=images) as native:
            with patch.object(watch.subprocess, "run") as child:
                self.assertEqual(watch.fast_sims_inventory(), images)
        native.assert_called_once_with()
        child.assert_not_called()

    def test_native_sensor_failure_falls_back_once_to_bounded_tasklist(self):
        simulated = SimpleNamespace(stdout='"TS4_x64.exe","113","Console","1","5 K"\n')
        with patch.object(watch, "_native_sims_inventory", side_effect=OSError("snapshot error")):
            with patch.object(watch.subprocess, "run", return_value=simulated) as child:
                self.assertEqual(watch.fast_sims_inventory(), {113: "TS4_x64.exe"})
        child.assert_called_once()
        self.assertEqual(child.call_args.kwargs["timeout"], 2.0)

    def test_win32_toolhelp_snapshot_filters_images_and_closes_handle(self):
        import ctypes
        class Call:
            def __init__(self, action):
                self.action = action
            def __call__(self, *args):
                return self.action(*args)

        class FakeKernel:
            def __init__(self, rows):
                self.rows = rows
                self.cursor = 0
                self.closed = []
                self.CreateToolhelp32Snapshot = Call(lambda *_: 123)
                self.Process32FirstW = Call(self.first)
                self.Process32NextW = Call(self.next)
                self.CloseHandle = Call(lambda handle: (self.closed.append(handle) or True))
            def _fill(self, p):
                row = p._obj
                row.th32ProcessID, row.szExeFile = self.rows[self.cursor]
            def first(self, _handle, p):
                self.cursor = 0
                self._fill(p)
                return True
            def next(self, _handle, p):
                self.cursor += 1
                if self.cursor >= len(self.rows):
                    return False
                self._fill(p)
                return True

        kernel = FakeKernel([
            (5, "explorer.exe"), (100, "TS4_x64.exe"),
            (101, "TS4_x64_fpb.exe"),
        ])
        with patch.object(ctypes, "WinDLL", create=True, return_value=kernel):
            with patch.object(ctypes, "get_last_error", create=True, return_value=18):
                self.assertEqual(watch._native_sims_inventory(), {
                    100: "ts4_x64.exe", 101: "ts4_x64_fpb.exe"
                })
        self.assertEqual(kernel.closed, [123])

        duplicate = FakeKernel([(100, "TS4_x64.exe"), (100, "TS4_x64_fpb.exe")])
        with patch.object(ctypes, "WinDLL", create=True, return_value=duplicate):
            with patch.object(ctypes, "get_last_error", create=True, return_value=18):
                with self.assertRaisesRegex(OSError, "UNTRUSTWORTHY"):
                    watch._native_sims_inventory()
        self.assertEqual(duplicate.closed, [123])


    def test_monitor_runtime_deadline_latches_stop_instead_of_silent_expiry(self):
        now = [0.0]
        watcher = watch.StormWatchdog(self.root, inventory=lambda: {},
                                      max_seconds=10, clock=lambda: now[0])
        watcher.arm()
        now[0] = 11.0
        watcher._run()
        self.assertTrue(watcher.terminal)
        self.assertEqual(watcher.state, "WATCHDOG_RUNTIME_DEADLINE_STOPPED")
        self.assertEqual(activity_control.status(self.root)["reason"], "AUTOMATION_FAILURE")
        self.assertTrue(any(e["state"] == "WATCHDOG_RUNTIME_DEADLINE_STOPPED"
                            for e in watcher.events))

    def test_non_daemon_containment_worker_is_joined_for_global_quiesce_budget(self):
        with patch.object(watch.threading, "Thread") as thread_factory:
            thread = thread_factory.return_value
            thread.is_alive.return_value = False
            with watch.StormWatchdog(self.root, inventory=lambda: {}) as observer:
                observer.quiesce_attempted = True
            self.assertFalse(thread_factory.call_args.kwargs["daemon"])
            thread.start.assert_called_once()
            thread.join.assert_called_once_with(
                timeout=watch.QUIESCE_BUDGET_SECONDS + 30.0
            )

    def test_full_agent_budget_includes_start_and_shutdown_guard_band(self):
        from scripts.production_hour_certification import AGENT_SECONDS
        self.assertGreaterEqual(watch.MAX_WATCH_SECONDS, AGENT_SECONDS + 480)


    def test_zero_baseline_without_owned_launch_never_kills_new_player_game(self):
        cleanup = Mock()
        watchdog = watch.StormWatchdog(self.root, inventory=Mock(
            side_effect=[{}, processes(4), processes(4)]
        ), quiesce=cleanup)
        watchdog.arm()
        self.assertTrue(watchdog.auto_quiesce)
        self.assertFalse(watchdog.owned_launch_dispatched)
        self.assertEqual(watchdog.sample_once(),
                         "WATCHDOG_UNOWNED_GAME_PROTECTED_NO_AUTO_KILL")
        cleanup.assert_not_called()
        self.assertEqual(activity_control.status(self.root)["reason"], "SPAWN_STORM")

    def test_owned_launch_token_requires_clean_zero_baseline_and_one_dispatch(self):
        guard = watch.StormWatchdog(self.root, inventory=lambda: {})
        guard.arm()
        guard.note_owned_launch()
        self.assertTrue(guard.owned_launch_dispatched)
        with self.assertRaisesRegex(watch.StormWatchdogError, "NOT_ADMITTED"):
            guard.note_owned_launch()
        with tempfile.TemporaryDirectory() as directory:
            game = watch.StormWatchdog(Path(directory), inventory=lambda: processes(1))
            game.arm()
            with self.assertRaisesRegex(watch.StormWatchdogError, "NOT_ADMITTED"):
                game.note_owned_launch()


if __name__ == "__main__":
    unittest.main()
