"""Named BIMM preset tests: local-only snapshots and existing rollback installer."""
from __future__ import annotations

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest

from betterinstincts.bimm import BIMM, BIMMError
from betterinstincts.bimm_presets import (
    create_preset, list_presets, preview_preset, restore_preset
)
from scripts.bimm import main as cli

BUILD = "1.121.342.1030"
NEXT = "1.122.1.1000"


class BIMMPresetTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)
        self.mods = self.base / "Mods"
        self.mods.mkdir()
        self.library = self.base / "Library"
        self.app = BIMM(self.mods, self.library, BUILD, packs=["EP01"])
        self.pkg = self.base / "user.package"
        self.pkg.write_bytes(b"DBPF" + b"verified-payload")
        self.foreign = self.mods / "creator-mod.package"
        self.foreign.write_bytes(b"foreign-untouched")
        self.saves = self.base / "Saves"
        self.saves.mkdir()
        self.save = self.saves / "Slot_00000007.save"
        self.save.write_bytes(b"protected-player-save")

    def add(self, mod, version, *, requires=(), builds=(BUILD,)):
        return self.app.import_release(mod, version, [self.pkg],
                                       builds=builds, requires=requires)

    def test_empty_preset_is_local_only(self):
        self.assertEqual(list_presets(self.app), [])
        info = create_preset(self.app, "empty")
        self.assertEqual(info["status"], "PRESET_SAVED_LOCAL_ONLY")
        self.assertFalse((self.mods / "BIMM").exists())
        self.assertEqual([x["name"] for x in list_presets(self.app)], ["empty"])
        self.assertEqual(preview_preset(self.app, "empty")["changes"], {})
        self.assertEqual(restore_preset(self.app, "empty", game_stopped=True)["status"], "NO_CHANGE")

    def test_snapshot_and_restore_after_manual_version_switch(self):
        self.add("base", "1.0")
        self.add("base", "2.0")
        self.add("dependent", "1.0", requires=({"mod_id": "base", "versions": ["1.0"]},))
        self.app.apply_profile({"base": "1.0", "dependent": "1.0"}, game_stopped=True)
        create_preset(self.app, "my_setup")
        self.app.apply_profile({"dependent": None, "base": "2.0"}, game_stopped=True)
        before = self.app._state()["installed"]
        self.assertEqual(before, {"base": {"version": "2.0"}})
        plan = preview_preset(self.app, "my_setup")
        self.assertFalse(plan["mutation_authorized"])
        self.assertEqual(plan["changes"], {"base": "1.0", "dependent": "1.0"})
        self.assertEqual(self.app._state()["installed"], before)
        restored = restore_preset(self.app, "my_setup", game_stopped=True)
        self.assertEqual(restored["status"], "APPLIED_WITH_RECOVERABLE_SNAPSHOT")
        self.assertEqual(restored["installed"], {"base": "1.0", "dependent": "1.0"})
        self.assertTrue((self.library / "history" / restored["transaction"]).exists())
        self.assertEqual(self.foreign.read_bytes(), b"foreign-untouched")
        self.assertEqual(self.save.read_bytes(), b"protected-player-save")

    def test_restore_removes_only_bimm_owned_extra_mods(self):
        self.add("base", "1.0")
        self.add("extra", "1.0")
        self.app.install("base", "1.0", game_stopped=True)
        create_preset(self.app, "baseline")
        self.app.install("extra", "1.0", game_stopped=True)
        diff = preview_preset(self.app, "baseline")["graph"]["changes"]
        self.assertEqual([r for r in diff if r["action"] == "REMOVE"][0]["mod_id"], "extra")
        result = restore_preset(self.app, "baseline", game_stopped=True)
        self.assertEqual(result["installed"], {"base": "1.0"})
        self.assertTrue(self.foreign.exists())

    def test_duplicate_name_and_unsafe_id_never_overwrite(self):
        self.add("base", "1.0")
        self.app.install("base", "1.0", game_stopped=True)
        create_preset(self.app, "baseline")
        snap = (self.library / "profiles" / "baseline.json")
        before = snap.read_bytes()
        with self.assertRaisesRegex(BIMMError, "PRESET_ALREADY_EXISTS"):
            create_preset(self.app, "baseline")
        self.assertEqual(snap.read_bytes(), before)
        for bad in ("../escape", "CON", "", "some space", "bad.json"):
            with self.subTest(name=bad):
                with self.assertRaises(BIMMError):
                    create_preset(self.app, bad)

    def test_missing_game_stopped_consent_preserves_state(self):
        self.add("base", "1.0")
        self.app.install("base", "1.0", game_stopped=True)
        create_preset(self.app, "baseline")
        with self.assertRaisesRegex(BIMMError, "GAME_STOPPED_ACK_REQUIRED"):
            restore_preset(self.app, "baseline")
        self.assertEqual(self.app._state()["installed"], {"base": {"version": "1.0"}})

    def test_build_platform_and_pack_context_cannot_silently_migrate(self):
        self.add("base", "1.0", builds=(BUILD, NEXT))
        self.app.install("base", "1.0", game_stopped=True)
        create_preset(self.app, "baseline")
        wrong_build = BIMM(self.mods, self.library, NEXT, packs=["EP01"])
        wrong_platform = BIMM(self.mods, self.library, BUILD, platform="mac", packs=["EP01"])
        wrong_packs = BIMM(self.mods, self.library, BUILD, packs=["EP02"])
        for app, code in (
            (wrong_build, "PRESET_EXACT_BUILD_OR_PLATFORM_CHANGED"),
            (wrong_platform, "PRESET_EXACT_BUILD_OR_PLATFORM_CHANGED"),
            (wrong_packs, "PRESET_PACK_CONTEXT_CHANGED"),
        ):
            with self.subTest(error=code):
                with self.assertRaisesRegex(BIMMError, code):
                    preview_preset(app, "baseline")

    def test_release_manifest_identity_drift_is_denied(self):
        self.add("base", "1.0")
        self.app.install("base", "1.0", game_stopped=True)
        create_preset(self.app, "baseline")
        manifest = self.library / "releases" / "base" / "1.0" / "manifest.json"
        data = json.loads(manifest.read_text())
        data["source"] = "UNVERIFIED_MANIFEST_CHANGED"
        manifest.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(BIMMError, "PRESET_RELEASE_IDENTITY_DRIFT"):
            preview_preset(self.app, "baseline")

    def test_release_binary_drift_is_denied(self):
        self.add("base", "1.0")
        self.app.install("base", "1.0", game_stopped=True)
        create_preset(self.app, "baseline")
        target = self.library / "releases" / "base" / "1.0" / "files" / "user.package"
        target.write_bytes(b"DBPFbad")
        with self.assertRaisesRegex(BIMMError, "RELEASE_HASH_CHANGED"):
            preview_preset(self.app, "baseline")

    def test_symlinked_profile_is_denied(self):
        self.add("base", "1.0")
        self.app.install("base", "1.0", game_stopped=True)
        create_preset(self.app, "baseline")
        link = self.library / "profiles" / "linked.json"
        try:
            link.symlink_to(self.library / "profiles" / "baseline.json")
        except (OSError, NotImplementedError):
            self.skipTest("Host does not permit symlinks")
        with self.assertRaisesRegex(BIMMError, "UNSAFE_OR_FOREIGN_PRESET_ENTRY"):
            list_presets(self.app)

    def test_active_transaction_blocks_snapshot_and_restore(self):
        self.add("base", "1.0")
        self.app.install("base", "1.0", game_stopped=True)
        create_preset(self.app, "baseline")
        journal = self.library / "active-transaction.json"
        journal.write_text("{}", encoding="utf-8")
        with self.assertRaisesRegex(BIMMError, "UNFINISHED_TRANSACTION"):
            create_preset(self.app, "blocked")
        with self.assertRaisesRegex(BIMMError, "UNFINISHED_TRANSACTION"):
            restore_preset(self.app, "baseline", game_stopped=True)
        self.assertFalse((self.library / "profiles" / "blocked.json").exists())

    def test_cli_snapshot_list_preview_and_explicit_restore(self):
        self.add("base", "1.0")
        self.app.install("base", "1.0", game_stopped=True)
        cli_base = ["--mods-root", str(self.mods), "--library-root", str(self.library),
                    "--game-build", BUILD, "--pack", "EP01"]
        def run(*argv):
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = cli([*cli_base, *argv])
            return code, json.loads(buffer.getvalue())
        self.assertEqual(run("preset-save", "--name", "baseline")[0], 0)
        self.assertEqual(run("preset-list")[1]["presets"][0]["name"], "baseline")
        self.assertEqual(run("preset-preview", "--name", "baseline")[1]["status"],
                         "PLAYER_PREVIEW_REQUIRED")
        self.assertEqual(run("preset-restore", "--name", "baseline")[0], 2)
        self.assertEqual(run("preset-restore", "--name", "baseline", "--game-stopped")[0], 0)
        self.assertEqual(self.save.read_bytes(), b"protected-player-save")


if __name__ == "__main__":
    unittest.main()
