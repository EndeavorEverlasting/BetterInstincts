#!/usr/bin/env python3
"""Cursor project pre-effect guard for operator desktop and saved data.

This is a project hook, not a Windows security boundary. Never changes
services, HID devices, input settings, game state, or OS files itself.
No prompt/body/file contents are logged. All decisions are side-effect free.
"""
from __future__ import annotations

import json
import ntpath
import os
from pathlib import Path
import re
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
MAX_PAYLOAD = 65536
MAX_COMMAND = 8192

# Allow only immutable read-only shell diagnostics. Running Python from a
# mutable checkout (even via unittest) can execute arbitrary agent-edited
# code on the operator's host; use isolated CI or operator-approved sandbox.
SAFE_SHELL = (
    re.compile(r"git\s+status(?:\s+(?:--short|--porcelain(?:=v[12])?|--branch))*", re.I),
    re.compile(r"git\s+diff(?:\s+(?:--check|--stat|--name-only|--cached|--staged))*", re.I),
    re.compile(r"git\s+log(?:\s+(?:--oneline|--stat|--decorate|-n\s+[1-9][0-9]?))*", re.I),
    re.compile(r"git\s+rev-parse\s+(?:HEAD|--show-toplevel|--abbrev-ref\s+HEAD)", re.I),
    re.compile(r"git\s+branch\s+--show-current", re.I),
    re.compile(r"git\s+ls-files", re.I),
    re.compile(r"(?:pwd|ls|dir|Get-Location)", re.I),
)

# Agent cannot remove its own policy through ordinary project Write tools.
POLICY_FILES = {
    "agents.md",
    ".cursor/hooks.json",
    ".cursor/hooks/operator_boundary.py",
    "contracts/operator-desktop-boundary.v1.json",
    "contracts/peripheral-authority.v1.json",
    "contracts/ontology.v1.json",
    "contracts/effect-authority.v1.json",
    "contracts/human-first-harness.v1.json",
    "docs/agent_operating_rules.md",
    "docs/doctrine.md",
    "scripts/check_peripheral_boundary.py",
    "scripts/check_human_sovereignty.py",
    "scripts/check_ontology.py",
    "tests/test_operator_boundary.py",
    "tests/test_peripheral_boundary.py",
}


def _decision(allowed: bool, reason: str) -> dict[str, str]:
    if allowed:
        return {"permission": "allow"}
    msg = ("OPERATOR_DESKTOP_BOUNDARY:" + reason + ". Agent action denied; "
           "use an independently reviewed scope and operator-controlled "
           "execution path. Never reset input devices or mutate saves to fix capture.")
    return {"permission": "deny", "user_message": msg, "agent_message": msg}


