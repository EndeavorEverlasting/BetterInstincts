"""Local privacy boundary for Claude and Git publication; logs reason codes only."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import PurePosixPath

class PrivacyViolation(ValueError):
    pass

PRIVATE_SEGMENTS = {
    "saves", "tray", "mods", "dist", "build", "operator-data", "operator_data",
    "operator-profile", "operator-profiles", "local-profile", "local-profiles",
    "private-profiles", "secrets", "credentials", "session-dumps",
}
PRIVATE_NAMES = {
    ".env", ".npmrc", ".pypirc", "id_rsa", "id_ed25519", "credentials.json",
    "service-account.json", "token.json", "settings.local.json", "settings.v1.json",
}
PRIVATE_SUFFIXES = (
    ".pem", ".p12", ".pfx", ".key", ".kdbx", ".sqlite", ".sqlite3",
    ".db", ".jsonl", ".har", ".save", ".ts4script", ".package",
)
SECRET_PATTERNS = (
    re.compile(rb"-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----"),
    re.compile(rb"\b(?:ghp_|gho_|ghu_|ghs_|ghr_|github_pat_)[A-Za-z0-9_]{12,}"),
    re.compile(rb"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{20,}"),
    re.compile(rb"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(rb"(?i)\b(?:api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|password)\s*[=:]\s*['\"]?([A-Za-z0-9_+./=\-]{12,})"),
    re.compile(rb"(?i)(?:[A-Z]:\\Users\\|/home/|/Users/)[A-Za-z0-9_. -]{2,}[/\\]"),
)
PLACEHOLDER = re.compile(rb"(?i)^(?:YOUR_|TEST_|EXAMPLE_|DUMMY_|REDACTED|PLACEHOLDER|CHANGEME|FAKE_|MOCK_|SYNTHETIC)")
MAX_TEXT_BYTES = 2_000_000
# Immutable Git blob IDs of already-tracked reviewed binary test fixtures.
# New or altered binary payloads require separate content review.
REVIEWED_BINARY_FIXTURES = {
    "tests/fixtures/scenery_focus/kingdom-x-region.png": "4c68849a0e3587259073e72967c525ff096db091",
    "tests/fixtures/scenery_focus/printwindow-black-synthetic.png": "320c3449e5f07848665bfa3dcbaaa8891a85e6eb",
    "tests/fixtures/scenery_focus/printwindow-white-synthetic.png": "280923e0133afd9cac47e35d384341817af8b7e3",
    "tests/fixtures/scenery_focus/sulani-travel-banner.png": "97d43c33c06d376f9ff7a5c96ed80a5a99d16712",
    "tests/fixtures/scenery_focus/travel-dialog-x-crop.png": "5bcc4df3e1e2913cf494c31d98cc23d5a8d94698",
}

def _reviewed_binary_fixture(path: str, data: bytes) -> bool:
    expected = REVIEWED_BINARY_FIXTURES.get(path)
    if expected is None or not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return False
    blob = b"blob " + str(len(data)).encode("ascii") + b"\x00" + data
    return hashlib.sha1(blob).hexdigest() == expected


PROTECTED_GUARD_FILES = {
    ".claude/settings.json", "scripts/privacy_guard.py",
    "scripts/check_tracked_assets.py", "contracts/privacy-sovereignty.v1.json",
    ".githooks/pre-commit", ".githooks/pre-push",
}

def path_problem(path: str) -> str | None:
    if not isinstance(path, str) or not path.strip() or "\x00" in path:
        return "INVALID_PATH"
    name = path.replace("\\", "/")
    if name.startswith("/") or re.match(r"^[A-Za-z]:/", name) or any(p == ".." for p in name.split("/")):
        return "OUTSIDE_REPOSITORY_PATH"
    parts = tuple(p.lower() for p in PurePosixPath(name).parts)
    if any(part in PRIVATE_SEGMENTS for part in parts):
        return "OPERATOR_PRIVATE_DIRECTORY"
    if len(parts) >= 2 and parts[0] == ".claude" and parts[1] in {"projects", "todos", "cache", "sessions"}:
        return "CLAUDE_SESSION_STORE"
    leaf = parts[-1]
    if leaf in PRIVATE_NAMES or leaf.startswith(".env.") or leaf.endswith(PRIVATE_SUFFIXES):
        return "OPERATOR_PRIVATE_FILE"
    return None

def content_problem(data: bytes) -> str | None:
    if len(data) > MAX_TEXT_BYTES:
        return "UNINSPECTED_OVERSIZE"
    if b"\x00" in data or data.startswith((b"\x89PNG", b"PK\x03\x04", b"%PDF-", b"\x1f\x8b")):
        return "UNINSPECTED_BINARY"
    for index, pattern in enumerate(SECRET_PATTERNS):
        match = pattern.search(data)
        if match:
            if index == 4 and PLACEHOLDER.match(match.group(1)):
                if any(not PLACEHOLDER.match(m.group(1)) for m in pattern.finditer(data)):
                    return "SECRET_VALUE_IN_SOURCE"
                continue
            return "SECRET_VALUE_IN_SOURCE" if index < 5 else "PERSONAL_HOST_PATH_IN_SOURCE"
    return None

def inspect(path: str, data: bytes) -> str | None:
    problem = path_problem(path)
    if problem is not None:
        return problem
    if _reviewed_binary_fixture(path, data):
        return None
    return content_problem(data)

def git(*args: str) -> bytes:
    cp = subprocess.run(["git", *args], capture_output=True, check=False)
    if cp.returncode:
        raise PrivacyViolation("GIT_READ_FAILED")
    return cp.stdout

def _paths(data: bytes) -> list[str]:
    try:
        return [p.decode("utf-8") for p in data.split(b"\0") if p]
    except UnicodeDecodeError as exc:
        raise PrivacyViolation("UNDECODABLE_GIT_PATH") from exc

def scan_blobs(records: list[tuple[str, bytes]]) -> int:
    count = 0
    for path, payload in records:
        if (problem := inspect(path, payload)) is not None:
            raise PrivacyViolation(problem)
        count += 1
    return count

def scan_staged() -> int:
    files = _paths(git("diff", "--cached", "--diff-filter=ACMRT", "--name-only", "-z"))
    return scan_blobs([(p, git("show", f":{p}")) for p in files])

def scan_tracked() -> int:
    files = _paths(git("ls-files", "-z"))
    return scan_blobs([(p, git("show", f":{p}")) for p in files])

def diagnose_tracked() -> dict[str, object]:
    """Bounded, pathless diagnostic for repository tracked-file classification."""
    paths = _paths(git("ls-files", "-z"))
    issues: list[dict[str, object]] = []
    count = 0
    for ordinal, path in enumerate(paths):
        if (reason := inspect(path, git("show", f":{path}"))) is not None:
            count += 1
            if len(issues) < 32:
                issues.append({"ordinal": ordinal, "reason": reason})
    return {
        "schema": "betterinstincts.privacy-tracked-diagnostic/v1",
        "result": "BLOCKED" if count else "PASS",
        "tracked_count": len(paths),
        "violation_count": count,
        "violations": issues,
        "truncated": count > len(issues),
    }


def scan_outgoing(push_lines: str | None = None) -> int:
    refs = []
    if push_lines is None:
        refs.append(("HEAD", None))
    else:
        for line in push_lines.splitlines():
            fields = line.split()
            if len(fields) != 4:
                raise PrivacyViolation("PUSH_REF_MALFORMED")
            local, remote = fields[1], fields[3]
            if set(local) == {"0"}:
                continue
            refs.append((local, remote if set(remote) != {"0"} else None))
    seen: set[str] = set()
    checked = 0
    for local, remote in refs:
        rev_args = ["rev-list", local, "--not", remote] if remote else ["rev-list", local, "--not", "--remotes"]
        commits = git(*rev_args).decode("ascii").splitlines()
        for commit in commits:
            if commit in seen:
                continue
            seen.add(commit)
            if content_problem(git("log", "-1", "--format=%B", commit)) is not None:
                raise PrivacyViolation("COMMIT_MESSAGE_PRIVATE_CONTENT")
            changed = _paths(git("diff-tree", "--root", "--no-commit-id", "--diff-filter=ACMRT", "--name-only", "-r", "-z", commit))
            checked += scan_blobs([(p, git("show", f"{commit}:{p}")) for p in changed])
    return checked

def scan_ci_range(base_sha: str | None) -> int:
    if not isinstance(base_sha, str) or not re.fullmatch(r"[0-9a-f]{40}", base_sha) or set(base_sha) == {"0"}:
        raise PrivacyViolation("CI_BASE_SHA_INVALID")
    return scan_outgoing(f"refs/heads/ci HEAD refs/heads/base {base_sha}")


def _deny(reason: str) -> int:
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": "PRIVACY_GUARD_DENY:" + reason,
    }}))
    return 0

def claude_hook(raw: str) -> int:
    try:
        event = json.loads(raw)
        tool = event.get("tool_name")
        details = event.get("tool_input")
        if not isinstance(details, dict) or not isinstance(tool, str):
            return _deny("INVALID_TOOL_INPUT")
        if tool in {"Read", "Grep", "Glob", "Write", "Edit", "MultiEdit", "NotebookEdit"}:
            write_tool = tool in {"Write", "Edit", "MultiEdit", "NotebookEdit"}
            path = details.get("file_path") or details.get("notebook_path") or details.get("path")
            if not isinstance(path, str):
                if tool in {"Grep", "Glob"} and path is None:
                    return 0  # Default repository discovery; ignored files remain excluded.
                return _deny("MISSING_WRITE_TARGET" if write_tool else "MISSING_READ_TARGET")
            normalized = path.replace("\\", "/")
            if normalized.startswith("/") or re.match(r"^[A-Za-z]:/", normalized):
                cwd = event.get("cwd", "")
                root = event.get("project_dir") or cwd
                if not isinstance(root, str) or not normalized.casefold().startswith(root.replace("\\", "/").rstrip("/").casefold() + "/"):
                    return _deny("OUTSIDE_REPOSITORY_PATH")
                normalized = normalized[len(root.replace("\\", "/").rstrip("/")) + 1:]
            if write_tool and normalized in PROTECTED_GUARD_FILES:
                return _deny("PROTECTED_GUARD_MUTATION")
            if (reason := path_problem(normalized)):
                return _deny(reason)
            if not write_tool and normalized.startswith(".git/"):
                return _deny("PRIVATE_GIT_INTERNALS")
            if write_tool:
                for value in (details.get("content"), details.get("new_string")):
                    if isinstance(value, str) and (reason := content_problem(value.encode("utf-8"))):
                        return _deny(reason)
        elif tool in {"Bash", "PowerShell"}:
            command = details.get("command")
            if not isinstance(command, str):
                return _deny("UNKNOWN_SHELL_INPUT")
            if re.search(r"(?i)(?:\.env\b|settings\.v1\.json|appdata[/\\]+local[/\\]+betterinstincts|[/\\]\.config[/\\]betterinstincts|\.claude[/\\]+(?:projects|sessions|cache))", command):
                return _deny("PRIVATE_PROFILE_SHELL_ACCESS")
            if re.search(r"(?i)\b(?:gh\s+(?:api|issue\s+create|pr\s+create)|curl\s+.*(?:--data|-d\s|-T\s|--upload-file)|invoke-restmethod|invoke-webrequest)\b", command):
                return _deny("DIRECT_PUBLICATION_REQUIRES_REVIEW")
            if re.search(r"(?i)\bgit\b[^\n;&|]*\bcommit\b", command):
                scan_staged()
            if re.search(r"(?i)\bgit\b[^\n;&|]*\bpush\b", command):
                scan_outgoing()
        return 0
    except (PrivacyViolation, UnicodeError, TypeError, ValueError, OSError):
        return _deny("PREFLIGHT_UNAVAILABLE_OR_UNSAFE")

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["staged", "tracked", "outgoing", "pre-push", "claude-hook", "ci-range", "diagnose-tracked"])
    parser.add_argument("--base-ref", default=None)
    args = parser.parse_args(argv)
    if args.mode == "claude-hook":
        return claude_hook(sys.stdin.read())
    if args.mode == "diagnose-tracked":
        try:
            result = diagnose_tracked()
            print(json.dumps(result, sort_keys=True, separators=(",", ":")))
            return 2 if result["violation_count"] else 0
        except (PrivacyViolation, UnicodeError, TypeError, ValueError, OSError):
            print("PRIVACY_GUARD_DENY:DIAGNOSTIC_UNAVAILABLE", file=sys.stderr)
            return 2
    try:
        n = {"staged": scan_staged, "tracked": scan_tracked, "outgoing": scan_outgoing}.get(args.mode)
        if args.mode == "pre-push":
            checked = scan_outgoing(sys.stdin.read())
        elif args.mode == "ci-range":
            checked = scan_ci_range(args.base_ref)
        else:
            checked = n()
        print(f"PRIVACY_GUARD_PASS blobs={checked}")
        return 0
    except (PrivacyViolation, UnicodeError, TypeError, ValueError, OSError) as exc:
        code = str(exc) if isinstance(exc, PrivacyViolation) else "PREFLIGHT_UNAVAILABLE"
        print("PRIVACY_GUARD_DENY:" + code, file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
