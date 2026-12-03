"""Source-only safety tests for guarded Sims shutdown after Save As."""

from contextlib import nullcontext
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from betterinstincts.player_presence import PresenceProbe
from scripts import production_graceful_exit as shutdown
from scripts.smart_start import GameProcess
from scripts.save_catalog import Save
from tests.test_production_lifecycle import sample


def sims(pid=123, ticks="638987600000000000"):
    return GameProcess(pid, ticks, "c:\\sims\\game\\bin\\ts4_x64.exe")


def idle(*, active=False, **kwargs):
    return PresenceProbe(
        foreground_is_sims=True,
        cursor_in_client=True,
        last_input_age_ms=100 if active else 20000,
        foreground_process_id=123,
        **kwargs,
    )


class GracefulExitTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.receipt = Path(tmp.name) / "prod.json"
        self.receipt.write_text(json.dumps(sample()), encoding="utf-8")
        self.catalog = self.receipt.with_suffix(".catalog.json")
        self.catalog.write_text(json.dumps({"capture_ref": "capture:independent-menu",
                                            "observed_at_unix": time.time(),
                                            "scene": "MAIN_MENU",
                                            "source": "IN_GAME_SAVE_INVENTORY"}), encoding="utf-8")

    def invoke(self, *, inventory, probe=lambda process_id: idle(), send=lambda hwnd: True,
               catalog_readback=None):
        if catalog_readback is None:
            catalog_readback = lambda process, packet: {
                "source-slot": Save("source-slot", "Slot_00000006", "Before", None, ()),
                "new-slot": Save("new-slot", "Slot_00000008", "After", None, ()),
            }
        with patch.object(shutdown.sys, "platform", "win32"):
            return shutdown.close_after_verified_save(
                self.receipt, catalog_path=self.catalog,
                catalog_readback=catalog_readback,
                inventory=inventory, probe=probe,
                foreground=lambda pid: 9001,
                send=send, sleep=lambda seconds: None,
                monotonic=lambda: 0,
                lock=lambda pid: nullcontext(),
            )

    def test_matching_save_and_idle_game_closes_and_verifies_absence(self):
        snapshots = iter([(sims(),), (sims(),), ()])
        called = []
        result = self.invoke(inventory=lambda: next(snapshots),
                             send=lambda hwnd: called.append(hwnd) or True)
        self.assertEqual(called, [9001])
        self.assertEqual(result["state"], "GAME_PROCESS_EXIT_OBSERVED")
        self.assertTrue(result["game_process_exited"])
        persisted = json.loads(self.receipt.read_text(encoding="utf-8"))
        self.assertEqual(persisted["events"][-2]["kind"], "GRACEFUL_EXIT_REQUESTED")
        self.assertEqual(persisted["events"][-1]["kind"], "GAME_PROCESS_EXIT_OBSERVED")

    def test_unknown_save_does_not_close_game(self):
        self.receipt.write_text(json.dumps(sample(save=False)), encoding="utf-8")
        send = []
        with self.assertRaisesRegex(ValueError, "SAVE_AS_NOT_VERIFIED"):
            self.invoke(inventory=lambda: (sims(),),
                        send=lambda hwnd: send.append(hwnd) or True)
        self.assertEqual(send, [])

    def test_wrong_pid_does_not_close_game(self):
        with self.assertRaisesRegex(ValueError, "PROCESS_IDENTITY_CHANGED"):
            self.invoke(inventory=lambda: (sims(pid=999),))

    def test_active_operator_preempts_effect_and_preserves_receipt(self):
        before = self.receipt.read_bytes()
        with self.assertRaisesRegex(ValueError, "PLAYER_OR_DESKTOP_AUTHORITY_NOT_ADMITTED"):
            self.invoke(inventory=lambda: (sims(),),
                        probe=lambda process_id: idle(active=True))
        self.assertEqual(self.receipt.read_bytes(), before)

    def test_failed_window_message_is_not_blindly_retried(self):
        result = self.invoke(inventory=lambda: (sims(),),
                             send=lambda hwnd: False)
        self.assertEqual(result["state"], "EXIT_REQUEST_NOT_ACKNOWLEDGED_NO_RETRY")
        self.assertFalse(result["game_process_exited"])
        with self.assertRaisesRegex(ValueError, "EXIT_ALREADY_REQUESTED_NO_BLIND_RETRY"):
            self.invoke(inventory=lambda: (sims(),))

    def test_missing_native_catalog_blocks_shutdown(self):
        self.catalog.unlink()
        with self.assertRaisesRegex(ValueError, "FRESH_NATIVE_SAVE_CATALOG_REQUIRED"):
            self.invoke(inventory=lambda: (sims(),))

    def test_catalog_must_contain_new_distinct_slot(self):
        with self.assertRaisesRegex(ValueError, "NEW_SAVE_NOT_IN_NATIVE_CATALOG"):
            self.invoke(inventory=lambda: (sims(),),
                        catalog_readback=lambda process, packet: {
                            "source-slot": Save("source-slot", "Slot_00000006",
                                                "Before", None, ()),
                        })

    def test_stale_catalog_cannot_authorize_shutdown(self):
        self.catalog.write_text(json.dumps({
            "capture_ref": "capture:old-menu",
            "observed_at_unix": time.time() - 20,
            "scene": "MAIN_MENU",
            "source": "IN_GAME_SAVE_INVENTORY",
        }), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "FRESH_MAIN_MENU_SAVE_CATALOG_REQUIRED"):
            self.invoke(inventory=lambda: (sims(),))

    def test_catalog_capture_must_be_independent(self):
        self.catalog.write_text(json.dumps({"capture_ref": "capture:source-before",
                                            "observed_at_unix": time.time(),
                                            "scene": "MAIN_MENU",
                                            "source": "IN_GAME_SAVE_INVENTORY"}),
                                encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "NONINDEPENDENT_SAVE_CATALOG_CAPTURE"):
            self.invoke(inventory=lambda: (sims(),))

    def test_linux_cannot_dispatch_exit(self):
        with patch.object(shutdown.sys, "platform", "linux"):
            with self.assertRaisesRegex(ValueError, "WINDOWS_GAME_HOST_REQUIRED"):
                shutdown.close_after_verified_save(self.receipt,
                    catalog_path=self.catalog, inventory=lambda: (sims(),))

    def test_foreign_process_or_multiple_games_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "EXACT_ONE_GAME_PROCESS_REQUIRED"):
            self.invoke(inventory=lambda: (sims(), sims(pid=456)))


if __name__ == "__main__":
    unittest.main()