# Bounded, standing operator authorization. These are project-owned entrypoints,
# not arbitrary shell, OS repair, or authority to overwrite a personal save.
PY_MODULE = r"(?:py(?:\.exe)?\s+-3|python(?:\.exe)?)\s+-m\s+"
PATH_ARG = r'(?:[\w./:\\-]+|"[\w./:\\ -]+")'
ENTRYPOINTS = (
    # Game-independent emergency controls: reviewed literal entrypoints only.
    # Reset uses standing operator delegation via the reviewed CLI flag,
    # with no TTY/typed-phrase request, AND two fresh matching Windows inventories.
    re.compile(r"(?:cmd(?:\.exe)?\s+/c\s+)?(?:\.[\\/])?Stop-BetterInstincts-Automation\.cmd", re.I),
    re.compile(r"(?:pwsh(?:\.exe)?|powershell(?:\.exe)?)\s+-NoProfile\s+-NonInteractive\s+-File\s+(?:\.[\\/])?Stop-BetterInstincts-Automation\.ps1", re.I),
    re.compile(PY_MODULE + r"scripts\.activity_control\s+status", re.I),
    re.compile(PY_MODULE + r"scripts\.activity_control\s+stop(?:\s+--reason\s+(?:OPERATOR_REQUEST|SPAWN_STORM|PROCESS_INVENTORY_UNTRUSTWORTHY|AUTOMATION_FAILURE))?", re.I),
    re.compile(r"(?:cmd(?:\.exe)?\s+/c\s+)?(?:\.[\\/])?Start-BetterInstincts-Production-Hour\.cmd(?:\s+--print-handoff)?", re.I),
    re.compile(PY_MODULE + r"scripts\.production_hour_certification(?:\s+--print-handoff)?", re.I),
    re.compile(PY_MODULE + r"scripts\.play\s+--profile-launch\s+--json", re.I),
    re.compile(PY_MODULE + r"scripts\.production_lifecycle\s+--receipt\s+" + PATH_ARG, re.I),
    re.compile(PY_MODULE + r"scripts\.production_native_catalog\s+--run-id\s+[\w-]+\s+--context\s+" + PATH_ARG, re.I),
    re.compile(PY_MODULE + r"scripts\.production_graceful_exit\s+--receipt\s+" + PATH_ARG + r"\s+--catalog\s+" + PATH_ARG + r"\s+--execute", re.I),
    re.compile(PY_MODULE + r"scripts\.semantic_preflight\s+--consultation\s+contracts/consultations/[\w.-]+\.json\s+--operation\s+repo_mutation(?:\s+--file\s+[\w./-]+)+", re.I),
    re.compile(PY_MODULE + r"(?:scripts\.check_ontology|scripts\.validate_doctrine|scripts\.check_human_sovereignty)(?:\s+--base-ref\s+[0-9a-f]{40})?", re.I),
    re.compile(PY_MODULE + r"unittest\s+discover\s+-s\s+tests\s+-v", re.I),
    re.compile(PY_MODULE + r"unittest(?:\s+tests\.[A-Za-z_][\w.]*)+\s+-v", re.I),
)


# These literal entrypoints remain usable while OFF, including a repeated
# STOP. The separate human-owned Start .cmd is intentionally NOT on this list.
STOP_ONLY = ENTRYPOINTS[:4]


def _stop_latched(root: str | Path) -> bool:
    """Early admission: shared Windows user STOP plus legacy local STOP."""
    if os.environ.get("BETTERINSTINCTS_STOP") == "1":
        return True
    targets = [Path(root) / "dist" / "game-host" / "activity-stop.v1.json"]
    if sys.platform == "win32" and os.environ.get("LOCALAPPDATA"):
        targets.insert(0, Path(os.environ["LOCALAPPDATA"]) / "BetterInstincts"
                       / "control" / "activity-stop.v1.json")
    try:
        return any(t.parent.is_symlink() or t.parent.parent.is_symlink()
                   or t.is_symlink() or t.exists() for t in targets)
    except OSError:
        return True


def _while_stopped(command: Any) -> dict[str, str]:
    if isinstance(command, str) and any(p.fullmatch(command.strip()) for p in STOP_ONLY):
        return _decision(True, "STOP_OR_STATUS_WHILE_OFF")
    return _decision(False, "AUTOMATION_OFF_OPERATOR_ONLY_REARM")


