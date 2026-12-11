"""Operator-authorized Sims spawn-storm process quiesce.

Distinct from emergency stop: the stop latch never kills the game. This module
runs only while the durable latch reason is SPAWN_STORM, terminates only
recognized Sims images, writes a receipt, and leaves STOPPED in place.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from scripts.activity_control import marker_path, status as latch_status
from scripts.smart_start import SIMGAME_NAMES, read_sims_processes

ROOT = Path(__file__).resolve().parents[1]
RECEIPT_DIR = Path("dist/game-host/storm-quiesce")
SCHEMA = "betterinstincts.storm-quiesce/v1"


class StormQuiesceError(RuntimeError):
    pass


def _require_spawn_storm_latch(root: Path) -> dict:
    current = latch_status(root)
    if current.get("state") != "STOPPED" or current.get("reason") != "SPAWN_STORM":
        raise StormQuiesceError("STORM_QUIESCE_REQUIRES_ACTIVE_SPAWN_STORM_LATCH")
    if not marker_path(root).is_file():
        raise StormQuiesceError("STORM_QUIESCE_REQUIRES_DURABLE_SPAWN_STORM_MARKER")
    return current


def _inventory() -> dict[int, str]:
    if sys.platform != "win32":
        raise StormQuiesceError("STORM_QUIESCE_REQUIRES_WINDOWS_HOST")
    try:
        rows = read_sims_processes()
    except Exception as exc:  # noqa: BLE001 - translate to quiesce boundary
        raise StormQuiesceError("STORM_QUIESCE_INVENTORY_UNAVAILABLE:" + str(exc)) from exc
    cleaned = {
        pid: name.casefold()
        for pid, name in rows.items()
        if type(pid) is int and pid > 0 and name.casefold() in SIMGAME_NAMES
    }
    if len(cleaned) != len(rows):
        raise StormQuiesceError("STORM_QUIESCE_INVENTORY_CONTAINS_NON_SIMS_IMAGE")
    return cleaned


def _terminate(pid: int) -> dict:
    # Bounded argv only: one Sims PID previously observed in inventory.
    # Prefer a single-PID force kill first; tree kills can hang on broken
    # EA/feature-preview process graphs during a spawn storm.
    # Never escalate to /T: Sims' broken process tree has hung on that path.
    attempts = (["taskkill.exe", "/PID", str(pid), "/F"],)
    results = []
    for command in attempts:
        try:
            completed = subprocess.run(
                command, check=False, capture_output=True, text=True, timeout=8,
            )
            results.append({
                "command": command,
                "returncode": completed.returncode,
                "stdout": (completed.stdout or "").strip()[:400],
                "stderr": (completed.stderr or "").strip()[:400],
                "timed_out": False,
            })
            if completed.returncode == 0:
                break
        except subprocess.TimeoutExpired as exc:
            results.append({
                "command": list(exc.cmd) if isinstance(exc.cmd, (list, tuple)) else command,
                "returncode": None,
                "stdout": "",
                "stderr": "TimeoutExpired",
                "timed_out": True,
            })
    return {"pid": pid, "attempts": results}


BATCH_LIMIT = 32  # bounded taskkill argv; reduces 337 one-PID subprocesses to 11
QUIESCE_BUDGET_SECONDS = 120  # global containment ceiling, including repeated rounds


def _terminate_batch(image: str, pids: list[int]) -> dict:
    """Exact image filter protects against PID reuse into a non-Sims process.

    The documented taskkill CLI supports /FI with repeated /PID arguments.
    Never invoke a shell, a wildcard image or a descendant-tree kill.
    """
    if (not isinstance(image, str) or image.casefold() not in SIMGAME_NAMES
            or not pids or len(pids) > BATCH_LIMIT
            or any(type(p) is not int or p <= 0 for p in pids)):
        raise StormQuiesceError("INVALID_STORM_TERMINATION_BATCH")
    argv = ["taskkill.exe", "/FI", "IMAGENAME eq " + image.casefold()]
    for pid in pids:
        argv.extend(["/PID", str(pid)])
    argv.append("/F")
    try:
        completed = subprocess.run(
            argv, check=False, capture_output=True, text=True, timeout=8,
        )
        return {
            "pids": pids, "returncode": completed.returncode,
            "timed_out": False,
            "stdout": (completed.stdout or "").strip()[:400],
            "stderr": (completed.stderr or "").strip()[:400],
        }
    except subprocess.TimeoutExpired:
        return {
            "pids": pids, "returncode": None,
            "timed_out": True, "stdout": "", "stderr": "TimeoutExpired",
        }


def quiesce(root: Path = ROOT, *, execute: bool = False) -> dict:
    """Close only Sims storm images while SPAWN_STORM latch remains STOPPED."""
    latch = _require_spawn_storm_latch(root)
    before = _inventory()
    receipt = {
        "schema": SCHEMA,
        "state": "STORM_INVENTORY_OBSERVED" if not execute else "STORM_QUIESCE_EXECUTED",
        "latch": latch,
        "before": [{"pid": pid, "image": name} for pid, name in sorted(before.items())],
        "before_count": len(before),
        "executions": [],
        "after": [],
        "after_count": None,
        "latch_unchanged_expected": "SPAWN_STORM",
        "effect_admission": "SPAWN_STORM_QUIESCE_ONLY" if execute else "NOT_GRANTED",
        "created_at_unix": int(time.time()),
    }
    if not execute:
        return receipt
    if not before:
        receipt["state"] = "STORM_ALREADY_ABSENT"
        receipt["after"] = []
        receipt["after_count"] = 0
        return _write_receipt(root, receipt)
    remaining = dict(before)
    deadline = time.monotonic() + QUIESCE_BUDGET_SECONDS
    budget_exhausted = False
    for round_index in range(6):
        if not remaining:
            break
        if time.monotonic() >= deadline:
            budget_exhausted = True
            break
        round_exec = {"round": round_index, "targets": sorted(remaining), "results": []}
        targets = sorted(remaining)
        if len(targets) >= 4:
            # Bulk arguments avoid hundreds of slow taskkill launches, and
            # no descendant-tree switch is permitted (EA graphs can hang).
            for image in sorted(set(remaining.values())):
                image_pids = [pid for pid in targets if remaining[pid] == image]
                for offset in range(0, len(image_pids), BATCH_LIMIT):
                    if time.monotonic() >= deadline:
                        budget_exhausted = True
                        break
                    _require_spawn_storm_latch(root)
                    round_exec["results"].append(
                        _terminate_batch(image, image_pids[offset:offset + BATCH_LIMIT])
                    )
                if budget_exhausted:
                    break
        else:
            for pid in targets:
                if time.monotonic() >= deadline:
                    budget_exhausted = True
                    break
                _require_spawn_storm_latch(root)
                round_exec["results"].append(_terminate(pid))
                time.sleep(0.02)
        receipt["executions"].append(round_exec)
        if not budget_exhausted:
            time.sleep(0.35)
        try:
            remaining = _inventory()
        except StormQuiesceError as exc:
            # A lost post-effect inventory is UNKNOWN, never a fabricated zero.
            remaining = None
            receipt["after_inventory_state"] = "UNAVAILABLE_AFTER_QUIESCE"
            receipt["after_inventory_error"] = str(exc)
            break
        if budget_exhausted:
            break
    after = remaining
    receipt["quiesce_budget_seconds"] = QUIESCE_BUDGET_SECONDS
    receipt["quiesce_budget_exceeded"] = budget_exhausted
    receipt["after"] = (
        None if after is None
        else [{"pid": pid, "image": name} for pid, name in sorted(after.items())]
    )
    receipt["after_count"] = None if after is None else len(after)
    receipt["state"] = (
        "STORM_QUIESCE_INVENTORY_UNVERIFIED" if after is None
        else ("STORM_QUIESCE_BUDGET_EXCEEDED" if budget_exhausted and after
              else "STORM_PROCESSES_QUIESCED" if not after else "STORM_QUIESCE_PARTIAL_REMAINING")
    )
    final_latch = latch_status(root)
    receipt["latch_after"] = final_latch
    if final_latch.get("reason") != "SPAWN_STORM":
        raise StormQuiesceError("STORM_QUIESCE_MUST_NOT_CLEAR_SPAWN_STORM_LATCH")
    return _write_receipt(root, receipt)


def _write_receipt(root: Path, receipt: dict) -> dict:
    target_dir = root / RECEIPT_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    # Repeated Stop commands in the same second must not collide or erase evidence.
    path = target_dir / f"quiesce-{receipt['created_at_unix']}-{time.time_ns()}.json"
    with path.open("x", encoding="utf-8") as handle:
        json.dump(receipt, handle, sort_keys=True, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    receipt["receipt"] = str(path)
    return receipt


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, default=ROOT)
    parser.add_argument("--execute", action="store_true",
                        help="Terminate observed Sims storm processes")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = quiesce(args.checkout.resolve(), execute=args.execute)
    except StormQuiesceError as error:
        # Ordinary emergency stops call this helper; non-storm latches are a
        # deliberate no-op rather than a hard failure of Stop-*.cmd.
        if "REQUIRES_ACTIVE_SPAWN_STORM" in str(error):
            print(json.dumps({
                "schema": SCHEMA,
                "state": "STORM_QUIESCE_SKIPPED_NOT_SPAWN_STORM",
                "reason": str(error),
                "effect_admission": "NOT_GRANTED",
            }, sort_keys=True))
            return 0
        print(str(error), file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    if result.get("state") in ("STORM_QUIESCE_PARTIAL_REMAINING", "STORM_QUIESCE_INVENTORY_UNVERIFIED", "STORM_QUIESCE_BUDGET_EXCEEDED"):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
