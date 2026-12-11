"""Synthetic-only regression checks for deterministic agent certification tools."""
import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import privacy_certification as cert
from scripts import privacy_guard as guard


class PrivacyCertificationTests(unittest.TestCase):
    def test_canaries_are_bounded_synthetic(self):
        result = cert.synthetic_canary()
        self.assertEqual(result["result"], "PASS")
        self.assertEqual(result["passed"], result["checked"])
        self.assertEqual(result["claude_host"], "NOT_OBSERVED")

    def test_config_requires_coverage_and_failure_block(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d) / ".claude"
            folder.mkdir()
            config = {"hooks": {"PreToolUse": [{"matcher": "Read|Grep|Glob|Write|Edit|MultiEdit|NotebookEdit|Bash|PowerShell", "hooks": [{"type": "command", "command": cert.HOOK_COMMAND, "onFailure": "block"}]}]}}
            (folder / "settings.json").write_text(json.dumps(config))
            self.assertTrue(cert.settings_check(Path(d))[0])
            config["hooks"]["PreToolUse"][0]["hooks"][0].pop("onFailure")
            (folder / "settings.json").write_text(json.dumps(config))
            self.assertFalse(cert.settings_check(Path(d))[0])
            config["hooks"]["PreToolUse"][0]["hooks"][0]["onFailure"] = "block"
            config["hooks"]["PreToolUse"][0]["matcher"] = "Bash"
            (folder / "settings.json").write_text(json.dumps(config))
            self.assertFalse(cert.settings_check(Path(d))[0])

    def test_doctor_is_status_only_and_does_not_claim_host(self):
        with tempfile.TemporaryDirectory() as d:
            with patch.object(cert, "_run_git", return_value=None):
                out = cert.doctor(Path(d))
            self.assertEqual(out["source"], "BLOCKED")
            self.assertEqual(out["next_gate"], "RECOVER_REQUIRED_SOURCE")
            self.assertEqual(out["claude_host"], "NOT_OBSERVED")
            self.assertNotIn(str(d), json.dumps(out))

    def test_benchmark_is_bounded_and_does_not_claim_host(self):
        result = cert.benchmark(4)
        self.assertEqual("PASS", result["result"])
        self.assertEqual(4, result["iterations"])
        self.assertLessEqual(result["p50_us"], result["p95_us"])
        self.assertLessEqual(result["p95_us"], result["p99_us"])
        self.assertEqual("NOT_OBSERVED", result["claude_host"])
        for invalid in (0, 101, True, "20"):
            with self.assertRaises(cert.CertificationError):
                cert.benchmark(invalid)

    def test_composed_preflight_requires_installed_git_hooks_and_feature_branch(self):
        good = {"source": "PASS", "git_hooks": "GIT_HOOKS_CONFIGURED_NOT_EXECUTED",
                "branch": "FEATURE", "next_gate": "RUN_SYNTHETIC_CANARY_AND_OBSERVE_HOST"}
        with patch.object(cert, "doctor", return_value={**good, "git_hooks": "GIT_HOOKS_NOT_INSTALLED", "next_gate": "INSTALL_LOCAL_GIT_HOOKS"}):
            result = cert.preflight(Path("."))
        self.assertEqual("BLOCKED", result["result"])
        self.assertEqual("INSTALL_LOCAL_GIT_HOOKS", result["next_gate"])
        with patch.object(cert, "doctor", return_value=good), \
             patch.object(guard, "scan_tracked", return_value=5), \
             patch.object(guard, "scan_staged", return_value=2), \
             patch.object(guard, "scan_outgoing", return_value=1):
            result = cert.preflight(Path("."))
        self.assertEqual("PASS", result["result"])
        self.assertEqual(14, result["checked"])
        self.assertEqual("NOT_OBSERVED", result["claude_host"])
        self.assertEqual("VERIFY_ACTUAL_CLAUDE_HOOK_AND_HOST", result["next_gate"])

    def test_composed_preflight_does_not_publish_failed_scanner_details(self):
        good = {"source": "PASS", "git_hooks": "GIT_HOOKS_CONFIGURED_NOT_EXECUTED",
                "branch": "FEATURE", "next_gate": "RUN_SYNTHETIC_CANARY_AND_OBSERVE_HOST"}
        with patch.object(cert, "doctor", return_value=good), \
             patch.object(guard, "scan_tracked", side_effect=guard.PrivacyViolation("SYNTHETIC_SECRET_EXAMPLE")):
            result = cert.preflight(Path("."))
        self.assertEqual("BLOCKED", result["result"])
        self.assertNotIn("SYNTHETIC_SECRET_EXAMPLE", json.dumps(result))
        self.assertEqual("REVIEW_PRIVATE_PUBLICATION_BLOCK", result["next_gate"])

    def test_receipt_only_enum_and_counts(self):
        good = {"phase": "SOURCE", "outcome": "PASS", "scope": "SYNTHETIC_PRIVACY_CANARY", "privacy": "NO_PERSONAL_DATA_USED", "checked": 6, "passed": 6}
        self.assertEqual(cert.validate_public_receipt(good), good)
        for changes in [{"operator": "SENSITIVE_VALUE"}, {"passed": 7}, {"checked": True}, {"checked": 0, "passed": 0}, {"outcome": "UNKNOWN_DATA"}, {"phase": "HOST"}]:
            attempt = dict(good, **changes)
            with self.subTest(changes=changes):
                with self.assertRaises(cert.CertificationError):
                    cert.validate_public_receipt(attempt)
        self.assertNotIn("SENSITIVE_VALUE", json.dumps(cert.synthetic_canary()))

    def test_cli_canary_and_doctor_never_echo_private_content(self):
        b = io.StringIO()
        with contextlib.redirect_stdout(b):
            result = cert.main(["canary"])
        self.assertEqual(result, 0)
        j = json.loads(b.getvalue())
        self.assertEqual(j["result"], "PASS")
        self.assertEqual(j["claude_host"], "NOT_OBSERVED")

    def test_publication_propagates_scanner_failure_without_exposure(self):
        s = io.StringIO()
        with patch.object(guard, "scan_tracked", side_effect=guard.PrivacyViolation("SECRET_VALUE_IN_SOURCE")), contextlib.redirect_stderr(s):
            rc = cert.main(["publication"])
        self.assertEqual(rc, 2)
        self.assertNotIn("SECRET_VALUE_IN_SOURCE", s.getvalue())

    def test_public_receipt_file_with_extra_data_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "input.json"
            target.write_text('{"phase":"SOURCE","outcome":"PASS","scope":"SYNTHETIC_PRIVACY_CANARY","privacy":"NO_PERSONAL_DATA_USED","checked":1,"passed":1,"name":"SENSITIVE_VALUE"}')
            s = io.StringIO()
            with contextlib.redirect_stderr(s):
                rc = cert.main(["receipt", "--receipt-file", str(target)])
            self.assertEqual(rc, 2)
            self.assertNotIn("SENSITIVE_VALUE", s.getvalue())


if __name__ == "__main__":
    unittest.main()