def _feature_branch() -> bool:
    """No automatic commit/push on main, detached HEAD, or unknown checkout."""
    import subprocess
    try:
        result = subprocess.run(
            ["git", "symbolic-ref", "--quiet", "--short", "HEAD"],
            cwd=ROOT, capture_output=True, text=True, timeout=2, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    name = result.stdout.strip()
    return (result.returncode == 0 and name not in {"main", "master"}
            and bool(re.fullmatch(r"[A-Za-z0-9._/-]+", name)))


def _git_query(*args: str) -> tuple[int, str]:
    """Read-only bounded Git probe; failure never grants a branch transition."""
    import subprocess
    try:
        result = subprocess.run(
            ["git", *args], cwd=ROOT, capture_output=True, text=True,
            timeout=3, check=False,
        )
        return result.returncode, result.stdout
    except (OSError, subprocess.TimeoutExpired):
        return 1, ""


def _reviewed_switch(branch: str) -> bool:
    """Permit only fetched origin feature branches from a clean tracked checkout.

    Git still refuses to overwrite conflicting untracked files. The project
    guard never stashes, resets, force-checks-out, or silently changes main.
    """
    if not re.fullmatch(r"(?:feat|fix|chore|test|sprint)/[A-Za-z0-9][A-Za-z0-9._/-]{0,140}", branch):
        return False
    if ".." in branch or "//" in branch or branch.endswith(("/", ".lock")):
        return False
    if any(part.startswith(".") or part.endswith(".") for part in branch.split("/")):
        return False
    code, changes = _git_query("status", "--porcelain", "--untracked-files=no")
    if code != 0 or changes.strip():
        return False
    code, _ = _git_query("show-ref", "--verify", "--quiet", "refs/remotes/origin/" + branch)
    return code == 0


def _branch_git(command: str) -> dict[str, str] | None:
    # Git mutations are allowed on branches only. Remote merge eligibility
    # still requires same-revision host evidence and actual provider rules.
    if command.lower() in ("git fetch origin", "git fetch --prune origin",
                           "git pull --ff-only origin main"):
        return _decision(True, "REVIEWED_GIT_SYNC")
    switch = re.fullmatch(r"git\s+switch\s+((?:feat|fix|chore|test|sprint)/[A-Za-z0-9._/-]+)", command, re.I)
    if switch:
        permitted = _reviewed_switch(switch.group(1))
        return _decision(permitted, "REVIEWED_CLEAN_REMOTE_BRANCH_SWITCH" if permitted
                         else "BRANCH_SWITCH_REQUIRES_CLEAN_FETCHED_ORIGIN")
    if not _feature_branch():
        return None
    if re.fullmatch(r"git\s+add\s+--\s+[\w./-]+(?:\s+[\w./-]+)*", command, re.I):
        paths = command.split()[3:]
        if all(_scope(p, ROOT)[0] for p in paths):
            return _decision(True, "FEATURE_BRANCH_STAGE")
    if re.fullmatch(r'git\s+commit\s+-m\s+"[A-Za-z0-9 ,.:_\-/]{1,180}"', command, re.I):
        return _decision(True, "FEATURE_BRANCH_COMMIT")
    if re.fullmatch(r"git\s+push\s+(?:-u\s+|--set-upstream\s+)?origin\s+HEAD", command, re.I):
        return _decision(True, "FEATURE_BRANCH_PUSH")
    if re.fullmatch(r"git\s+merge\s+--no-ff\s+origin/main", command, re.I):
        return _decision(True, "FEATURE_BRANCH_MAIN_INTEGRATION")
    return None


def _safe_shell(command: Any) -> dict[str, str]:
    if not isinstance(command, str) or not command.strip() or len(command) > MAX_COMMAND:
        return _decision(False, "MISSING_OR_OVERSIZED_COMMAND")
    cmd = command.strip()
    if any(c in cmd for c in ("\n", "\r", "\x00", ";", "|", "&", ">", "<", chr(96), "$", "(", ")", "{", "}")):
        return _decision(False, "SHELL_COMPOSITION_DENIED")
    if any(p.fullmatch(cmd) for p in SAFE_SHELL):
        return _decision(True, "SAFE_READ_ONLY")
    if any(p.fullmatch(cmd) for p in ENTRYPOINTS):
        return _decision(True, "REVIEWED_REPOSITORY_EXECUTION")
    git_decision = _branch_git(cmd)
    if git_decision:
        return git_decision
    return _decision(False, "UNREVIEWED_SHELL_COMMAND")

def _scope(path: Any, root: str | Path) -> tuple[bool, str]:
    if not isinstance(path, str) or not path.strip() or len(path) > 4096 or "\x00" in path:
        return False, "MISSING_OR_INVALID_PATH"
    root_s = str(root)
    # Reject Windows absolute paths when regression tests run on Linux.
    if os.name != "nt" and not ntpath.splitdrive(root_s)[0] and ntpath.splitdrive(path)[0]:
        return False, "OUTSIDE_REPOSITORY_OR_SYMLINK_ESCAPE"
    if os.name == "nt" or ntpath.splitdrive(root_s)[0]:
        if os.name == "nt":
            base = Path(root_s).resolve()
            target = (Path(path) if Path(path).is_absolute() else base / path).resolve()
            inside = target == base or base in target.parents
            rel = target.relative_to(base).as_posix().lower() if inside else ""
        else:
            base = ntpath.normcase(ntpath.normpath(root_s))
            target = ntpath.normcase(ntpath.normpath(path if ntpath.isabs(path) else ntpath.join(base, path)))
            inside = target.startswith(base + "\\")
            rel = target[len(base) + 1:].replace("\\", "/") if inside else ""
    else:
        base = Path(root_s).resolve()
        target = (Path(path) if Path(path).is_absolute() else base / path).resolve()
        inside = target != base and base in target.parents
        rel = target.relative_to(base).as_posix().lower() if inside else ""
    if not inside or not rel:
        return False, "OUTSIDE_REPOSITORY_OR_SYMLINK_ESCAPE"
    if rel in POLICY_FILES:
        return False, "GUARD_POLICY_SELF_MUTATION"
    # Protect local execution controls and secrets, not just this hook file.
    # A path must remain inside the repo AND outside protected subtrees.
    if (rel == ".git" or rel.startswith(".git/")
            or rel == ".cursor" or rel.startswith(".cursor/")
            or rel.startswith(".github/workflows/")
            or any(part == ".env" or part.startswith(".env.") for part in rel.split("/"))
            or rel.endswith((".pem", ".p12", ".pfx", ".key"))):
        return False, "HARNESS_OR_SECRET_MUTATION"
    return True, "REPOSITORY_SCOPED_WRITE"


def evaluate(payload: dict[str, Any], *, root: str | Path = ROOT) -> dict[str, str]:
    if not isinstance(payload, dict):
        return _decision(False, "INVALID_HOOK_PAYLOAD")
    event = payload.get("hook_event_name")
    if _stop_latched(root):
        if event == "beforeShellExecution" or (event is None and "command" in payload):
            return _while_stopped(payload.get("command"))
        if event == "preToolUse" or "tool_name" in payload:
            tool = str(payload.get("tool_name", "")).strip().lower()
            if tool in {"shell", "terminal", "run_command", "bash", "powershell"}:
                args = payload.get("tool_input")
                return _while_stopped(args.get("command") if isinstance(args, dict) else None)
        return _decision(False, "AUTOMATION_OFF_OPERATOR_ONLY_REARM")
    if event == "beforeShellExecution" or (event is None and "command" in payload):
        return _safe_shell(payload.get("command"))
    if event == "preToolUse" or "tool_name" in payload:
        tool = str(payload.get("tool_name", "")).strip().lower()
        arguments = payload.get("tool_input")
        if tool in {"shell", "terminal", "run_command", "bash", "powershell"}:
            if not isinstance(arguments, dict):
                return _decision(False, "SHELL_ARGUMENTS_UNKNOWN")
            return _safe_shell(arguments.get("command"))
        if tool in {"delete", "deletefile", "removefile", "delete_file"}:
            return _decision(False, "AGENT_FILE_DELETION_DENIED")
        if tool in {"write", "edit", "edit_file", "applypatch", "apply_patch", "write_file"}:
            if not isinstance(arguments, dict):
                return _decision(False, "WRITE_ARGUMENTS_UNKNOWN")
            target = next((arguments[k] for k in ("file_path", "path", "target_path") if k in arguments), None)
            allowed, reason = _scope(target, root)
            return _decision(allowed, reason)
        # This hook only subscribes to effectful tool classes. Unrecognized
        # names (including WriteFile or a renamed executor) cannot bypass it.
        return _decision(False, "UNRECOGNIZED_EFFECTFUL_TOOL")
    return _decision(False, "UNRECOGNIZED_HOOK_EVENT")


def main() -> int:
    try:
        raw = sys.stdin.buffer.read(MAX_PAYLOAD + 1)
        if len(raw) > MAX_PAYLOAD:
            result = _decision(False, "HOOK_PAYLOAD_TOO_LARGE")
        else:
            obj = json.loads(raw.decode("utf-8-sig"))
            result = evaluate(obj)
    except (UnicodeError, ValueError, TypeError, OSError):
        result = _decision(False, "MALFORMED_HOOK_INPUT")
    print(json.dumps(result, ensure_ascii=True, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
