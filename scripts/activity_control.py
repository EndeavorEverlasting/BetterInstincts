"""Persistent, game-independent BetterInstincts automation stop latch.

This module never starts, closes, or kills The Sims 4. Its local marker
prevents future cooperating launches and agent dispatches; active workers
must poll it and quiesce. A marker is not proof of native mod termination.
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


def status(root: Path) -> dict:
    """Read only, fail closed for invalid or inaccessible stop files."""
    if os.environ.get("BETTERINSTINCTS_STOP") == "1":
        return {"state": "STOPPED", "reason": "ENVIRONMENT_STOP"}
    target = marker_path(root)
    try:
        if target.parent.is_symlink():
            return {"state": "STOPPED", "reason": "STOP_DIRECTORY_UNTRUSTWORTHY"}
        if target.is_symlink():
            return {"state": "STOPPED", "reason": "STOP_MARKER_SYMLINK"}
        if not target.exists():
            return {"state": "RUN_PERMITTED"}
        if not target.is_file() or target.stat().st_size > 2048:
            return {"state": "STOPPED", "reason": "STOP_MARKER_UNTRUSTWORTHY"}
        record = json.loads(target.read_text(encoding="utf-8"))
        if not isinstance(record, dict) or record.get("schema") != SCHEMA or record.get("reason") not in REASONS:
            return {"state": "STOPPED", "reason": "STOP_MARKER_UNTRUSTWORTHY"}
        return {"state": "STOPPED", "reason": record["reason"]}
    except (OSError, ValueError, UnicodeError):
        return {"state": "STOPPED", "reason": "STOP_MARKER_UNREADABLE"}


def require_permit(root: Path) -> None:
    result = status(root)
    if result["state"] != "RUN_PERMITTED":
        raise ActivityStopped("AUTOMATION_STOP_LATCH_ACTIVE:" + result["reason"])


def request_stop(root: Path, reason: str = "OPERATOR_REQUEST") -> dict:
    """Idempotently persist a stop request. Never modifies game/processes."""
    if reason not in REASONS:
        raise ValueError("UNKNOWN_STOP_REASON")
    target = marker_path(root)
    parent = target.parent
    if parent.is_symlink():
        raise ActivityStopped("STOP_DIRECTORY_UNTRUSTWORTHY")
    parent.mkdir(parents=True, exist_ok=True)
    if target.exists() or target.is_symlink():
        return status(root)
    record = {"schema": SCHEMA, "reason": reason, "created_at_unix": int(time()), "requested_scope": "ALL_COOPERATING_AUTOMATION"}
    try:
        with target.open("x", encoding="utf-8") as handle:
            json.dump(record, handle, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
    except FileExistsError:
        pass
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
    target = marker_path(root)
    if target.is_symlink() or (target.exists() and not target.is_file()):
        raise ActivityStopped("STOP_MARKER_UNTRUSTWORTHY")
    # A hostile/invalid marker needs inspection; don't erase incident evidence.
    current = status(root)
    if current["state"] == "STOPPED" and current["reason"] not in REASONS:
        raise ActivityStopped("STOP_MARKER_REVIEW_REQUIRED")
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
        result = request_stop(args.checkout, args.reason) if args.action == "stop" else status(args.checkout)
    print(json.dumps(result, sort_keys=True))
    if args.action == "stop":
        # An invalid/symlinked/failed marker is NOT a persisted stop receipt.
        return 0 if result.get("state") == "STOPPED" and result.get("reason") in REASONS else 2
    return 0 if result["state"] == "RUN_PERMITTED" else 2


if __name__ == "__main__":
    raise SystemExit(main())
