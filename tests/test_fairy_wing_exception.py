"""Reproducible read-only source diagnostics for Fairy wing proxy exception."""
from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from contextlib import redirect_stdout
from io import StringIO

from betterinstincts.fairy_wing_exception import (
    MAX_TEXT_BYTES, FairyWingExceptionError, classify_fairy_wing_exception,
)
from scripts.fairy_wing_exception import main, read_explicit_report

# Exact signature text transcribed from operator's 2026-12-12 screenshot.
SCREENSHOT = (
    "Possible Cause: satisfy_constraint_interaction\n"
    "Reason: si_SatisfyConstraint_Fairy on "
    "object_CarryWingProxy:0x04ae17a06e47803e: Error "
    "instantiating affordance: (AttributeError: 'NoneType' "
    "object has no attribute 'attach_interaction')"
)
GENERIC_MCCC = "LAST EXCEPTION CAUGHT BY MCCC. A script error has been logged."


def triage(text=SCREENSHOT, **kwargs):
    return classify_fairy_wing_exception(
        text, source=kwargs.pop("source", "SCREENSHOT_TRANSCRIPTION"), **kwargs,
    )


class FairyWingExceptionTests(unittest.TestCase):
    def test_exact_screenshot_classified_without_causal_blame(self):
        report = triage()
        self.assertEqual(report["state"], "FAIRY_WING_PROXY_EXCEPTION_MATCH")
        self.assertEqual(report["native_interaction"], "si_SatisfyConstraint_Fairy")
        self.assertEqual(report["object_class"], "object_CarryWingProxy")
        self.assertEqual(report["scoped_replay_hold_advisory"],
                         "FAIRY_WING_PROXY_ONLY")
        self.assertEqual(report["source_attribution"], "UNRESOLVED")
        self.assertFalse(report["mccc_attributed"])
        self.assertFalse(report["betterinstincts_attributed"])
        self.assertFalse(report["effect_authorized"])
        self.assertFalse(report["runtime_fix_applied"])
        self.assertNotIn("0x04ae17a06e47803e", json.dumps(report))

    def test_xml_escaped_quotation_survives(self):
        raw = (SCREENSHOT.replace("'NoneType'", "&#39;NoneType&#39;")
                         .replace("'attach_interaction'",
                                  "&apos;attach_interaction&apos;"))
        self.assertEqual(triage(raw)["state"], "FAIRY_WING_PROXY_EXCEPTION_MATCH")

    def test_build_label_does_not_certify_installed_patch(self):
        report = triage(game_build="1.130.84.1020")
        self.assertEqual(report["game_build_evidence"],
                         "UNVERIFIED_LABEL_NEEDS_HOST_READBACK")
        self.assertFalse(report["effect_authorized"])
        self.assertEqual(triage()["game_build_evidence"],
                         "UNKNOWN_INSTALLED_GAME_BUILD")

    def test_generic_alert_and_other_none_error_do_not_match(self):
        for sample in (
            GENERIC_MCCC,
            "AttributeError: 'NoneType' object has no attribute 'attach_interaction'",
            "si_SatisfyConstraint_Fairy object_CarryWingProxy Missing object",
            "si_SatisfyConstraint_Fairy object_Other: Error instantiating affordance: "
            "(AttributeError: 'NoneType' object has no attribute 'attach_interaction')",
            "si_SatisfyConstraint_Other on object_CarryWingProxy: Error "
            "instantiating affordance: (AttributeError: 'NoneType' "
            "object has no attribute 'attach_interaction')",
        ):
            with self.subTest(sample=sample):
                self.assertNotEqual(triage(sample)["state"],
                                    "FAIRY_WING_PROXY_EXCEPTION_MATCH")

    def test_multi_error_log_does_not_join_distant_frames(self):
        raw = ("si_SatisfyConstraint_Fairy object_CarryWingProxy " +
               ("unrelated stack frame " * 50) +
               "Error instantiating affordance: "
               "(AttributeError: 'NoneType' object has no attribute 'attach_interaction')")
        self.assertEqual(triage(raw)["state"],
                         "INCOMPLETE_WING_EXCEPTION_EVIDENCE")

    def test_only_scoped_holds_when_all_tokens_match(self):
        for raw in (GENERIC_MCCC,
                    "si_SatisfyConstraint_Fairy on object_CarryWingProxy"):
            report = triage(raw)
            self.assertIsNone(report["scoped_replay_hold_advisory"])
            self.assertFalse(report["effect_authorized"])
        self.assertIsNone(triage(GENERIC_MCCC)["native_interaction"])

    def test_invalid_source_build_or_size_blocks(self):
        cases = (
            dict(text=SCREENSHOT, source="MCCC_PROVED_FAULT"),
            dict(text=SCREENSHOT, source="SCREENSHOT_TRANSCRIPTION",
                 game_build="latest"),
            dict(text="x" * (MAX_TEXT_BYTES + 1),
                 source="SCREENSHOT_TRANSCRIPTION"),
        )
        for kwargs in cases:
            with self.subTest(case=kwargs.keys()), self.assertRaises(FairyWingExceptionError):
                classify_fairy_wing_exception(**kwargs)


class ReadOnlyCLI(unittest.TestCase):
    def test_exact_local_file_diagnostic_redacts_path_and_pointer(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / "Private LastException.txt"
            source.write_text(SCREENSHOT, encoding="utf-8")
            buffer = StringIO()
            with redirect_stdout(buffer):
                code = main(["--report", str(source), "--game-build", "1.130.84.1020"])
            self.assertEqual(code, 0)
            result = json.loads(buffer.getvalue())
            self.assertEqual(result["state"], "FAIRY_WING_PROXY_EXCEPTION_MATCH")
            self.assertNotIn(str(source), buffer.getvalue())
            self.assertNotIn("0x04ae17a06e47803e", buffer.getvalue())

    def test_missing_file_does_not_echo_sensitive_path(self):
        with TemporaryDirectory() as tmp:
            missing = Path(tmp) / "secret-person-name.txt"
            buffer = StringIO()
            with redirect_stdout(buffer):
                code = main(["--report", str(missing)])
            self.assertEqual(code, 2)
            self.assertNotIn("secret-person-name", buffer.getvalue())
            self.assertFalse(json.loads(buffer.getvalue())["effect_authorized"])

    def test_oversize_and_symlink_are_rejected(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / "large"
            source.write_bytes(b"x" * (MAX_TEXT_BYTES + 1))
            with self.assertRaises(FairyWingExceptionError):
                read_explicit_report(str(source))
            source.unlink()
            source.write_text("safe")
            link = Path(tmp) / "link"
            link.symlink_to(source)
            with self.assertRaises(FairyWingExceptionError):
                read_explicit_report(str(link))


if __name__ == "__main__":
    unittest.main()
