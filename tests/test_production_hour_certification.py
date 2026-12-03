"""Production-hour dispatch is distinct from the historical dev-cert route."""

from contextlib import nullcontext, redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from betterinstincts.first_run import FirstRunError
from scripts import production_hour_certification as hour
from scripts.smart_start import GameProcess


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
            "PRODUCTION latest save, 3600 verified active seconds, new Save As; "
            "never overwrite Slot_00000007.\n", encoding="utf-8",
        )

    def test_process_snapshot_and_production_objective_without_side_effects(self):
        process = GameProcess(6124, "638987600000000000",
                              "c:\\sims\\game\\bin\\ts4_x64.exe")
        with patch.object(hour, "read_game_processes", return_value=(process,)):
            task = hour.build_handoff(self.root)
        self.assertIn("UNIQUE_GAME_PROCESS_OBSERVED", task)
        self.assertIn('"pid": 6124', task)
        self.assertIn('"creation_ticks": "638987600000000000"', task)
        self.assertIn("3600 verified active seconds", task)
        self.assertIn("NOT THE OLDEST-LAB", task)
        self.assertIn("new Save As", task)
        self.assertFalse((self.root / "dist").exists())

    def test_empty_inventory_does_not_pretend_game_is_running(self):
        with patch.object(hour, "read_game_processes", return_value=()):
            task = hour.build_handoff(self.root)
        self.assertIn("NO_GAME_PROCESS_OBSERVED", task)
        self.assertNotIn("UNIQUE_GAME_PROCESS_OBSERVED", task)

    def test_missing_host_observation_is_explicit(self):
        with patch.object(hour, "read_game_processes",
                          side_effect=FirstRunError("TASKLIST_UNAVAILABLE")):
            task = hour.build_handoff(self.root)
        self.assertIn("PROCESS_INVENTORY_UNAVAILABLE", task)
        self.assertIn("TASKLIST_UNAVAILABLE", task)

    def test_multiple_game_processes_hold_identity(self):
        processes = (
            GameProcess(1, "1", "c:\\sims\\ts4_x64.exe"),
            GameProcess(2, "2", "c:\\sims\\ts4_x64.exe"),
        )
        with patch.object(hour, "read_game_processes", return_value=processes):
            self.assertIn("HOLD_MULTIPLE_GAME_PROCESSES",
                          hour.build_handoff(self.root))

    def test_windows_dispatch_uses_existing_exclusive_lock_and_installed_codex(self):
        installed = self.root.parent / "installed" / "codex.cmd"
        with (
            patch.object(hour.sys, "platform", "win32"),
            patch.object(hour, "installed_codex", return_value=installed),
            patch.object(hour, "checkout_dispatch", return_value=nullcontext()) as lock,
            patch.object(hour, "build_handoff", return_value="one hour production"),
            patch.object(hour.subprocess, "run",
                         return_value=subprocess.CompletedProcess([], 7)) as run,
        ):
            self.assertEqual(hour.dispatch(self.root), 7)
        lock.assert_called_once_with(self.root)
        run.assert_called_once_with(
            [str(installed), "exec", "-"], cwd=self.root,
            input=b"one hour production", check=False,
        )

    def test_non_windows_refused_before_agent_lookup(self):
        with (
            patch.object(hour.sys, "platform", "linux"),
            patch.object(hour, "installed_codex") as lookup,
        ):
            with self.assertRaisesRegex(hour.HandoffError, "Windows Sims host"):
                hour.dispatch(self.root)
        lookup.assert_not_called()

    def test_invalid_checkout_fails_before_codex_lookup(self):
        empty = self.root.parent / "empty"
        empty.mkdir()
        with (
            patch.object(hour.sys, "platform", "win32"),
            patch.object(hour, "installed_codex") as lookup,
        ):
            with self.assertRaises(hour.HandoffError):
                hour.dispatch(empty)
        lookup.assert_not_called()

    def test_print_only_never_dispatches_agent(self):
        output = StringIO()
        with (
            patch.object(hour.sys, "argv",
                         ["hour", "--checkout", str(self.root), "--print-handoff"]),
            patch.object(hour, "read_game_processes", return_value=()),
            patch.object(hour, "dispatch") as dispatch,
            redirect_stdout(output),
        ):
            self.assertEqual(hour.main(), 0)
        self.assertIn("NO_GAME_PROCESS_OBSERVED", output.getvalue())
        dispatch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
