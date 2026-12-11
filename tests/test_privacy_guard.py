"""Synthetic privacy-boundary regressions. No actual credentials or identities."""
import contextlib
import io
import json
import unittest
from unittest.mock import patch

from scripts import privacy_guard as guard


class PrivacyGuardTests(unittest.TestCase):
    def test_sensitive_paths(self):
        for item in [".env", ".env.local", "settings.v1.json", ".claude/settings.local.json",
                     ".claude/projects/recent.jsonl", "saves/example.save", "local-profiles/preferences.json",
                     "operator-data/activity.json", "api.key", "profiles/secrets/token.json"]:
            with self.subTest(item=item):
                self.assertIsNotNone(guard.path_problem(item))

    def test_public_code_and_schema_allowed(self):
        for item in ["contracts/installation-profiles.v1.json", "tests/test_agent_context.py", ".claude/settings.json", "docs/PRIVACY_SOVEREIGNTY.md"]:
            with self.subTest(item=item):
                self.assertIsNone(guard.path_problem(item))
        self.assertIsNone(guard.content_problem(b'"api_key": "YOUR_TEST_TOKEN"'))

    def test_credential_values_blocked_without_leaking(self):
        cases = [
            b"-----BEGIN " + b"PRIVATE KEY-----\nEXAMPLE\n",
            b"token = " + b"ghp_" + b"A" * 24,
            b"api" + b"_key = '" + b"notAPlaceholderLookingLongSecret123'",
            b"C:" + b"\\Users\\SampleOperator\\AppData\\Local\\Example\\",
        ]
        for payload in cases:
            with self.subTest(payload_type=len(payload)):
                self.assertIsNotNone(guard.content_problem(payload))
                with self.assertRaises(guard.PrivacyViolation) as cm:
                    guard.scan_blobs([("docs/notes.txt", payload)])
                self.assertNotIn("SampleOperator", str(cm.exception))

    def test_binary_requires_reviewed_immutable_fixture(self):
        for name, data in [
            ("docs/notes.txt", b"\x00binary"),
            ("tests/fixtures/scenery_focus/kingdom-x-region.png", b"\x89PNG\r\n\x1a\n\x00tampered"),
            ("assets/new.png", b"\x89PNG\r\n\x1a\n\x00unknown"),
        ]:
            with self.subTest(category=len(name)):
                self.assertEqual("UNINSPECTED_BINARY", guard.inspect(name, data))

    def test_outgoing_commit_message_checked_without_echo(self):
        def fake_git(*args, **_):
            if args[0] == "rev-list":
                return b"a1\n"
            if args[0] == "log":
                return b"api" + b"_key = notAPlaceholderLongSyntheticValue123456"
            return b""
        with patch.object(guard, "git", side_effect=fake_git):
            with self.assertRaises(guard.PrivacyViolation) as cm:
                guard.scan_outgoing("refs/heads/topic a1 refs/heads/topic 0000000000000000")
        self.assertEqual("COMMIT_MESSAGE_PRIVATE_CONTENT", str(cm.exception))

    def test_ci_range_validates_sha_and_checks_range(self):
        for base in [None, "", "main", "0" * 40, "a" * 39, "A" * 40, "../HEAD"]:
            with self.subTest(candidate=base):
                with self.assertRaises(guard.PrivacyViolation):
                    guard.scan_ci_range(base)
        with patch.object(guard, "scan_outgoing", return_value=9) as outgoing:
            self.assertEqual(9, guard.scan_ci_range("a" * 40))
        outgoing.assert_called_once_with("refs/heads/ci HEAD refs/heads/base " + "a" * 40)

    def test_pathless_tracked_diagnostic_does_not_emit_values_or_paths(self):
        synthetic = b"api" + b"_key = notAPlaceholderLongSyntheticValue12345"
        def fake_git(*args, **_):
            if args[0] == "ls-files":
                return b"docs/harmless.txt\\0docs/synthetic-sensitive.txt\\0"
            if args[0] == "show":
                return synthetic if "sensitive" in args[1] else b"safe-fixture"
            return b""
        with patch.object(guard, "git", side_effect=fake_git):
            output = guard.diagnose_tracked()
        self.assertEqual("BLOCKED", output["result"])
        self.assertEqual(2, output["tracked_count"])
        self.assertEqual(1, output["violation_count"])
        self.assertEqual(1, output["violations"][0]["ordinal"])
        self.assertNotIn("notAPlaceholderLongSyntheticValue12345", json.dumps(output))
        self.assertNotIn("synthetic-sensitive.txt", json.dumps(output))

    def test_staged_blob_rejected(self):
        def fake_git(*args, **_):
            return b"settings.v1.json\0" if args[0] == "diff" else b'{"preferred_households":{"x":"y"}}'
        with patch.object(guard, "git", side_effect=fake_git):
            with self.assertRaises(guard.PrivacyViolation):
                guard.scan_staged()

    def test_outgoing_earlier_leak_even_when_later_deleted(self):
        def fake_git(*args, **_):
            if args[0] == "rev-list": return b"a1\na2\n"
            if args[0] == "diff-tree": return b"notes.txt\0" if args[-1] == "a1" else b""
            if args[0] == "show": return b"api" + b"_key = veryLongSyntheticSecretValue123"
            return b""
        with patch.object(guard, "git", side_effect=fake_git):
            with self.assertRaises(guard.PrivacyViolation):
                guard.scan_outgoing("refs/heads/topic a2 refs/heads/topic 00000000")

    def test_claude_write_and_shell_denial(self):
        for event in [
            {"tool_name":"Write","tool_input":{"file_path":".env","content":"sample"}},
            {"tool_name":"Bash","tool_input":{"command":"gh issue create --title sample"}},
            {"tool_name":"Write","tool_input":{"file_path":"/outside/settings.json","content":"safe"},"cwd":"/project"},
            {"tool_name":"Edit","tool_input":{"file_path":"src/x.py","new_string":"password" + " = abcdefghijklmn"}},
        ]:
            with self.subTest(tool=event["tool_name"]):
                out=io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(0,guard.claude_hook(json.dumps(event)))
                self.assertIn('"permissionDecision": "deny"',out.getvalue())
        out=io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(0,guard.claude_hook(json.dumps({"tool_name":"Write","tool_input":{"file_path":"src/mod.py","content":"print('safe')"}})))
        self.assertEqual("",out.getvalue())

    def test_claude_private_reads_denied_but_source_read_permitted(self):
        for event in [
            {"tool_name":"Read","tool_input":{"file_path":".env"}},
            {"tool_name":"Read","tool_input":{"file_path":"settings.v1.json"}},
            {"tool_name":"Read","tool_input":{"file_path":"/outside/operator-profile.json"},"cwd":"/project"},
            {"tool_name":"Grep","tool_input":{"path":"operator-data","pattern":"example"}},
            {"tool_name":"Bash","tool_input":{"command":"type .env"}},
            {"tool_name":"Bash","tool_input":{"command":"Get-Content settings.v1.json"}},
        ]:
            with self.subTest(tool=event["tool_name"]):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(0, guard.claude_hook(json.dumps(event)))
                self.assertIn('"permissionDecision": "deny"', out.getvalue())
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(0, guard.claude_hook(json.dumps(
                {"tool_name":"Read","tool_input":{"file_path":"docs/ONTOLOGY.md"}})))
        self.assertEqual("", out.getvalue())

    def test_failed_git_preflight_denies(self):
        with patch.object(guard,"scan_outgoing",side_effect=guard.PrivacyViolation("SECRET_VALUE_IN_SOURCE")):
            output=io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(0,guard.claude_hook(json.dumps({"tool_name":"Bash","tool_input":{"command":"git push origin branch"}})))
            self.assertIn("PRIVACY_GUARD_DENY",output.getvalue())


if __name__ == "__main__":
    unittest.main()
