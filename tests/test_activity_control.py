"""P94 preservation controls: no game effects, durable stop and fail-closed reset."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import activity_control as control


class ActivityControlTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_normal_absent_marker_permits_then_storm_latches(self):
        control.require_permit(self.root)
        self.assertEqual(control.request_stop(self.root, "SPAWN_STORM")["reason"], "SPAWN_STORM")
        with self.assertRaisesRegex(control.ActivityStopped, "AUTOMATION_STOP_LATCH_ACTIVE"):
            control.require_permit(self.root)
        self.assertEqual(control.request_stop(self.root)["reason"], "SPAWN_STORM")

    def test_bad_or_symlink_marker_fails_closed(self):
        path = control.marker_path(self.root)
        path.parent.mkdir(parents=True)
        path.write_text("INVALID", encoding="utf-8")
        self.assertEqual(control.status(self.root)["reason"], "STOP_MARKER_UNREADABLE")
        with self.assertRaises(control.ActivityStopped):
            control.reset_after_review(self.root, operator_confirmed=True, inventory=lambda: ())
        path.unlink()
        try:
            path.symlink_to(self.root / "other")
        except (OSError, NotImplementedError):
            return
        self.assertEqual(control.status(self.root)["reason"], "STOP_MARKER_SYMLINK")

    def test_rearm_requires_confirmation_and_stable_process_not_game_quit(self):
        control.request_stop(self.root)
        game = (123, "creation-ticks", "ts4_x64.exe")
        with self.assertRaisesRegex(control.ActivityStopped, "OPERATOR_CONFIRMATION"):
            control.reset_after_review(
                self.root, operator_confirmed=False,
                inventory=lambda: (game,), pause=lambda _: None,
            )
        unstable = iter(((game,), ((124, "new-ticks", "ts4_x64.exe"),)))
        with self.assertRaisesRegex(control.ActivityStopped, "STABLE_ZERO_OR_ONE"):
            control.reset_after_review(
                self.root, operator_confirmed=True,
                inventory=lambda: next(unstable), pause=lambda _: None,
            )
        with self.assertRaisesRegex(control.ActivityStopped, "INVENTORY_UNAVAILABLE"):
            control.reset_after_review(
                self.root, operator_confirmed=True,
                inventory=lambda: (_ for _ in ()).throw(ValueError("broken")),
                pause=lambda _: None,
            )
        self.assertEqual(control.status(self.root)["state"], "STOPPED")
        # A stable running game is allowed. Reset cannot and need not close it.
        self.assertEqual(
            control.reset_after_review(
                self.root, operator_confirmed=True,
                inventory=lambda: (game,), pause=lambda _: None,
            )["state"],
            "RUN_PERMITTED",
        )

    def test_rearm_requires_no_spawn_storm_but_no_linux_dependency(self):
        control.request_stop(self.root)
        with self.assertRaisesRegex(control.ActivityStopped, "STABLE_ZERO_OR_ONE"):
            control.reset_after_review(
                self.root, operator_confirmed=True,
                inventory=lambda: (11, 22), pause=lambda _: None,
            )
        self.assertEqual(control.status(self.root)["state"], "STOPPED")
        self.assertEqual(
            control.reset_after_review(
                self.root, operator_confirmed=True,
                inventory=lambda: (), pause=lambda _: None,
            )["state"],
            "RUN_PERMITTED",
        )

    def test_environment_stop_blocks_without_game_process_effect(self):
        with patch.dict("os.environ", {"BETTERINSTINCTS_STOP": "1"}):
            with self.assertRaises(control.ActivityStopped):
                control.require_permit(self.root)
        self.assertFalse(control.marker_path(self.root).exists())

    def test_emergency_stop_has_python_and_windows_fallback_without_game_kill(self):
        repository = Path(__file__).resolve().parents[1]
        cmd = (repository / "Stop-BetterInstincts-Automation.cmd").read_text(encoding="utf-8")
        ps = (repository / "Stop-BetterInstincts-Automation.ps1").read_text(encoding="utf-8")
        self.assertIn("scripts.activity_control stop", cmd)
        self.assertIn("Stop-BetterInstincts-Automation.ps1", cmd)
        self.assertIn("activity-stop.v1.json", ps)
        self.assertIn("FileMode]::CreateNew", ps)
        for code in (cmd, ps):
            for dangerous in ("taskkill", "Stop-Process", "TerminateProcess", "WM_CLOSE", "Remove-Item"):
                self.assertNotIn(dangerous.casefold(), code.casefold())

    def test_cli_stop_latches_and_no_implicit_rearm(self):
        self.assertEqual(control.main(["stop", "--checkout", str(self.root)]), 0)
        self.assertEqual(control.main(["status", "--checkout", str(self.root)]), 2)
        self.assertEqual(json.loads(control.marker_path(self.root).read_text())["requested_scope"], "ALL_COOPERATING_AUTOMATION")

    def test_cli_rearm_uses_operator_confirmed_flag_not_tty_phrase(self):
        control.request_stop(self.root)
        self.assertEqual(control.main(["reset", "--checkout", str(self.root)]), 2)
        with patch("builtins.input", side_effect=AssertionError("tty phrase must not be required")):
            with patch.object(
                control, "reset_after_review",
                return_value={"state": "RUN_PERMITTED", "reason": None},
            ) as reset:
                with patch.object(control.sys, "platform", "win32"):
                    code = control.main(
                        ["reset", "--operator-confirmed", "--checkout", str(self.root)],
                    )
        self.assertEqual(code, 0)
        reset.assert_called_once_with(self.root, operator_confirmed=True)


    def test_cli_standing_rearm_observes_real_two_sample_inventory_without_tty(self):
        from scripts import smart_start
        control.request_stop(self.root, "SPAWN_STORM")
        game = (123, "creation-ticks", "ts4_x64.exe")
        with patch.object(control.sys, "platform", "win32"):
            with patch("builtins.input", side_effect=AssertionError("no typed prompt")):
                with patch.object(control.sys, "stdin", object()):
                    with patch.object(smart_start, "read_game_processes", side_effect=[(game,), (game,)]) as inventory:
                        result = control.main(["reset", "--operator-confirmed", "--checkout", str(self.root)])
        self.assertEqual(result, 0)
        self.assertEqual(inventory.call_count, 2)
        self.assertEqual(control.status(self.root)["state"], "RUN_PERMITTED")
        # A fresh storm is NOT a license for recursively replaying the launch.
        control.request_stop(self.root, "SPAWN_STORM")
        with patch.object(control.sys, "platform", "win32"):
            with patch.object(smart_start, "read_game_processes", side_effect=[(game, (124, "other", "ts4_x64_fpb.exe")), (game, (124, "other", "ts4_x64_fpb.exe"))]):
                self.assertEqual(control.main(["reset", "--operator-confirmed", "--checkout", str(self.root)]), 2)
        self.assertEqual(control.status(self.root)["state"], "STOPPED")


if __name__ == "__main__":
    unittest.main()
