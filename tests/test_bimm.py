"""Offline BIMM regression suite; never requires or launches The Sims 4."""
from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from betterinstincts.bimm import BIMM, BIMMError, publisher_sources

BUILD = "1.121.342.1030"
OTHER = "1.122.1.1000"


class BIMMTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        home = Path(self.tmp.name)
        self.mods = home / "Mods"
        self.mods.mkdir()
        self.library = home / "BIMM-Library"
        self.app = BIMM(self.mods, self.library, BUILD, packs=["EP01"])
        self.original = home / "alpha.package"
        self.original.write_bytes(b"DBPF" + b"sample-data")
        self.script = home / "alpha.ts4script"
        with zipfile.ZipFile(self.script, "w") as file:
            file.writestr("scripts/example.pyc", b"data")

    def add(self, version="1.0", builds=(BUILD,), mod="sample", files=None, requires=(), packs=()):
        return self.app.import_release(mod, version, files or [self.original],
                                       builds=builds, requires=requires, packs=packs)

    def test_catalog_has_real_discover_only_sources(self):
        sources = publisher_sources()
        self.assertGreaterEqual(len(sources), 5)
        self.assertTrue(all(s["download_authorized"] is False for s in sources))
        self.assertTrue(all(s["publisher_url"].startswith("https://") for s in sources))
        self.assertFalse(any(s.get("installed_version") for s in sources))

    def test_root_must_be_exact_selected_mods_folder(self):
        with self.assertRaisesRegex(BIMMError, "EXPLICIT_MODS_DIRECTORY"):
            BIMM(self.library, self.mods, BUILD)
        with self.assertRaisesRegex(BIMMError, "LIBRARY_MUST_BE_SEPARATE"):
            BIMM(self.mods, self.mods / "lib", BUILD)
        with self.assertRaisesRegex(BIMMError, "EXACT_FOUR_FIELD"):
            BIMM(self.mods, self.library, "latest")
        with self.assertRaisesRegex(BIMMError, "ABSOLUTE_PATH_REQUIRED"):
            BIMM("Mods", self.library, BUILD)
        linked = self.mods.parent / "LinkedMods"
        try:
            linked.symlink_to(self.mods, target_is_directory=True)
        except (OSError, NotImplementedError):
            return
        with self.assertRaises(BIMMError):
            BIMM(linked, self.library, BUILD)

    def test_import_does_not_touch_mods_or_saves(self):
        saves = self.mods.parent / "Saves"
        saves.mkdir()
        protected = saves / "Slot_00000007.save"
        protected.write_bytes(b"protected-player-save")
        self.add()
        self.assertFalse((self.mods / "BIMM").exists())
        self.assertEqual(protected.read_bytes(), b"protected-player-save")
        with self.assertRaisesRegex(BIMMError, "RELEASE_ALREADY_EXISTS"):
            self.add()
        self.assertEqual(self.app.list_releases()[0]["version"], "1.0")

    def test_import_rejects_unrecognized_binary_and_script_zip_traversal(self):
        self.original.write_bytes(b"NOT_A_PACKAGE")
        with self.assertRaisesRegex(BIMMError, "NOT_A_DBPF_PACKAGE"):
            self.add()
        with zipfile.ZipFile(self.script, "w") as file:
            file.writestr("../escape.pyc", b"attack")
        with self.assertRaisesRegex(BIMMError, "SCRIPT_ARCHIVE_PATH_UNSAFE"):
            self.add(files=[self.script])

    def test_install_requires_game_stopped_and_preserves_foreign_mod(self):
        self.add()
        foreign = self.mods / "OtherMod.package"
        foreign.write_bytes(b"foreign")
        with self.assertRaisesRegex(BIMMError, "GAME_STOPPED_ACK_REQUIRED"):
            self.app.install("sample", "1.0")
        receipt = self.app.install("sample", "1.0", game_stopped=True)
        self.assertEqual(receipt["status"], "APPLIED_WITH_RECOVERABLE_SNAPSHOT")
        self.assertEqual((self.mods / "BIMM" / "sample__alpha.package").read_bytes(),
                         self.original.read_bytes())
        self.assertEqual(foreign.read_bytes(), b"foreign")
        self.assertEqual(self.app._state()["installed"]["sample"]["version"], "1.0")

    def test_version_switch_and_uninstall_are_recoverably_archived(self):
        self.add()
        self.app.install("sample", "1.0", game_stopped=True)
        self.original.write_bytes(b"DBPFv2")
        self.add(version="2.0")
        outcome = self.app.install("sample", "2.0", game_stopped=True)
        self.assertEqual(outcome["installed"]["sample"], "2.0")
        history = self.library / "history" / outcome["transaction"] / "managed"
        self.assertEqual((history / "sample__alpha.package").read_bytes(), b"DBPFsample-data")
        self.assertEqual((self.mods / "BIMM" / "sample__alpha.package").read_bytes(), b"DBPFv2")
        self.app.uninstall("sample", game_stopped=True)
        self.assertEqual(list((self.mods / "BIMM").iterdir()), [])
        self.assertEqual(len(self.app.list_releases()), 2)
        self.assertEqual(self.app._state()["installed"], {})

    def test_unknown_build_requires_manual_ack_and_auto_rejects(self):
        self.add(builds=())
        with self.assertRaisesRegex(BIMMError, "GAME_BUILD_CLAIM_UNKNOWN_ACK_REQUIRED"):
            self.app.install("sample", "1.0", game_stopped=True)
        self.app.install("sample", "1.0", game_stopped=True, allow_unknown=True)
        with self.assertRaisesRegex(BIMMError, "CANNOT_PIN_UNKNOWN_GAME_BUILD"):
            self.app.pin("sample", "1.0")

    def test_incompatible_build_never_installable_even_with_ack(self):
        self.add(builds=(OTHER,))
        with self.assertRaisesRegex(BIMMError, "RELEASE_INCOMPATIBLE_EXACT_GAME_BUILD"):
            self.app.install("sample", "1.0", game_stopped=True, allow_unknown=True)

    def test_pack_and_dependency_checks(self):
        self.add(packs=("EP02",))
        with self.assertRaisesRegex(BIMMError, "REQUIRED_PACKS_MISSING"):
            self.app.install("sample", "1.0", game_stopped=True)
        self.add("1.0", mod="dependency")
        self.add("2.0", mod="dependent", requires=(
            {"mod_id": "dependency", "versions": ["1.0"]},))
        with self.assertRaisesRegex(BIMMError, "REQUIRED_DEPENDENCY_NOT_SATISFIED"):
            self.app.install("dependent", "2.0", game_stopped=True)
        self.app.install("dependency", "1.0", game_stopped=True)
        self.app.install("dependent", "2.0", game_stopped=True)
        with self.assertRaisesRegex(BIMMError, "REQUIRED_DEPENDENCY_NOT_SATISFIED"):
            self.app.uninstall("dependency", game_stopped=True)

    def test_auto_reconcile_requires_opt_in_exact_build_pin_and_game_stopped(self):
        self.add()
        with self.assertRaisesRegex(BIMMError, "AUTOMATION_NOT_OPTED_IN"):
            self.app.reconcile(game_stopped=True)
        self.app.set_auto(True)
        with self.assertRaisesRegex(BIMMError, "NO_APPROVED_EXACT_BUILD_PINS"):
            self.app.reconcile(game_stopped=True)
        self.app.pin("sample", "1.0")
        with self.assertRaisesRegex(BIMMError, "GAME_STOPPED_ACK_REQUIRED"):
            self.app.reconcile()
        outcome = self.app.reconcile(game_stopped=True)
        self.assertEqual(outcome["installed"]["sample"], "1.0")
        self.app.set_auto(False)
        self.assertFalse(self.app._state()["auto_enabled"])

    def test_hash_drift_blocks_switch_without_overwrite(self):
        self.add()
        self.app.install("sample", "1.0", game_stopped=True)
        installed = self.mods / "BIMM" / "sample__alpha.package"
        installed.write_bytes(b"someone edited this")
        self.original.write_bytes(b"DBPFv2")
        self.add("2.0")
        with self.assertRaisesRegex(BIMMError, "MANAGED_CONTENT_DRIFT"):
            self.app.install("sample", "2.0", game_stopped=True)
        self.assertEqual(installed.read_bytes(), b"someone edited this")

    def test_injected_move_failure_recovers_exact_previous_version(self):
        self.add()
        self.app.install("sample", "1.0", game_stopped=True)
        self.original.write_bytes(b"DBPFv2")
        self.add("2.0")
        original_rename = os.rename
        calls = [0]

        def fail_second_rename(src, dst):
            calls[0] += 1
            if calls[0] == 2:
                raise OSError("injected swap failure")
            return original_rename(src, dst)

        with patch("betterinstincts.bimm.os.rename", side_effect=fail_second_rename):
            with self.assertRaisesRegex(OSError, "injected swap failure"):
                self.app.install("sample", "2.0", game_stopped=True)
        self.assertEqual(self.app._state()["installed"]["sample"]["version"], "1.0")
        self.assertEqual((self.mods / "BIMM" / "sample__alpha.package").read_bytes(),
                         b"DBPFsample-data")
        self.assertFalse((self.library / "active-transaction.json").exists())

    def test_no_replacement_of_unowned_content_inside_managed_folder(self):
        self.add()
        (self.mods / "BIMM").mkdir()
        (self.mods / "BIMM" / "stranger.package").write_bytes(b"outside ownership")
        with self.assertRaisesRegex(BIMMError, "MANAGED_CONTENT_DRIFT"):
            self.app.install("sample", "1.0", game_stopped=True)
        self.assertTrue((self.mods / "BIMM" / "stranger.package").exists())

    def test_script_archive_import_and_flat_install(self):
        self.add("1.0", mod="scriptmod", files=[self.script])
        self.app.install("scriptmod", "1.0", game_stopped=True)
        self.assertTrue((self.mods / "BIMM" / "scriptmod__alpha.ts4script").is_file())


    def test_repo_release_inspection_is_opt_in_metadata_only(self):
        import io
        import json
        from betterinstincts.bimm import github_repository_releases

        class Response(io.BytesIO):
            def geturl(self):
                return "https://api.github.com/repos/EndeavorEverlasting/BetterInstincts/releases?per_page=15"

        payload = [{"tag_name": "v0.2", "published_at": "2026-12-01T00:00:00Z",
                    "assets": [{"name": "candidate.package", "size": 512,
                                "digest": "sha256:" + "a" * 64}]}]
        with patch("urllib.request.urlopen", return_value=Response(json.dumps(payload).encode())) as open_mock:
            result = github_repository_releases("betterinstincts")
        self.assertEqual(open_mock.call_count, 1)
        self.assertEqual(result["releases"][0]["tag"], "v0.2")
        self.assertIsNone(result["releases"][0]["compatible_game_build"])
        self.assertFalse(result["releases"][0]["assets"][0]["download_authorized"])
        self.assertFalse(result["mutation_authorized"])
        with self.assertRaisesRegex(BIMMError, "NO_REGISTERED_GITHUB_REPOSITORY"):
            github_repository_releases("mc-command-center")


    def test_atomic_cohort_installs_dependency_and_dependent_together(self):
        self.add("1.0", mod="dependency")
        self.add("2.0", mod="dependent", requires=(
            {"mod_id": "dependency", "versions": ["1.0"]},))
        selections = {"dependency": "1.0", "dependent": "2.0"}
        plan = self.app.plan_profile(selections)
        self.assertEqual(plan["status"], "COHORT_PREVIEW_ONLY")
        self.assertFalse((self.mods / "BIMM").exists())
        outcome = self.app.apply_profile(selections, game_stopped=True)
        self.assertEqual(outcome["installed"], selections)
        self.assertEqual(len(list((self.mods / "BIMM").iterdir())), 2)
        with self.assertRaisesRegex(BIMMError, "REQUIRED_DEPENDENCY_NOT_SATISFIED"):
            self.app.apply_profile({"dependency": None}, game_stopped=True)

    def test_cohort_unknown_build_is_never_auto_admitted(self):
        self.add("1.0", mod="unverified", builds=())
        with self.assertRaisesRegex(BIMMError, "GAME_BUILD_CLAIM_UNKNOWN_ACK_REQUIRED"):
            self.app.plan_profile({"unverified": "1.0"})
        plan = self.app.plan_profile({"unverified": "1.0"}, allow_unknown=True)
        self.assertEqual(plan["after"]["unverified"], "1.0")
        with self.assertRaisesRegex(BIMMError, "GAME_STOPPED_ACK_REQUIRED"):
            self.app.apply_profile({"unverified": "1.0"}, allow_unknown=True)



if __name__ == "__main__":
    unittest.main()
