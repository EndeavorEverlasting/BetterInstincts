"""BIMM health parity canaries; no game, saves, network or file remediation."""
from __future__ import annotations

from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import zipfile

from betterinstincts.bimm import BIMM
from betterinstincts.bimm_health import (
    EXTERNAL_SCHEMA, ModHealthError, import_external_health_report, inspect_health
)

BUILD = "1.121.342.1030"


class BIMMHealthTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.mods = self.home / "Mods"
        self.mods.mkdir()
        self.library = self.home / "BIMM-Library"
        self.app = BIMM(self.mods, self.library, BUILD, packs=("EP01",))

    def script(self, relative: str, module="test_module.pyc"):
        path = self.mods / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(path, "w") as z:
            z.writestr(module, b"hello")
        return path

    def codes(self, report):
        return [f["code"] for f in report["local"]["findings"]]

    def external(self, entries, **override):
        payload = {"schema": EXTERNAL_SCHEMA, "source_name": "User-reported Mod Hound notes",
                   "observed_on": "2026-12-10", "entries": entries, **override}
        path = self.home / "external.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def test_empty_mods_is_not_game_certification(self):
        result = inspect_health(self.app)
        self.assertEqual(result["local"]["files_indexed"], 0)
        self.assertEqual(result["local"]["status"], "NO_STATIC_FINDINGS_NOT_GAME_CERTIFIED")
        self.assertTrue(result["local"]["inventory_complete"])
        self.assertFalse(result["gameplay_certified"])
        self.assertFalse(result["mutation_authorized"])
        self.assertEqual(result["external"]["status"], "NOT_PROVIDED")
        self.assertFalse(self.library.exists())

    def test_archive_and_corrupt_mod_detected_without_deleting(self):
        archive = self.mods / "download.zip"
        archive.write_bytes(b"still compressed")
        bad = self.mods / "broken.package"
        bad.write_bytes(b"not-dbpf")
        report = inspect_health(self.app)
        self.assertIn("ARCHIVE_IN_MODS", self.codes(report))
        self.assertIn("MODLAB_INVALID_PACKAGE_MAGIC", self.codes(report))
        self.assertTrue(any(f["code"] == "MODLAB_INVALID_PACKAGE_MAGIC" and f["severity"] == "error" for f in report["local"]["findings"]))
        self.assertEqual(archive.read_bytes(), b"still compressed")
        self.assertEqual(bad.read_bytes(), b"not-dbpf")

    def test_bounded_duplicate_content_and_module_collision(self):
        a = self.script("a.ts4script")
        b = self.mods / "b.ts4script"
        b.write_bytes(a.read_bytes())
        report = inspect_health(self.app)
        self.assertIn("DUPLICATE_FILE_CONTENT", self.codes(report))
        self.assertIn("SCRIPT_MODULE_OVERLAP_CANDIDATE", self.codes(report))
        self.assertEqual(report["local"]["files_hashed"], 2)
        self.assertTrue(all(not f["changes_authorized"] for f in report["local"]["findings"]))

    def test_nested_scripts_expose_installation_depth(self):
        self.script("two/deep/layer/mod.ts4script")
        report = inspect_health(self.app)
        self.assertIn("SCRIPT_NESTED_TOO_DEEP", self.codes(report))

    def test_fingerprint_and_linked_directory_excluded(self):
        hidden = self.home / "external-private"
        hidden.mkdir()
        (hidden / "private.ts4script").write_bytes(b"secret")
        linked = self.mods / "shortcut"
        try:
            linked.symlink_to(hidden, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks unavailable in this host")
        report = inspect_health(self.app)
        self.assertIn("INVENTORY_LINKED_DIRECTORY_SKIPPED", self.codes(report))
        self.assertIn("SCAN_COVERAGE_INCOMPLETE", self.codes(report))
        self.assertFalse(report["local"]["inventory_complete"])
        self.assertEqual(report["local"]["files_indexed"], 0)

    def test_existing_bimm_managed_hash_drift_blocks_green(self):
        source = self.home / "local.ts4script"
        with zipfile.ZipFile(source, "w") as z:
            z.writestr("local.pyc", b"some-bytecode")
        self.app.import_release("sample", "1.0", [source], builds=[BUILD])
        self.app.install("sample", "1.0", game_stopped=True)
        installed = self.mods / "BIMM" / "sample__local.ts4script"
        installed.write_bytes(b"local modification")
        before = installed.read_bytes()
        report = inspect_health(self.app)
        self.assertIn("BIMM_MANAGED_HASH_OR_OWNERSHIP_DRIFT", self.codes(report))
        self.assertEqual(installed.read_bytes(), before)

    def test_game_build_migration_detects_old_release(self):
        source = self.home / "local.ts4script"
        with zipfile.ZipFile(source, "w") as z:
            z.writestr("local.pyc", b"some-bytecode")
        self.app.import_release("sample", "1.0", [source], builds=[BUILD])
        self.app.install("sample", "1.0", game_stopped=True)
        other = BIMM(self.mods, self.library, "1.122.1.1000", packs=["EP01"])
        report = inspect_health(other)
        self.assertIn("EXACT_GAME_BUILD_INCOMPATIBLE", self.codes(report))
        self.assertFalse(report["gameplay_certified"])

    def test_interrupted_transaction_is_reported_not_auto_recovered(self):
        self.library.mkdir()
        (self.library / "active-transaction.json").write_text("{}", encoding="utf-8")
        report = inspect_health(self.app)
        self.assertIn("BIMM_STATE_UNVERIFIABLE", self.codes(report))
        self.assertTrue((self.library / "active-transaction.json").exists())

    def test_external_advice_is_separate_unverified_and_local_readonly(self):
        selected = self.external([
            {"status": "broken", "mod_id": "something", "path": "folder/file.package",
             "source_url": "https://example.org/report", "game_build": BUILD}
        ])
        report = inspect_health(self.app, external_report=selected,
                                today=date(2026, 12, 11))
        self.assertEqual(report["local"]["status"], "NO_STATIC_FINDINGS_NOT_GAME_CERTIFIED")
        self.assertEqual(report["external"]["status"], "UNVERIFIED_EXTERNAL_ADVICE")
        self.assertEqual(report["external"]["entries"][0]["status"], "broken")
        self.assertEqual(report["external"]["entries"][0]["evidence"],
                         "UNVERIFIED_USER_SUPPLIED_EXTERNAL_CLAIM")
        self.assertFalse(report["external"]["automated_remediation_authorized"])

    def test_unknown_external_export_format_fails_closed(self):
        path = self.home / "report.json"
        path.write_text(json.dumps({"Mod Hound": "unsupported native format"}))
        with self.assertRaisesRegex(ModHealthError, "SCHEMA_MISMATCH"):
            import_external_health_report(path)

    def test_external_report_traversal_and_credentials_rejected(self):
        row = {"status": "outdated", "path": "../Saves/Slot_00000007.save"}
        with self.assertRaisesRegex(ModHealthError, "INVALID_EXTERNAL_RELATIVE_PATH"):
            import_external_health_report(self.external([row]), today=date(2026, 12, 11))
        row = {"status": "outdated", "source_url": "https://user:password@example.org/"}
        with self.assertRaisesRegex(ModHealthError, "INVALID_EXTERNAL_SOURCE_URL"):
            import_external_health_report(self.external([row]), today=date(2026, 12, 11))
        for unsafe in (".", "mods//file.package", "mods/./file.package"):
            with self.subTest(unsafe=unsafe):
                with self.assertRaisesRegex(ModHealthError, "INVALID_EXTERNAL_RELATIVE_PATH"):
                    import_external_health_report(self.external([{"status": "unknown", "path": unsafe}]), today=date(2026, 12, 11))

    def test_external_stale_advice_does_not_certify(self):
        file = self.external([{"status": "up_to_date", "game_build": BUILD}],
                             observed_on="2026-09-01")
        report = inspect_health(self.app, external_report=file, today=date(2026, 12, 11))
        self.assertTrue(report["external"]["stale"])
        self.assertFalse(report["gameplay_certified"])
        self.assertFalse(report["mutation_authorized"])

    def test_game_and_saves_untouched(self):
        saves = self.home / "Saves"
        saves.mkdir()
        save = saves / "Slot_00000007.save"
        save.write_bytes(b"player saves protected")
        script = self.script("safe.ts4script")
        a = script.read_bytes()
        report = inspect_health(self.app)
        self.assertEqual(save.read_bytes(), b"player saves protected")
        self.assertEqual(script.read_bytes(), a)
        self.assertEqual(report["local"]["files_indexed"], 1)

    def test_better_exceptions_is_composed_from_modlab_without_a_second_scanner(self):
        self.script("tmex-BetterExceptions.ts4script")
        selected = self.home / "BE-ExceptionReport.html"
        selected.write_text(
            "<html><body><h1>Better Exceptions Full Report</h1><div>v3.17</div>"
            "<p>Exception Date: 2026-12-12 19:30:10</p>"
            "<p>Game Version: 1.121.361.1020</p>"
            "<p>Category ID: satisfy_constraint_interaction.py:161</p>"
            "<p>Reason: si_SatisfyConstraint_Fairy object_CarryWingProxy "
            "AttributeError: 'NoneType' object has no attribute 'attach_interaction'</p>"
            "</body></html>", encoding="utf-8")
        report = inspect_health(self.app, better_exceptions_report=selected)
        self.assertEqual(report["local"]["files_indexed"], 1)
        self.assertEqual(report["better_exceptions"]["installed_archive"]["candidate_count"], 1)
        self.assertEqual(report["better_exceptions"]["report"]["incident_code"],
                         "FAIRY_CARRY_WING_PROXY_EXCEPTION")
        self.assertEqual(report["better_exceptions"]["report"]["mod_attribution"], "UNKNOWN")
        self.assertEqual(report["better_exceptions"]["build_alignment"],
                         "DIFFERENT_SELECTED_BUILD_REVIEW_REQUIRED")
        self.assertFalse(report["mutation_authorized"])

    def test_invalid_health_budget_rejected(self):
        for size in (0, -1, True, 999_999):
            with self.assertRaises(ModHealthError):
                inspect_health(self.app, max_files=size)


if __name__ == "__main__":
    unittest.main()
