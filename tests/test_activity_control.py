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

    def test_release_requires_both_operator_and_independent_process_proof(self):
        control.request_stop(self.root)
        for op, absence in ((False, True), (True, False), (False, False)):
            with self.assertRaises(control.ActivityStopped):
                control.reset_after_review(self.root, operator_confirmed=op, inventory=(lambda absence=absence: () if absence else (123,)))
        with self.assertRaisesRegex(control.ActivityStopped, "INVENTORY_UNAVAILABLE"):
            control.reset_after_review(
                self.root, operator_confirmed=True,
                inventory=lambda: (_ for _ in ()).throw(ValueError("broken")),
            )
        self.assertEqual(control.status(self.root)["state"], "STOPPED")
        self.assertEqual(control.reset_after_review(self.root, operator_confirmed=True, inventory=lambda: ())["state"], "RUN_PERMITTED")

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


if __name__ == "__main__":
    unittest.main()
