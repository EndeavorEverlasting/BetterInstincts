"""Native in-game save catalog readback is source-scoped and private."""
from dataclasses import asdict
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from scripts import production_native_catalog as native
from scripts.smart_start import GameProcess
from scripts.save_catalog import SCHEMA


class StubBridge:
    def __init__(self, path, context, process):
        self.process = process

    def read_save_catalog(self, *, catalog_only=False):
        assert catalog_only
        return {
            "schema": SCHEMA,
            "observed_at_unix": time.time(),
            "source": "IN_GAME_SAVE_INVENTORY",
            "scene": "MAIN_MENU",
            "inventory_complete": True,
            "process": asdict(self.process),
            "capture_ref": "capture:native-menu-123",
            "saves": [
                {"save_id": "original-slot", "slot": "Slot_00000006",
                 "save_name": "Original", "households": []},
                {"save_id": "new-safe-slot", "slot": "Slot_00000008",
                 "save_name": "After", "households": []},
            ],
        }


class NativeCatalogTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.folder = self.root / "dist/game-host/production-hour"
        self.folder.mkdir(parents=True)
        self.run_id = "testnative001"
        self.process = GameProcess(
            123, "638987600000000000",
            "c:\\sims\\game\\bin\\ts4_x64.exe", "1.121.361.1020")
        self.context = self.root / "startup.json"
        self.context.write_text(json.dumps({
            "startup_mode": "production", "game_version": self.process.game_version,
            "run_id": self.run_id,
        }), encoding="utf-8")
        self.receipt = self.folder / (self.run_id + ".json")
        self.receipt.write_text(json.dumps({
            "run_id": self.run_id,
            "game_process_pid": self.process.pid,
            "game_process_creation_ticks": self.process.creation_ticks,
        }), encoding="utf-8")

    def run_native(self, *, processes=None):
        return native.refresh_native_catalog(
            self.run_id, self.context, root=self.root,
            inventory=lambda: (self.process,) if processes is None else processes,
            bridge_type=StubBridge)

    def test_pinned_live_catalog_written_to_exact_private_run(self):
        with patch.object(native.sys, "platform", "win32"):
            result = self.run_native()
        path = self.folder / (self.run_id + ".catalog.json")
        self.assertTrue(path.exists())
        self.assertEqual(result["state"], "NATIVE_GAME_SAVE_CATALOG_RECORDED")
        packet = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(packet["scene"], "MAIN_MENU")
        self.assertEqual(packet["process"], asdict(self.process))
        self.assertEqual(len(packet["saves"]), 2)
        self.assertFalse(result["save_modified"])

    def test_process_replacement_never_publishes_catalog(self):
        replacement = GameProcess(124, "newticks", self.process.executable,
                                  self.process.game_version)
        with patch.object(native.sys, "platform", "win32"):
            with self.assertRaisesRegex(native.CatalogError,
                                        "GAME_PROCESS_IDENTITY_CHANGED"):
                self.run_native(processes=(replacement,))
        self.assertFalse((self.folder / (self.run_id + ".catalog.json")).exists())

    def test_game_must_be_unique(self):
        with patch.object(native.sys, "platform", "win32"):
            with self.assertRaisesRegex(native.CatalogError,
                                        "SINGLE_GAME_PROCESS_REQUIRED"):
                self.run_native(processes=())

    def test_dev_context_cannot_authorize_production_inventory(self):
        self.context.write_text(json.dumps({
            "startup_mode": "dev", "game_version": self.process.game_version,
            "run_id": self.run_id,
        }), encoding="utf-8")
        with patch.object(native.sys, "platform", "win32"):
            with self.assertRaisesRegex(native.CatalogError,
                                        "PRODUCTION_EXACT_BUILD_CONTEXT_REQUIRED"):
                self.run_native()

    def test_cannot_run_readback_on_nonwindows(self):
        with patch.object(native.sys, "platform", "linux"):
            with self.assertRaisesRegex(native.CatalogError,
                                        "WINDOWS_GAME_HOST_REQUIRED"):
                self.run_native()


if __name__ == "__main__":
    unittest.main()
