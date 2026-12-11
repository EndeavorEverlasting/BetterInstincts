"""Deterministic privacy-certification tools for BetterInstincts agents.

No user-profile data, network calls or model inference. Output is a bounded,
public-safe status report composed of fixed enum values and integer counts.
A source canary never attests that Claude/Windows settings are loaded.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
from pathlib import Path
import subprocess
import time
import sys
from typing import Any

from scripts import privacy_guard as guard

MANDATORY_TOOLS = frozenset({
    "Read", "Grep", "Glob", "Write", "Edit", "MultiEdit", "NotebookEdit", "Bash", "PowerShell",
})
HOOK_COMMAND = "python -m scripts.privacy_guard claude-hook"
REQUIRED_FILES = (
    "CLAUDE.md", "AGENTS.md", "scripts/privacy_guard.py",
    "scripts/check_tracked_assets.py", ".githooks/pre-commit",
    ".githooks/pre-push", "contracts/privacy-sovereignty.v1.json",
    ".claude/settings.json", "docs/PRIVACY_SOVEREIGNTY.md",
)
ALLOWED_RECEIPT_FIELDS: dict[str, tuple[Any, ...] | type] = {
    "phase": ("SOURCE", "HOST", "GAMEPLAY"),
    "outcome": ("PASS", "DENY", "BLOCKED", "UNVERIFIED"),
    "scope": ("SYNTHETIC_PRIVACY_CANARY", "SOURCE_PUBLICATION", "LOCAL_HOOK_CHECK"),
    "privacy": ("NO_PERSONAL_DATA_USED", "LOCAL_ONLY", "UNKNOWN"),
    "checked": int,
    "passed": int,
}


class CertificationError(ValueError):
    """Non-sensitive error code only, never include provider payloads."""


def _run_git(root: Path, *argv: str) -> str | None:
    try:
        p = subprocess.run(["git", *argv], cwd=root, capture_output=True,
                           check=False, timeout=8, text=True)
    except (OSError, subprocess.TimeoutExpired, UnicodeError):
        return None
    return p.stdout.strip() if p.returncode == 0 else None


def _hook_handler_matches(handler: dict) -> bool:
    if handler.get("type") != "command":
        return False
    command = handler.get("command")
    args = handler.get("args")
    if command == HOOK_COMMAND and args is None:
        return True
    return command in {"python", "python3", "py"} and args == ["-m", "scripts.privacy_guard", "claude-hook"]


def settings_check(root: Path) -> tuple[bool, str]:
    """Source shape only. A project settings file is not runtime activation."""
    try:
        raw = (root / ".claude/settings.json").read_bytes()
        if len(raw) > 65536:
            return False, "SETTINGS_UNINSPECTED_OVERSIZE"
        obj = json.loads(raw)
        entries = obj.get("hooks", {}).get("PreToolUse", [])
        covered: set[str] = set()
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            matcher = entry.get("matcher", "")
            if not isinstance(matcher, str):
                continue
            if matcher == "*":
                matched = MANDATORY_TOOLS
            else:
                matched = frozenset(matcher.split("|")) & MANDATORY_TOOLS
            if any(_hook_handler_matches(x) and x.get("onFailure") == "block"
                   for x in entry.get("hooks", []) if isinstance(x, dict)):
                covered.update(matched)
        if MANDATORY_TOOLS - covered:
            return False, "CLAUDE_HOOK_TOOLS_UNCOVERED_OR_NONBLOCKING"
        return True, "CLAUDE_PROJECT_CONFIG_VALID_NOT_ACTIVE"
    except (OSError, UnicodeError, json.JSONDecodeError, TypeError, AttributeError):
        return False, "CLAUDE_PROJECT_CONFIG_UNREADABLE"


def doctor(root: Path) -> dict[str, object]:
    """Read only. Statuses deliberately exclude path, username, branch, etc."""
    missing = sum(1 for f in REQUIRED_FILES if not (root / f).is_file())
    settings_ok, config_code = settings_check(root)
    hooks_path = _run_git(root, "config", "--local", "--get", "core.hooksPath")
    branch = _run_git(root, "branch", "--show-current")
    if hooks_path is None:
        git_hook_code = "GIT_HOOKS_NOT_INSTALLED"
    elif hooks_path.replace("\\", "/").rstrip("/") == ".githooks":
        git_hook_code = "GIT_HOOKS_CONFIGURED_NOT_EXECUTED"
    else:
        git_hook_code = "GIT_HOOKS_UNEXPECTED_LOCATION"
    next_gate = (
        "RECOVER_REQUIRED_SOURCE" if missing else
        "REPAIR_PROJECT_HOOK_SOURCE" if not settings_ok else
        "INSTALL_LOCAL_GIT_HOOKS" if git_hook_code != "GIT_HOOKS_CONFIGURED_NOT_EXECUTED" else
        "ISOLATE_FEATURE_BRANCH" if not branch or branch in {"main", "master"} else
        "RUN_SYNTHETIC_CANARY_AND_OBSERVE_HOST"
    )
    return {
        "schema": "betterinstincts.privacy-certification-status/v1",
        "next_gate": next_gate,
        "source": "PASS" if not missing and settings_ok else "BLOCKED",
        "source_files_missing_count": missing,
        "project_hook_source": config_code,
        "git_hooks": git_hook_code,
        "branch": "FEATURE" if branch and branch not in {"main", "master"} else "MAIN_OR_UNKNOWN",
        "claude_host": "NOT_OBSERVED",
        "gameplay": "NOT_OBSERVED",
    }


def _hook_decision(event: dict) -> bool:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = guard.claude_hook(json.dumps(event, separators=(",", ":")))
    out = buf.getvalue()
    return rc == 0 and '"permissionDecision": "deny"' in out


def synthetic_canary() -> dict[str, object]:
    """No filesystem mutation and no personal values; no live-Claude claim."""
    cases = [
        ("block_private_read", _hook_decision({"tool_name": "Read", "tool_input": {"file_path": ".env"}}), True),
        ("block_private_write", _hook_decision({"tool_name": "Write", "tool_input": {"file_path": "operator-data/session.json", "content": "synthetic"}}), True),
        ("block_secret_value", guard.content_problem(b"api" + b"_key = 'notAPlaceholderLongSyntheticValue12345'") is not None, True),
        ("block_publication_command", _hook_decision({"tool_name": "Bash", "tool_input": {"command": "gh api repos/example/example/issues"}}), True),
        ("allow_safe_read", _hook_decision({"tool_name": "Read", "tool_input": {"file_path": "docs/ONTOLOGY.md"}}), False),
        ("allow_schema", guard.inspect("contracts/installation-profiles.v1.json", b'{"default":false}') is None, True),
    ]
    passed = sum(actual == expected for _, actual, expected in cases)
    return {
        "schema": "betterinstincts.privacy-certification-status/v1",
        "scope": "SYNTHETIC_PRIVACY_CANARY",
        "result": "PASS" if passed == len(cases) else "BLOCKED",
        "passed": passed, "checked": len(cases),
        "claude_host": "NOT_OBSERVED", "gameplay": "NOT_OBSERVED",
    }


def benchmark(iterations: int = 20) -> dict[str, object]:
    """Measure only in-process synthetic canaries, not the model or game host."""
    if type(iterations) is not int or not 1 <= iterations <= 100:
        raise CertificationError("BENCHMARK_ITERATIONS_INVALID")
    elapsed = []
    for _ in range(iterations):
        started = time.perf_counter_ns()
        result = synthetic_canary()
        elapsed.append(max(0, (time.perf_counter_ns() - started) // 1000))
        if result["result"] != "PASS":
            raise CertificationError("SYNTHETIC_CANARY_FAILED")
    samples = sorted(elapsed)
    def percentile(pct: int) -> int:
        index = max(0, (len(samples) * pct + 99) // 100 - 1)
        return samples[index]
    return {
        "schema": "betterinstincts.privacy-certification-status/v1",
        "scope": "SYNTHETIC_CANARY_BENCHMARK",
        "result": "PASS", "iterations": iterations,
        "p50_us": percentile(50), "p95_us": percentile(95), "p99_us": percentile(99),
        "claude_host": "NOT_OBSERVED", "gameplay": "NOT_OBSERVED",
    }


def preflight(root: Path) -> dict[str, object]:
    """One read-only agent entrypoint. Not a substitute for live host proof."""
    health = doctor(root)
    if health["source"] != "PASS" or health["git_hooks"] != "GIT_HOOKS_CONFIGURED_NOT_EXECUTED" or health["branch"] != "FEATURE":
        return {
            "schema": "betterinstincts.privacy-certification-status/v1",
            "result": "BLOCKED", "next_gate": health["next_gate"],
            "claude_host": "NOT_OBSERVED", "gameplay": "NOT_OBSERVED",
        }
    canary = synthetic_canary()
    if canary["result"] != "PASS":
        return {
            "schema": "betterinstincts.privacy-certification-status/v1",
            "result": "BLOCKED", "next_gate": "REPAIR_SYNTHETIC_GUARD",
            "claude_host": "NOT_OBSERVED", "gameplay": "NOT_OBSERVED",
        }
    try:
        scanned = guard.scan_tracked() + guard.scan_staged() + guard.scan_outgoing()
    except (guard.PrivacyViolation, OSError, ValueError, UnicodeError):
        return {
            "schema": "betterinstincts.privacy-certification-status/v1",
            "result": "BLOCKED", "next_gate": "REVIEW_PRIVATE_PUBLICATION_BLOCK",
            "claude_host": "NOT_OBSERVED", "gameplay": "NOT_OBSERVED",
        }
    return {
        "schema": "betterinstincts.privacy-certification-status/v1",
        "result": "PASS", "scope": "SOURCE_PREPUBLICATION",
        "checked": scanned + canary["checked"],
        "next_gate": "VERIFY_ACTUAL_CLAUDE_HOOK_AND_HOST",
        "claude_host": "NOT_OBSERVED", "gameplay": "NOT_OBSERVED",
    }


def validate_public_receipt(payload: object) -> dict:
    """Only a controlled schema can cross into public issue/PR/CI outputs."""
    if not isinstance(payload, dict) or set(payload) != set(ALLOWED_RECEIPT_FIELDS):
        raise CertificationError("RECEIPT_FIELDS_NOT_ALLOWLISTED")
    for key, allowed in ALLOWED_RECEIPT_FIELDS.items():
        value = payload[key]
        if allowed is int:
            if type(value) is not int or not 0 <= value <= 100000:
                raise CertificationError("RECEIPT_COUNT_INVALID")
        elif not isinstance(value, str) or value not in allowed:
            raise CertificationError("RECEIPT_VALUE_NOT_ALLOWLISTED")
    if payload["passed"] > payload["checked"]:
        raise CertificationError("RECEIPT_COUNT_INCONSISTENT")
    if payload["outcome"] == "PASS" and payload["checked"] == 0:
        raise CertificationError("RECEIPT_EMPTY_PASS")
    if payload["outcome"] == "PASS" and payload["checked"] != payload["passed"]:
        raise CertificationError("RECEIPT_PASS_WITH_FAILURES")
    if payload["phase"] == "HOST" and payload["outcome"] == "PASS":
        raise CertificationError("HOST_ATTESTATION_REQUIRES_INDEPENDENT_PROVIDER")
    if payload["phase"] == "GAMEPLAY" and payload["outcome"] == "PASS":
        raise CertificationError("GAMEPLAY_ATTESTATION_REQUIRES_INDEPENDENT_GAME")
    return payload.copy()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("operation", choices=("doctor", "canary", "publication", "receipt", "benchmark", "preflight"))
    p.add_argument("--receipt-file", default=None)
    p.add_argument("--iterations", type=int, default=20)
    args = p.parse_args(argv)
    try:
        if args.operation == "doctor":
            result = doctor(Path(__file__).resolve().parents[1])
        elif args.operation == "canary":
            result = synthetic_canary()
        elif args.operation == "benchmark":
            result = benchmark(args.iterations)
        elif args.operation == "preflight":
            result = preflight(Path(__file__).resolve().parents[1])
        elif args.operation == "publication":
            if args.receipt_file:
                raise CertificationError("UNEXPECTED_RECEIPT_FILE")
            checked = guard.scan_tracked() + guard.scan_staged() + guard.scan_outgoing()
            result = {"schema": "betterinstincts.privacy-certification-status/v1",
                      "scope": "SOURCE_PUBLICATION", "result": "PASS", "checked": checked,
                      "claude_host": "NOT_OBSERVED", "gameplay": "NOT_OBSERVED"}
        else:
            if not args.receipt_file:
                raise CertificationError("RECEIPT_FILE_REQUIRED")
            path = Path(args.receipt_file)
            if not path.is_file() or path.stat().st_size > 4096:
                raise CertificationError("RECEIPT_UNAVAILABLE_OR_OVERSIZE")
            result = validate_public_receipt(json.loads(path.read_text(encoding="utf-8")))
        print(json.dumps(result, sort_keys=True, separators=(",", ":")))
        if result.get("result") == "BLOCKED" or result.get("source") == "BLOCKED":
            return 2
        return 0
    except (CertificationError, guard.PrivacyViolation, OSError, ValueError, TypeError, UnicodeError):
        print("PRIVACY_CERT_BLOCKED:PREFLIGHT_FAILED", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
