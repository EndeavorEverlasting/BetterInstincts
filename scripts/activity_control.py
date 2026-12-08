"""Persistent, game-independent BetterInstincts automation stop latch.

This module never starts, closes, or kills The Sims 4. Its persistent
Windows user-scoped marker is visible to cooperating checkouts/worktrees;
legacy checkout-local markers remain honored for backward compatibility.
Active workers must poll it and quiesce. A marker is not proof of native
mod, unmanaged process, or hosted-provider termination.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from time import time, sleep

SCHEMA = "betterinstincts.activity-stop/v1"
RELATIVE_MARKER = Path("dist/game-host/activity-stop.v1.json")
REASONS = frozenset({"OPERATOR_REQUEST", "SPAWN_STORM", "PROCESS_INVENTORY_UNTRUSTWORTHY", "AUTOMATION_FAILURE"})


class ActivityStopped(ValueError):
    """An active stop latch, invalid marker, or stop environment blocks effects."""


def marker_path(root: Path) -> Path:
    return Path(root).resolve() / RELATIVE_MARKER


def shared_marker_path() -> Path | None:
    """One fixed app-specific Windows user marker, not a global OS kill switch."""
    base = os.environ.get("LOCALAPPDATA")
    if sys.platform != "win32" or not base:
        return None
    return Path(base) / "BetterInstincts" / "control" / "activity-stop.v1.json"


def _read_marker(target: Path) -> dict | None:
    """Absent means no evidence here; malformed state denies automation."""
    try:
        if target.parent.is_symlink() or target.parent.parent.is_symlink():
            return {"state": "STOPPED", "reason": "STOP_DIRECTORY_UNTRUSTWORTHY"}
        if target.is_symlink():
            return {"state": "STOPPED", "reason": "STOP_MARKER_SYMLINK"}
        if not target.exists():
            return None
        if not target.is_file() or target.stat().st_size > 2048:
            return {"state": "STOPPED", "reason": "STOP_MARKER_UNTRUSTWORTHY"}
        record = json.loads(target.read_text(encoding="utf-8"))
        if (not isinstance(record, dict) or record.get("schema") != SCHEMA
                or record.get("reason") not in REASONS):
            return {"state": "STOPPED", "reason": "STOP_MARKER_UNTRUSTWORTHY"}
        return {"state": "STOPPED", "reason": record["reason"]}
    except (OSError, ValueError, UnicodeError):
        return {"state": "STOPPED", "reason": "STOP_MARKER_UNREADABLE"}


def _marker_targets(root: Path) -> list[Path]:
    shared = shared_marker_path()
    local = marker_path(root)
    return [shared, local] if shared is not None else [local]


def status(root: Path) -> dict:
    """Read both persisted scopes, fail closed for corrupt or unknown markers."""
    if os.environ.get("BETTERINSTINCTS_STOP") == "1":
        return {"state": "STOPPED", "reason": "ENVIRONMENT_STOP"}
    for target in _marker_targets(root):
        marker = _read_marker(target)
        if marker is not None:
            return marker
    return {"state": "RUN_PERMITTED"}


def require_permit(root: Path) -> None:
    result = status(root)
    if result["state"] != "RUN_PERMITTED":
        raise ActivityStopped("AUTOMATION_STOP_LATCH_ACTIVE:" + result["reason"])


def _persist_marker(target: Path, reason: str) -> None:
    if target.parent.is_symlink() or target.parent.parent.is_symlink():
        raise ActivityStopped("STOP_DIRECTORY_UNTRUSTWORTHY")
    target.parent.mkdir(parents=True, exist_ok=True)
    state = _read_marker(target)
    if state is not None:
        if state["reason"] not in REASONS:
            raise ActivityStopped("STOP_MARKER_REVIEW_REQUIRED")
        return
    record = {"schema": SCHEMA, "reason": reason,
              "created_at_unix": int(time()),
              "requested_scope": "ALL_COOPERATING_AUTOMATION"}
    try:
        with target.open("x", encoding="utf-8") as handle:
            json.dump(record, handle, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
    except FileExistsError:
        # An independently concurrent stop must remain in force.
        state = _read_marker(target)
        if state is None or state["reason"] not in REASONS:
            raise ActivityStopped("CONCURRENT_STOP_MARKER_UNTRUSTWORTHY")


def request_stop(root: Path, reason: str = "OPERATOR_REQUEST") -> dict:
    """Durably stop cooperating Windows worktrees before local compatibility.

    Never starts, closes or kills Sims, and does not pretend external hosted
    agents have acknowledged the stop.
    """
    if reason not in REASONS:
        raise ValueError("UNKNOWN_STOP_REASON")
    for target in _marker_targets(root):  # shared before checkout-local
        _persist_marker(target, reason)
    return status(root)


def reset_after_review(root: Path, *, operator_confirmed: bool, inventory=None, pause=sleep) -> dict:
    """Reset for a stable zero/one process state without forcing game shutdown."""
    if not operator_confirmed:
        raise ActivityStopped("STOP_RESET_REQUIRES_OPERATOR_CONFIRMATION")
    if inventory is None:
        if sys.platform != "win32":
            raise ActivityStopped("STOP_RESET_REQUIRES_WINDOWS_GAME_HOST")
        from scripts.smart_start import read_game_processes
        inventory = read_game_processes
    try:
        first = inventory()
        pause(0.25)
        second = inventory()
    except (OSError, ValueError) as exc:
        raise ActivityStopped("STOP_RESET_GAME_INVENTORY_UNAVAILABLE") from exc
    if (not isinstance(first, (tuple, list))
            or not isinstance(second, (tuple, list))
            or len(first) > 1 or len(second) > 1
            or tuple(first) != tuple(second)):
        raise ActivityStopped("STOP_RESET_REQUIRES_STABLE_ZERO_OR_ONE_GAME_PROCESS")
    targets = list(reversed(_marker_targets(root)))
    # A hostile/invalid marker needs inspection; don't erase incident evidence.
    for target in targets:
        current = _read_marker(target)
        if current is not None and current["reason"] not in REASONS:
            raise ActivityStopped("STOP_MARKER_REVIEW_REQUIRED")
    if os.environ.get("BETTERINSTINCTS_STOP") == "1":
        raise ActivityStopped("ENVIRONMENT_STOP_REQUIRES_SEPARATE_OPERATOR_ACTION")
    # Remove local first, shared LAST, so other checkout workers remain
    # stopped throughout the explicit operator's rearm operation.
    for target in targets:
        if target.exists():
            target.unlink()
    return status(root)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("stop", "status", "reset"))
    parser.add_argument("--checkout", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--reason", choices=sorted(REASONS), default="OPERATOR_REQUEST")
    parser.add_argument("--operator-confirmed", action="store_true")
    args = parser.parse_args(argv)
    if args.action == "reset":
        # Standing operator confirmation is the reviewed --operator-confirmed flag
        # admitted by the project hook. Do not add a second TTY/typed-phrase gate:
        # agent Shell often reports isatty with EOF and strands authorized rearm.
        # Inventory still independently verifies a stable zero-or-one Sims process.
        if sys.platform != "win32" or not args.operator_confirmed:
            print("STOP_RESET_REQUIRES_OPERATOR_AND_WINDOWS_HOST", file=sys.stderr)
            return 2
        try:
            result = reset_after_review(args.checkout, operator_confirmed=True)
        except (ActivityStopped, OSError, ValueError) as exc:
            print(str(exc), file=sys.stderr)
            return 2
    else:
        try:
            result = (request_stop(args.checkout, args.reason)
                      if args.action == "stop" else status(args.checkout))
        except (ActivityStopped, OSError, ValueError) as exc:
            print("STOP_NOT_PERSISTED:" + str(exc), file=sys.stderr)
            return 2
    print(json.dumps(result, sort_keys=True))
    if args.action == "stop":
        # An invalid/symlinked/failed marker is NOT a persisted stop receipt.
        return 0 if result.get("state") == "STOPPED" and result.get("reason") in REASONS else 2
    return 0 if result["state"] == "RUN_PERMITTED" else 2


if __name__ == "__main__":
    raise SystemExit(main())
