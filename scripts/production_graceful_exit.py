"""One admitted, non-forced Sims WM_CLOSE after distinct Save As.

The operator requested automatic shutdown after a production run. This is a
narrow game-window effect, not a process-kill, Windows setting, or save writer.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import time

from betterinstincts.control_handoff import exclusive_screen_owner
from betterinstincts.effect_authority import assess_effect
from betterinstincts.player_presence import probe_windows
from scripts.production_lifecycle import (
    LifecycleError, assess, exit_eligibility, read_receipt, MAX_BYTES,
)
from scripts.smart_start import read_game_processes
from scripts.save_catalog import read_catalog, PROTECTED_SLOT

WM_CLOSE = 0x0010
CHECK_GAP_SECONDS = 0.20
EXIT_OBSERVE_SECONDS = 12.0


class GracefulExitError(ValueError):
    pass


def exact_process(record: dict, observed: tuple | list) -> object:
    """Require an unambiguous original Sims PID+creation time, no replacement."""
    if len(observed) != 1:
        raise GracefulExitError("EXACT_ONE_GAME_PROCESS_REQUIRED")
    proc = observed[0]
    if (proc.pid != record["game_process_pid"]
            or proc.creation_ticks != record["game_process_creation_ticks"]):
        raise GracefulExitError("PROCESS_IDENTITY_CHANGED")
    if not str(proc.executable).lower().endswith(("ts4_x64.exe", "ts4.exe")):
        raise GracefulExitError("GAME_EXECUTABLE_UNVERIFIED")
    return proc


def _load_native_catalog(path: Path) -> dict:
    """Only a named, bounded, safe private catalog; never scan game saves."""
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 32768:
        raise GracefulExitError("FRESH_NATIVE_SAVE_CATALOG_REQUIRED")
    try:
        packet = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError) as error:
        raise GracefulExitError("NATIVE_SAVE_CATALOG_INVALID") from error
    if not isinstance(packet, dict):
        raise GracefulExitError("NATIVE_SAVE_CATALOG_INVALID")
    return packet


def _verify_distinct_catalog(record: dict, process, packet: dict, reader=read_catalog) -> None:
    """Require a fresh exact-process *in-game* menu inventory, not an agent claim."""
    stamp = packet.get("observed_at_unix")
    moment = time.time()
    if (type(stamp) not in (int, float)
            or not moment - 5 <= stamp <= moment
            or packet.get("scene") != "MAIN_MENU"
            or packet.get("source") != "IN_GAME_SAVE_INVENTORY"):
        raise GracefulExitError("FRESH_MAIN_MENU_SAVE_CATALOG_REQUIRED")
    saves = reader(process, packet)
    save = next((e for e in record["events"]
                 if e["kind"] == "SAVE_AS_VERIFIED_DISTINCT"), None)
    if save is None:
        raise GracefulExitError("SAVE_AS_NOT_VERIFIED")
    original = saves.get(save["source_save_id"])
    new = saves.get(save["new_save_id"])
    if (original is None or new is None
            or original.slot.casefold() == new.slot.casefold()
            or new.slot.casefold() == PROTECTED_SLOT
            or original.name.casefold() == new.name.casefold()):
        raise GracefulExitError("NEW_SAVE_NOT_IN_NATIVE_CATALOG")
    refs = {save["evidence_ref"], save["before_ref"], save["after_ref"]}
    if packet.get("capture_ref") in refs:
        raise GracefulExitError("NONINDEPENDENT_SAVE_CATALOG_CAPTURE")


def _foreground_window(pid: int) -> int:
    """Never search or close a background or unrelated application's window."""
    import ctypes
    from ctypes import wintypes

    u = ctypes.windll.user32
    handle = u.GetForegroundWindow()
    current = wintypes.DWORD()
    if not handle or not u.GetWindowThreadProcessId(handle, ctypes.byref(current)):
        raise GracefulExitError("FOREGROUND_WINDOW_UNKNOWN")
    if int(current.value) != pid:
        raise GracefulExitError("GAME_NOT_FOREGROUND")
    return int(handle)


def _send_graceful_close(handle: int) -> bool:
    import ctypes

    return bool(ctypes.windll.user32.PostMessageW(handle, WM_CLOSE, 0, 0))


def _admit_twice(pid: int, probe=probe_windows, sleep=time.sleep) -> None:
    """The common player-first classifier must admit two independent probes."""
    for number in range(2):
        state = probe(process_id=pid)
        candidate = assess_effect("SCREEN_EFFECT", session_active=True, probe=state)
        if not candidate["execute_allowed"] or not state.foreground_is_sims:
            raise GracefulExitError("PLAYER_OR_DESKTOP_AUTHORITY_NOT_ADMITTED")
        if number == 0:
            sleep(CHECK_GAP_SECONDS)


