"""Offline adversarial contract tests for independent Better Exceptions diagnostics."""
from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from betterinstincts.modlab import inspect_mods_root
from betterinstincts.bimm_better_exceptions import BetterExceptionsError, evaluate_better_exceptions

REPORT = """<!doctype html><html><head><script>var x='PRIVATE PERSON';</script></head><body>
<h1>Better Exceptions Full Report</h1><div>v3.17 | Created by TwistedMexi</div>
<table><tr><th>Exception Date:</th><td>2026-12-12 19:30:10</td></tr>
<tr><th>Game Version:</th><td>1.121.361.1020-1.300.000.233.Release</td></tr>
<tr><th>Category ID:</th><td>satisfy_constraint_interaction.py:161</td></tr>
<tr><th>Possible Cause (Confidence: 10%)</th><td>satisfy_constraint_interaction</td></tr>
<tr><th>Reason</th><td>si_SatisfyConstraint_Fairy on object_CarryWingProxy:
Error instantiating affordance: (AttributeError: 'NoneType' object has no attribute 'attach_interaction')</td></tr>
<tr><th>MCCC Version</th><td>2026.6.0</td></tr>
<tr><th>Mod Count</th><td>40 packages, 24 scripts</td></tr></table>
<p>Local private path: C:/Private/Secret Sims Name</p></body></html>"""


class BetterExceptionsTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name)
        self.mods = self.home / "Mods"
        self.mods.mkdir()
        self.report = self.home / "BE-ExceptionReport.html"
        self.report.write_text(REPORT, encoding="utf-8")

    def script(self, name="tmex-BetterExceptions.ts4script"):
        path = self.mods / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("tmex/__init__.py", b"fixture only")
        return path

    def evaluate(self, *, report=True, build="1.121.361.1020"):
        return evaluate_better_exceptions(
            inspect_mods_root(self.mods),
            report_path=self.report if report else None,
            selected_game_build=build,
        )

    def test_report_only_is_not_installed_proof(self):
        row = self.evaluate()
        self.assertEqual(row["installed_archive"]["status"], "CANDIDATE_NOT_SEEN")
        self.assertEqual(row["report"]["incident_code"], "FAIRY_CARRY_WING_PROXY_EXCEPTION")
        self.assertEqual(row["report"]["related_existing_issue"], 394)
        self.assertEqual(row["report"]["mod_attribution"], "UNKNOWN")
        self.assertEqual(row["report"]["reported_possible_cause_confidence_pct"], 10)
        self.assertEqual(row["report"]["reported_package_count"], 40)
        self.assertEqual(row["report"]["reported_script_count"], 24)
        self.assertEqual(row["build_alignment"], "MATCHES_SELECTED_BUILD_NOT_CURRENT_GAME_PROOF")
        self.assertFalse(row["third_party_mod_mutation_authorized"])

    def test_file_presence_not_loaded_or_version_claim(self):
        self.script()
        row = self.evaluate(report=False)
        self.assertEqual(row["installed_archive"]["candidate_count"], 1)
        self.assertEqual(row["installed_archive"]["status"], "ONE_FILE_CANDIDATE_NOT_RUNTIME_LOADED")
        self.assertEqual(row["installed_archive"]["runtime_loaded"], "UNKNOWN")
        self.assertEqual(row["installed_archive"]["version"], "UNKNOWN_UNTIL_PUBLISHER_VERIFIED")

    def test_impostor_filename_is_not_a_match(self):
        self.script("tmex-BetterExceptions-malware.ts4script")
        self.assertEqual(self.evaluate()["installed_archive"]["candidate_count"], 0)

    def test_case_insensitive_and_nested_needs_review(self):
        self.script("Creator/Too/Deep/TMEX-BETTEREXCEPTIONS.TS4SCRIPT")
        row = self.evaluate(report=False)
        self.assertEqual(row["installed_archive"]["candidate_count"], 1)
        self.assertTrue(row["installed_archive"]["candidate_metadata"][0]["script_depth_review"])

    def test_multiple_candidates_fail_to_claim_unique_release(self):
        self.script()
        self.script("Other/tmex-betterexceptions.ts4script")
        self.assertEqual(self.evaluate(report=False)["installed_archive"]["status"],
                         "MULTIPLE_FILES_AMBIGUOUS")

    def test_unrelated_error_must_not_trigger_fairy(self):
        self.report.write_text(REPORT.replace("object_CarryWingProxy", "object_CoffeeMachine"), encoding="utf-8")
        self.assertEqual(self.evaluate()["report"]["incident_code"], "UNCLASSIFIED_OR_OTHER_EXCEPTION")
        self.assertIsNone(self.evaluate()["report"]["related_existing_issue"])

    def test_reason_context_required(self):
        self.report.write_text(REPORT.replace("<th>Reason</th>", "<th>Unrelated</th>"), encoding="utf-8")
        self.assertEqual(self.evaluate()["report"]["incident_code"], "UNCLASSIFIED_OR_OTHER_EXCEPTION")

    def test_untrusted_raw_html_and_personal_fields_never_leak(self):
        row = json.dumps(self.evaluate())
        for private in ("PRIVATE PERSON", "Secret Sims Name", "C:/Private", "<script>", "C:/Users"):
            self.assertNotIn(private, row)

    def test_deterministic_dedupe_fingerprint_not_html_hash(self):
        a = self.evaluate()["report"]["incident_fingerprint"]
        self.report.write_text(REPORT.replace("Secret Sims Name", "Different Sim Identity"), encoding="utf-8")
        self.assertEqual(a, self.evaluate()["report"]["incident_fingerprint"])
        self.report.write_text(REPORT.replace("2026-12-12 19:30:10", "2026-12-12 19:30:11"), encoding="utf-8")
        self.assertNotEqual(a, self.evaluate()["report"]["incident_fingerprint"])

    def test_selected_game_build_difference_not_auto_bug_claim(self):
        r = self.evaluate(build="1.124.54.1030")
        self.assertEqual(r["build_alignment"], "DIFFERENT_SELECTED_BUILD_REVIEW_REQUIRED")
        self.assertEqual(r["report"]["reported_game_build"], "1.121.361.1020")

    def test_missing_report_source_identification_denied(self):
        self.report.write_text("<html><body>fake mod report</body></html>", encoding="utf-8")
        with self.assertRaisesRegex(BetterExceptionsError, "NOT_A_RECOGNIZED"):
            self.evaluate()

    def test_oversize_html_denied_without_exposure(self):
        with self.report.open("wb") as stream:
            stream.truncate(2 * 1024 * 1024 + 1)
        with self.assertRaisesRegex(BetterExceptionsError, "TOO_LARGE"):
            self.evaluate()

    def test_symlink_report_rejected(self):
        link = self.home / "linked.html"
        try:
            link.symlink_to(self.report)
        except (OSError, NotImplementedError):
            self.skipTest("Host disallows file symlinks")
        with self.assertRaisesRegex(BetterExceptionsError, "UNSAFE_REPORT_PATH"):
            evaluate_better_exceptions(inspect_mods_root(self.mods), report_path=link)

    def test_relative_selected_report_denied(self):
        with self.assertRaisesRegex(BetterExceptionsError, "UNSAFE_REPORT_PATH"):
            evaluate_better_exceptions(inspect_mods_root(self.mods), report_path="BE-ExceptionReport.html")

    def test_malformed_inventory_denied(self):
        with self.assertRaisesRegex(BetterExceptionsError, "CANONICAL_MODLAB"):
            evaluate_better_exceptions({"items":[]})

    def test_no_saves_mods_or_report_mutation(self):
        save = self.home / "saves" / "Slot_00000007.save"
        save.parent.mkdir()
        save.write_bytes(b"protected")
        script = self.script()
        original = (save.read_bytes(), script.read_bytes(), self.report.read_bytes())
        self.evaluate()
        self.assertEqual(original, (save.read_bytes(), script.read_bytes(), self.report.read_bytes()))


if __name__ == "__main__":
    unittest.main()
