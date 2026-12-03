"""Bounded low-latency Sims process-storm monitor for an owned production run.

No desktop inputs or save edits. An existing game may be watched but never
automatically killed. Only a run starting with *zero* Sims may automatically
invoke the already-reviewed SPAWN_STORM-only quiesce after two severe samples.
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import threading
import time
from typing import Callable

from betterinstincts.first_run import FirstRunError
from scripts.activity_control import (
    require_permit, request_stop, status as stop_status,
)
from scripts.smart_start import _checked_process_inventory, read_sims_processes
from scripts.storm_quiesce import QUIESCE_BUDGET_SECONDS, quiesce as storm_quiesce

SCHEMA = "betterinstincts.storm-watchdog/v1"
RECEIPT_DIR = Path("dist/game-host/storm-watchdog")
POLL_SECONDS = 0.25
FAST_INVENTORY_TIMEOUT_SECONDS = 2.0
MAX_WATCH_SECONDS = 4200  # 3600s agent + bounded native start, handoff and reconciliation
SUSPECT_COUNT = 2
SEVERE_COUNT = 4


class StormWatchdogError(RuntimeError):
    pass


def _native_sims_inventory() -> dict[int, str]:
    """Read-only Win32 ToolHelp process census; no child process or OS writes."""
    if sys.platform != "win32":
        raise FirstRunError("WINDOWS_PROCESS_SNAPSHOT_REQUIRED")
    import ctypes
    from ctypes import wintypes
    from scripts.smart_start import SIMGAME_NAMES

    class ProcessEntry32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.c_void_p),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", wintypes.LONG),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", wintypes.WCHAR * 260),
        ]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessEntry32W)]
    kernel.Process32FirstW.restype = wintypes.BOOL
    kernel.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessEntry32W)]
    kernel.Process32NextW.restype = wintypes.BOOL
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    handle = kernel.CreateToolhelp32Snapshot(0x00000002, 0)  # TH32CS_SNAPPROCESS
    if not handle or handle == ctypes.c_void_p(-1).value:
        raise OSError("TOOLHELP_SNAPSHOT_UNAVAILABLE")
    try:
        row = ProcessEntry32W()
        row.dwSize = ctypes.sizeof(ProcessEntry32W)
        if not kernel.Process32FirstW(handle, ctypes.byref(row)):
            raise OSError("TOOLHELP_FIRST_PROCESS_UNAVAILABLE")
        found: dict[int, str] = {}
        scanned = 0
        while True:
            scanned += 1
            if scanned > 16384:
                raise OSError("TOOLHELP_PROCESS_CENSUS_OVERSIZED")
            image = str(row.szExeFile).casefold()
            if image in SIMGAME_NAMES:
                pid = int(row.th32ProcessID)
                if pid <= 0 or pid in found:
                    raise OSError("TOOLHELP_SIMS_PROCESS_ID_UNTRUSTWORTHY")
                found[pid] = image
            if not kernel.Process32NextW(handle, ctypes.byref(row)):
                if ctypes.get_last_error() != 18:  # ERROR_NO_MORE_FILES
                    raise OSError("TOOLHELP_NEXT_PROCESS_UNAVAILABLE")
                break
        return found
    finally:
        kernel.CloseHandle(handle)


def fast_sims_inventory() -> dict[int, str]:
    """Prefer native read-only Windows census; bounded tasklist fallback."""
    try:
        return _native_sims_inventory()
    except (FirstRunError, OSError, AttributeError, ValueError):
        # Native ToolHelp may fail under a restricted host context. Do not
        # treat that as an empty census; make ONE bounded fallback attempt.
        pass
    def runner(command, **kwargs):
        kwargs["timeout"] = min(kwargs.get("timeout", 8), FAST_INVENTORY_TIMEOUT_SECONDS)
        return subprocess.run(command, **kwargs)
    return read_sims_processes(runner)


class StormWatchdog:
    def __init__(
        self, root: Path, *, inventory: Callable[[], dict[int, str]] = fast_sims_inventory,
        stop: Callable[..., dict] = request_stop,
        quiesce: Callable[..., dict] = storm_quiesce,
        interval: float = POLL_SECONDS, max_seconds: int = MAX_WATCH_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if not 0.1 <= interval <= 2.0 or not 1 <= max_seconds <= MAX_WATCH_SECONDS:
            raise StormWatchdogError("WATCHDOG_BOUNDS_INVALID")
        self.root = Path(root).resolve()
        self.inventory = inventory
        self.stop = stop
        self.quiesce = quiesce
        self.interval = interval
        self.max_seconds = max_seconds
        self.clock = clock
        self.started: float | None = None
        self.armed = False
        self.auto_quiesce = False
        self.owned_launch_dispatched = False
        self.terminal = False
        self.quiesce_attempted = False
        self.state = "NOT_STARTED"
        self.events: list[dict] = []
        self._last_pid: int | None = None
        self._ever_seen_game = False
        self._stop_event = threading.Event()
        self._worker: threading.Thread | None = None

    def _inventory(self) -> dict[int, str]:
        return _checked_process_inventory(self.inventory())

    def arm(self) -> "StormWatchdog":
        if sys.platform != "win32":
            raise StormWatchdogError("WINDOWS_GAME_HOST_REQUIRED")
        require_permit(self.root)
        if self.started is not None:
            raise StormWatchdogError("WATCHDOG_ALREADY_STARTED")
        try:
            baseline = self._inventory()
        except (FirstRunError, ValueError, OSError):
            self._latch("PROCESS_INVENTORY_UNTRUSTWORTHY")
            raise StormWatchdogError("WATCHDOG_INITIAL_INVENTORY_UNAVAILABLE")
        self.started = self.clock()
        self.armed = True
        self.auto_quiesce = len(baseline) == 0
        if len(baseline) > 1:
            self._latch("SPAWN_STORM", count=len(baseline))
            self.state = "PREEXISTING_MULTIPLE_SIMS_HOLD"
            self.terminal = True
            raise StormWatchdogError("PREEXISTING_MULTIPLE_SIMS_STOP_LATCHED")
        elif baseline:
            self._last_pid = next(iter(baseline))
            self._ever_seen_game = True
            self.state = "WATCHING_EXISTING_GAME_NO_AUTO_KILL"
        else:
            self.state = "WATCHING_OWNED_LAUNCH"
        return self

    def note_owned_launch(self) -> None:
        """Only the exact supervised game-start seam can enable auto-cleanup.

        An empty baseline alone does not prove that a subsequently observed
        player-launched game belongs to this automation run.
        """
        if (not self.armed or self.terminal or not self.auto_quiesce
                or self.owned_launch_dispatched):
            raise StormWatchdogError("WATCHDOG_OWNED_LAUNCH_NOT_ADMITTED")
        require_permit(self.root)
        self.owned_launch_dispatched = True

    def _emit(self, state: str, count: int | None = None, detail: str | None = None) -> None:
        event = {
            "schema": SCHEMA, "state": state, "count": count, "detail": detail,
            "elapsed_ms": (None if self.started is None else
                           int((self.clock() - self.started) * 1000)),
            "auto_quiesce_authorized": self.auto_quiesce and self.owned_launch_dispatched,
            "stop": stop_status(self.root),
            "created_at_unix": int(time.time()),
        }
        self.events.append(event)
        directory = self.root / RECEIPT_DIR
        try:
            directory.mkdir(parents=True, exist_ok=True)
            target = directory / f"watch-{time.time_ns()}.json"
            with target.open("x", encoding="utf-8") as handle:
                json.dump(event, handle, sort_keys=True, indent=2)
                handle.write("\n")
        except OSError:
            # Failure of logging does not authorize launch or a second quiesce.
            self.state = "WATCHDOG_RECEIPT_WRITE_FAILED"

    def _latch(self, reason: str, *, count: int | None = None) -> bool:
        try:
            result = self.stop(self.root, reason)
        except (ValueError, OSError):
            self.state = "WATCHDOG_STOP_NOT_PERSISTED"
            self.terminal = True
            return False
        if result.get("state") != "STOPPED" or result.get("reason") != reason:
            self.state = "WATCHDOG_DIFFERENT_STOP_ALREADY_ACTIVE"
            self.terminal = True
            return False
        if reason == "PROCESS_INVENTORY_UNTRUSTWORTHY":
            self.state = "WATCHDOG_INVENTORY_UNTRUSTWORTHY_STOPPED"
        elif self.state not in ("WATCHDOG_SUSPECT_STOPPED", "WATCHDOG_SEVERE_CONFIRMED"):
            self.state = "WATCHDOG_SUSPECT_STOPPED"
        if not any(e["state"] == self.state for e in self.events):
            self._emit(self.state, count=count)
        return True

    def sample_once(self) -> str:
        """One deterministic observation; no repeated storm cleanup or relaunch."""
        if not self.armed or self.terminal:
            return self.state
        active_stop = stop_status(self.root)
        if active_stop["state"] == "STOPPED" and active_stop["reason"] != "SPAWN_STORM":
            self.state = "WATCHDOG_EXTERNAL_STOP"
            self.terminal = True
            return self.state
        try:
            current = self._inventory()
        except (FirstRunError, ValueError, OSError):
            self._latch("PROCESS_INVENTORY_UNTRUSTWORTHY")
            self.terminal = True
            return self.state
        count = len(current)
        if count <= 1:
            if count:
                pid = next(iter(current))
                if self._ever_seen_game and self._last_pid != pid:
                    self._latch("SPAWN_STORM", count=count)
                    self.terminal = True
                    self.state = "WATCHDOG_GAME_PID_CHANGED_STOPPED"
                    self._emit(self.state, count=count)
                self._last_pid = pid
                self._ever_seen_game = True
            return self.state
        if not self._latch("SPAWN_STORM", count=count):
            return self.state
        if count < SEVERE_COUNT:
            return self.state
        # Two fresh severe snapshots, not one transient tasklist anomaly.
        try:
            confirmed = self._inventory()
        except (FirstRunError, ValueError, OSError):
            self.state = "WATCHDOG_SEVERE_UNCONFIRMED_INVENTORY_UNKNOWN"
            self.terminal = True
            self._emit(self.state, count=None)
            return self.state
        if len(confirmed) < SEVERE_COUNT:
            self.state = "WATCHDOG_SEVERE_NOT_CONFIRMED_STOPPED"
            return self.state
        if not self.auto_quiesce or not self.owned_launch_dispatched:
            self.state = ("WATCHDOG_EXISTING_GAME_PROTECTED_NO_AUTO_KILL"
                          if not self.auto_quiesce
                          else "WATCHDOG_UNOWNED_GAME_PROTECTED_NO_AUTO_KILL")
            self.terminal = True
            self._emit(self.state, count=len(confirmed))
            return self.state
        if self.quiesce_attempted:
            return self.state
        if stop_status(self.root) != {"state": "STOPPED", "reason": "SPAWN_STORM"}:
            self.state = "WATCHDOG_STOP_CHANGED_NO_AUTO_KILL"
            self.terminal = True
            return self.state
        self.quiesce_attempted = True
        self.state = "WATCHDOG_SEVERE_CONFIRMED"
        self._emit(self.state, count=len(confirmed))
        try:
            result = self.quiesce(self.root, execute=True)
            self.state = ("WATCHDOG_STORM_QUIESCED" if result.get("state") in
                          {"STORM_PROCESSES_QUIESCED", "STORM_ALREADY_ABSENT"}
                          else "WATCHDOG_STORM_QUIESCE_INCOMPLETE")
            self._emit(self.state, count=result.get("after_count"), detail=result.get("state"))
        except Exception as exc:  # noqa: BLE001 - no re-quiesce on unknown effects
            self.state = "WATCHDOG_STORM_QUIESCE_UNVERIFIED"
            self._emit(self.state, count=None, detail=type(exc).__name__)
        self.terminal = True
        return self.state

    def _run(self) -> None:
        # Deadline is measured from the *initial prelaunch observation*;
        # never refresh it on worker startup or silently outlive coverage.
        deadline = self.started + self.max_seconds
        while not self.terminal:
            remaining = deadline - self.clock()
            if remaining <= 0:
                current = stop_status(self.root)
                if current["state"] == "RUN_PERMITTED":
                    self._latch("AUTOMATION_FAILURE")
                self.state = "WATCHDOG_RUNTIME_DEADLINE_STOPPED"
                self.terminal = True
                self._emit(self.state, detail="MONITOR_ENDED_BEFORE_PRODUCTION_RUN")
                break
            if self._stop_event.wait(min(self.interval, remaining)):
                break
            try:
                self.sample_once()
            except Exception as exc:  # noqa: BLE001 - fail closed on observer fault
                self._latch("PROCESS_INVENTORY_UNTRUSTWORTHY")
                self.state = "WATCHDOG_UNEXPECTED_FAILURE"
                self._emit(self.state, detail=type(exc).__name__)
                self.terminal = True

    def __enter__(self) -> "StormWatchdog":
        self.arm()
        if not self.terminal:
            self._worker = threading.Thread(
                target=self._run, name="BetterInstinctsStormWatchdog", daemon=False,
            )
            self._worker.start()
        return self

    def __exit__(self, *_exc) -> None:
        if (self._worker is not None and self.auto_quiesce
                and not self.quiesce_attempted and
                stop_status(self.root).get("reason") == "SPAWN_STORM"):
            # The game can grow from 2-3 to hundreds after the launching
            # subprocess returns. Keep this *bounded* observer alive for
            # a short containment tail rather than abandon the incident.
            self._stop_event.wait(5.0)
        self._stop_event.set()
        if self._worker is not None:
            # The quiesce owner has a 120s aggregate budget plus final
            # inventory. The non-daemon worker cannot be abandoned by process
            # exit while those bounded Sims-only operations are in flight.
            self._worker.join(timeout=QUIESCE_BUDGET_SECONDS + 30.0
                              if self.quiesce_attempted
                              else FAST_INVENTORY_TIMEOUT_SECONDS + 0.5)
            if self._worker.is_alive():
                self._latch("SPAWN_STORM" if self.quiesce_attempted
                            else "PROCESS_INVENTORY_UNTRUSTWORTHY")
                self.state = "WATCHDOG_EXIT_INCOMPLETE_STOP_LATCHED"
                self._emit(self.state)