def _append_host_event(path: Path, record: dict, kind: str, suffix: str) -> dict:
    """Durable one-shot marker BEFORE effect; safe retry needs separate review."""
    events = record["events"]
    event_ref = "host:" + str(record["run_id"]) + "-" + suffix
    if any(e.get("evidence_ref") == event_ref for e in events):
        raise GracefulExitError("EVENT_ALREADY_RECORDED")
    fresh = dict(record)
    fresh["events"] = [*events, {
        "kind": kind,
        "at_ms": events[-1]["at_ms"] + 1 if events else 0,
        "evidence_ref": event_ref,
        "game_process_pid": record["game_process_pid"],
        "game_process_creation_ticks": record["game_process_creation_ticks"],
    }]
    assess(fresh)
    data = json.dumps(fresh, indent=2, sort_keys=True) + "\n"
    if len(data.encode("utf-8")) > MAX_BYTES:
        raise GracefulExitError("RECEIPT_LIMIT_EXCEEDED")
    temp = path.with_name(path.name + ".new")
    if temp.exists() or temp.is_symlink():
        raise GracefulExitError("ATOMIC_RECEIPT_TEMP_PATH_BUSY")
    try:
        with temp.open("x", encoding="utf-8") as handle:
            handle.write(data)
        os.replace(temp, path)
    finally:
        if temp.exists():
            temp.unlink()
    return fresh


def _guarded_screen_lock(pid: int):
    """Actual canonical exclusive desktop+game lock, injectable for tests."""
    return exclusive_screen_owner(pid)


def close_after_verified_save(
    receipt: Path,
    *,
    catalog_path: Path | None = None,
    catalog_readback=read_catalog,
    inventory=read_game_processes,
    probe=probe_windows,
    foreground=_foreground_window,
    send=_send_graceful_close,
    sleep=time.sleep,
    monotonic=time.monotonic,
    lock=_guarded_screen_lock,
) -> dict:
    """One safe request and independent OS process-exit readback; no force kill."""
    if sys.platform != "win32":
        raise GracefulExitError("WINDOWS_GAME_HOST_REQUIRED")
    record = read_receipt(receipt)
    proc = exact_process(record, inventory())
    exit_eligibility(record, observed_pid=proc.pid,
                     observed_creation_ticks=proc.creation_ticks)
    if catalog_path is None:
        raise GracefulExitError("FRESH_NATIVE_SAVE_CATALOG_REQUIRED")
    packet = _load_native_catalog(catalog_path)
    _verify_distinct_catalog(record, proc, packet, reader=catalog_readback)
    with lock(proc.pid):
        _admit_twice(proc.pid, probe=probe, sleep=sleep)
        proc = exact_process(record, inventory())
        _verify_distinct_catalog(record, proc, packet, reader=catalog_readback)
        hwnd = foreground(proc.pid)
        # Mark before sending to avoid a double-close after an unknown result.
        record = _append_host_event(receipt, record, "GRACEFUL_EXIT_REQUESTED", "close")
        if not send(hwnd):
            return {"state": "EXIT_REQUEST_NOT_ACKNOWLEDGED_NO_RETRY",
                    "game_process_exited": False, "control_permit": None}
        deadline = monotonic() + EXIT_OBSERVE_SECONDS
        while monotonic() < deadline:
            sleep(0.50)
            running = inventory()
            if not running:
                record = _append_host_event(
                    receipt, record, "GAME_PROCESS_EXIT_OBSERVED", "gone")
                return {"state": "GAME_PROCESS_EXIT_OBSERVED",
                        "game_process_exited": True,
                        "independent_new_save_proven": True,
                        "control_permit": None}
            exact_process(record, running)
        return {"state": "EXIT_PENDING_GAME_PROMPT_OR_NATIVE_HANDLER",
                "game_process_exited": False, "control_permit": None}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--catalog", type=Path,
                        help="Fresh read-only native in-game save catalog; required for execution")
    parser.add_argument("--execute", action="store_true",
                        help="Request one admitted graceful exit; no force kill or retry")
    args = parser.parse_args(argv)
    try:
        if not args.execute:
            record = read_receipt(args.receipt)
            result = assess(record)
            result["shutdown_dispatched"] = False
        else:
            result = close_after_verified_save(args.receipt, catalog_path=args.catalog)
        print(json.dumps(result, sort_keys=True))
        return 0 if result.get("game_process_exited", False) or not args.execute else 2
    except (GracefulExitError, LifecycleError, OSError, ValueError, TypeError) as error:
        print(json.dumps({"state": "SAFE_HOLD_NO_FORCED_QUIT",
                          "reason": str(error)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
