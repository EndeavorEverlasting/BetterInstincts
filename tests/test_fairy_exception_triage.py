"""Synthetic negatives for explicit-path Fairy exception triage; no Sims input."""
from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from scripts.fairy_exception_triage import (
    FairyTriageError, MAX_REPORT_BYTES, classify_report, triage_path,
)


TRACE = """<html><head><script>IGNORED</script></head><body>
<h1>Better Exceptions Full Report</h1>
<p>Game Version: 1.121.361.1020-1.300.000.233.Release</p>
<p>si_SatisfyConstraint_Fairy on object_CarryWingProxy:0x123:
Error instantiating affordance: (AttributeError: 'NoneType' object has no attribute 'attach_interaction')</p>
<pre>File \"zone_spin_up_service.py\" line 1858
File \"sim_info_manager.py\" restore_sim_si_state
File \"si_restore.py\" _load_transitioning_interactions
File \"sim.py\" load_transitioning_interaction
File \"satisfy_constraint_interaction.py\" line 161</pre>
<div>Private household name, C:/SECRET/Mods/unknown.ts4script, private-session-guid-123</div>
</body></html>"""


class FairyExceptionTriageTests(unittest.TestCase):
    def test_full_trace_is_specific_and_redacted(self):
        result = classify_report(TRACE.encode())
        self.assertEqual(result["classification"], "FAIRY_CARRY_PROXY_ATTACH_FAILURE")
        self.assertEqual(result["zone_restore_stack"], "PRESENT")
        self.assertEqual(result["game_version"], "1.121.361.1020")
        self.assertEqual(result["related_ea_patch_comparison"], "PRECEDES_DOCUMENTED_WING_PATCH")
        self.assertEqual(result["specific_mod_attribution"], "UNDETERMINED")
        self.assertEqual(result["effect_authority"], "NONE")
        serialized = json.dumps(result)
        for private in ("Private household", "SECRET", "private-session", "0x123"):
            self.assertNotIn(private, serialized)

    def test_unrelated_none_type_is_not_matching(self):
        other = b"<p>AttributeError: 'NoneType' object has no attribute 'attach_interaction'</p>"
        self.assertEqual(classify_report(other)["classification"], "PARTIAL_SIGNATURE")
        self.assertEqual(classify_report(b"<div>AttributeError: unrelated error</div>")["classification"], "UNRELATED_OR_UNSUPPORTED")

    def test_partial_fairy_tokens_do_not_claim_confirmation(self):
        partial = TRACE.replace("object_CarryWingProxy", "unrelated_object")
        self.assertEqual(classify_report(partial.encode())["classification"], "PARTIAL_SIGNATURE")
        no_stack = TRACE.replace("zone_spin_up_service.py", "other.py")
        self.assertEqual(classify_report(no_stack.encode())["zone_restore_stack"], "UNVERIFIED")

    def test_unrelated_fragments_cannot_form_one_incident(self):
        mixed = ("<p>si_SatisfyConstraint_Fairy on something_else</p>" +
                 "<p>object_CarryWingProxy error from some unrelated event</p>" +
                 "<p>Error instantiating affordance: (AttributeError: 'NoneType' object has no attribute 'attach_interaction')</p>" +
                 "<p>satisfy_constraint_interaction.py</p>")
        self.assertEqual(classify_report(mixed.encode())["classification"], "PARTIAL_SIGNATURE")

    def test_script_only_forgery_does_not_classify(self):
        marker = ("si_SatisfyConstraint_Fairy object_CarryWingProxy "
                  "'NoneType' object has no attribute 'attach_interaction' "
                  "satisfy_constraint_interaction.py")
        forged = ("<script>" + marker + "</script><p>unrelated</p>").encode()
        self.assertEqual(classify_report(forged)["classification"], "UNRELATED_OR_UNSUPPORTED")

    def test_current_or_missing_build_does_not_infer_upgrade_or_fix(self):
        newer = TRACE.replace("1.121.361.1020", "1.124.54.1030")
        self.assertEqual(classify_report(newer.encode())["related_ea_patch_comparison"], "SAME_OR_NEWER_THAN_DOCUMENTED_WING_PATCH")
        missing = TRACE.replace("1.121.361.1020", "VERSION_UNKNOWN")
        self.assertEqual(classify_report(missing.encode())["related_ea_patch_comparison"], "UNKNOWN")
        self.assertEqual(classify_report(missing.encode())["native_repair"], "HOLD_FOR_EXACT_BUILD_SOURCE_AND_DISPOSABLE_LAB")

    def test_declared_windows_1252_saved_report(self):
        body = ('<meta http-equiv="Content-Type" content="text/html; charset=windows-1252">'
                + TRACE + '<p>caf\u00e9</p>')
        result = classify_report(body.encode("cp1252"))
        self.assertEqual(result["classification"], "FAIRY_CARRY_PROXY_ATTACH_FAILURE")
        self.assertEqual(result["game_version"], "1.121.361.1020")

    def test_explicit_html_and_selected_single_root_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "input.html"
            path.write_text(TRACE, encoding="utf-8")
            self.assertEqual(triage_path(path)["zone_restore_stack"], "PRESENT")
            archive = Path(tmp) / "report.zip"
            with ZipFile(archive, "w") as zf:
                zf.writestr("Report.html", TRACE)
                zf.writestr("Report_files/asset.html", "fake")
            self.assertEqual(triage_path(archive)["classification"], "FAIRY_CARRY_PROXY_ATTACH_FAILURE")

    def test_ambiguous_zip_and_traversal_denied(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "report.zip"
            with ZipFile(p, "w") as zf:
                zf.writestr("a.html", TRACE)
                zf.writestr("b.html", TRACE)
            with self.assertRaisesRegex(FairyTriageError, "SINGLE_ROOT_HTML"):
                triage_path(p)
            with ZipFile(p, "w") as zf:
                zf.writestr("a.html", TRACE)
                zf.writestr("../evil.txt", "no")
            with self.assertRaisesRegex(FairyTriageError, "UNSAFE_ZIP_ENTRY"):
                triage_path(p)

    def test_bad_extension_and_size_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "report.exe"
            p.write_text(TRACE)
            with self.assertRaisesRegex(FairyTriageError, "REPORT_TYPE_UNSUPPORTED"):
                triage_path(p)
            q = Path(tmp) / "large.html"
            q.write_bytes(b"a" * (MAX_REPORT_BYTES + 1))
            with self.assertRaisesRegex(FairyTriageError, "REPORT_SIZE_OUT_OF_BOUNDS"):
                triage_path(q)

    def test_bad_zip_and_symlink_are_denied(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "broken.zip"
            p.write_bytes(b"not actually zip")
            with self.assertRaisesRegex(FairyTriageError, "REPORT_READ_FAILED"):
                triage_path(p)
            target = Path(tmp) / "target.html"
            target.write_text(TRACE)
            link = Path(tmp) / "link.html"
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                return
            with self.assertRaisesRegex(FairyTriageError, "EXPLICIT_REGULAR_REPORT_REQUIRED"):
                triage_path(link)


if __name__ == "__main__":
    unittest.main()
