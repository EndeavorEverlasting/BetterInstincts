#!/usr/bin/env python3
"""Bounded unattended Sims 4 startup, not an automatic user-save controller.

The player's deliberate invocation of the launcher is the only launch request.
Process enumeration is read-only. A new or existing process is never evidence
that a particular save, menu, household, or Live Mode has been reached.
"""
from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
import io
import json
from pathlib import Path, PureWindowsPath
import re
import subprocess
import sys
import time
from typing import Callable

from scripts.activity_control import require_permit, request_stop
from betterinstincts.first_run import (
    FirstRunError, discover_game_installs, launch_game, select_game,
)

SIMGAME_NAMES = frozenset({"ts4_x64.exe", "ts4.exe", "ts4_x64_fpb.exe"})
# Feature-preview and retail images both count. More than a small handful after
# dispatch is a recursive spawn storm, not a adoptable host session.
MAX_ADOPTABLE_SIMS_PROCESSES = 3
MAX_TASKLIST_CHARS = 1_000_000
MAX_PROCESS_ROWS = 8192
_CIM_NAME_FILTER = (
    "Name='TS4_x64.exe' OR Name='TS4.exe' OR Name='TS4_x64_fpb.exe'"
)


def read_sims_processes(
    runner: Callable[..., object] = subprocess.run,
) -> dict[int, str]:
    """Return observed Sims basename/PID pairs; never scan drives or save data.

    Fail closed on an untrustworthy Windows process inventory rather than
    risk launching a second instance or attaching to the wrong process.
    """
    if sys.platform != "win32":
        raise FirstRunError("LOCAL_WINDOWS_GAME_HOST_REQUIRED")
    try:
        result = runner(
            ["tasklist", "/FO", "CSV", "/NH"], capture_output=True,
            text=True, check=True, timeout=8,
        )
        output = result.stdout
        if not isinstance(output, str) or not output or len(output) > MAX_TASKLIST_CHARS:
            raise FirstRunError("PROCESS_INVENTORY_UNAVAILABLE_OR_TOO_LARGE")
        rows = list(csv.reader(io.StringIO(output)))
        if not rows or len(rows) > MAX_PROCESS_ROWS:
            raise FirstRunError("PROCESS_INVENTORY_UNAVAILABLE_OR_TOO_LARGE")
        found: dict[int, str] = {}
        for row in rows:
            # tasklist /FO CSV /NH returns five columns for each process.
            # An INFO/error line or truncated output must never mean "no Sims".
            if len(row) != 5 or not row[0].strip() or not row[1].strip().isdecimal():
                raise FirstRunError("PROCESS_INVENTORY_UNTRUSTWORTHY")
            if row[0].casefold() not in SIMGAME_NAMES:
                continue
            pid = int(row[1].strip())
            if pid <= 0 or pid in found:
                raise FirstRunError("SIMS_PROCESS_ID_UNTRUSTWORTHY")
            found[pid] = row[0]
        return found
    except (OSError, UnicodeError, subprocess.SubprocessError, csv.Error) as exc:
        raise FirstRunError("PROCESS_INVENTORY_UNAVAILABLE") from exc


def _checked_process_inventory(inventory: object) -> dict[int, str]:
    """Require a complete, trusted read-only process snapshot at every gate."""
    if not isinstance(inventory, dict) or any(
        type(pid) is not int or pid <= 0 or not isinstance(name, str)
        or name.casefold() not in SIMGAME_NAMES
        for pid, name in inventory.items()
    ):
        raise FirstRunError("INVALID_PROCESS_INVENTORY")
    return inventory


def select_unique_install(installs: list[Path]) -> Path:
    """Count distinct installed Game/Bin roots, not 32-bit and 64-bit exes.

    The 64-bit executable is preferred when both recognized binaries belong
    to exactly one validated installation. Never pick between separate roots.
    """
    if len(installs) <= 1:
        return select_game(installs)
    checked = [select_game([], candidate) for candidate in installs]
    roots = {str(path.parent).casefold() for path in checked}
    if len(roots) != 1:
        raise FirstRunError("MULTIPLE_SIMS4_INSTALLATIONS_SELECT_ONE")
    preferred = min(checked, key=lambda path: (
        path.name.casefold() != "ts4_x64.exe", str(path).casefold(),
    ))
    return preferred


def auto_start(
    *,
    process_reader: Callable[[], dict[int, str]] = read_sims_processes,
    discoverer: Callable[[], list[Path]] = discover_game_installs,
    launcher: Callable[..., dict] = launch_game,
) -> dict:
    """Launch only for one proven install and no already-running Sims process.

    User-save selection remains explicitly outside automatic authority.
    A process ID from Popen is a dispatch receipt; tasklist may find a
    distinct game PID when EA/Steam launchers hand off the child.
    """
    if sys.platform != "win32":
        raise FirstRunError("LOCAL_WINDOWS_GAME_HOST_REQUIRED")
    require_permit(Path(__file__).resolve().parents[1])
    before = _checked_process_inventory(process_reader())
    if len(before) > 1:
        return {
            "state": "BLOCKED_MULTIPLE_ACTIVE_GAMES",
            "observed_process_ids": sorted(before),
            "automatic_input": False,
            "save_selection": "PLAYER_ONLY_NO_AUTOMATIC_RESUME",
            "proof_ceiling": "PROCESS_NAMES_ONLY_NO_GAME_SCENE_PROOF",
        }
    if len(before) == 1:
        return {
            "state": "GAME_ALREADY_RUNNING_NO_DUPLICATE_LAUNCH",
            "observed_process_id": next(iter(before)),
            "automatic_input": False,
            "save_selection": "PLAYER_ONLY_NO_AUTOMATIC_RESUME",
            "menu_state": "NOT_OBSERVED",
            "proof_ceiling": "PROCESS_NAME_ONLY_NOT_GAME_OR_SAVE_CERTIFIED",
        }
    try:
        target = select_unique_install(discoverer())
    except FirstRunError as exc:
        if str(exc) not in {
            "SIMS4_NOT_FOUND_SELECT_INSTALLED_EXE",
            "MULTIPLE_SIMS4_INSTALLATIONS_SELECT_ONE",
        }:
            raise
        return {
            "state": "GAME_SELECTION_REQUIRED",
            "reason": str(exc),
            "automatic_input": False,
            "save_selection": "PLAYER_ONLY_NO_AUTOMATIC_RESUME",
            "proof_ceiling": "NO_GAME_LAUNCHED",
        }
    # Recheck after path selection: a concurrently started game wins.
    if _checked_process_inventory(process_reader()):
        raise FirstRunError("SIMS_STARTED_DURING_PREFLIGHT_NO_DUPLICATE_LAUNCH")
    require_permit(Path(__file__).resolve().parents[1])
    dispatched = launcher(target, user_clicked_launch=True)
    if dispatched.get("state") != "GAME_LAUNCH_DISPATCHED_NOT_LIVE_MODE":
        raise FirstRunError("GAME_DISPATCH_RESULT_UNTRUSTWORTHY")
    # Read-only post-dispatch snapshot; no guesses from the launcher PID.
    try:
        after = _checked_process_inventory(process_reader())
        observation_state = "PROCESS_NAME_SNAPSHOT_OBSERVED"
    except FirstRunError:
        # A game launch has already been dispatched. Any post-dispatch
        # inventory failure is unknown outcome, never an adoptable session or
        # a permit for another attempt. Do not mislabel sensor failure as a
        # verified spawn storm; they share the persistent stop requirement.
        request_stop(Path(__file__).resolve().parents[1], "PROCESS_INVENTORY_UNTRUSTWORTHY")
        return {
            "state": "BLOCKED_POST_DISPATCH_INVENTORY_UNTRUSTWORTHY",
            "reason": "POST_DISPATCH_PROCESS_IDENTITY_UNVERIFIED",
            "game_executable": str(target),
            "dispatch_process_id": dispatched.get("process_id"),
            "observed_game_process_id": None,
            "observed_process_count": None,
            "process_observation_state": "PROCESS_INVENTORY_UNAVAILABLE_AFTER_DISPATCH",
            "menu_state": "NOT_OBSERVED",
            "automatic_input": False,
            "save_selection": "PLAYER_ONLY_NO_AUTOMATIC_RESUME",
            "next_step": "Keep automation stopped; inspect the host without another launch.",
            "proof_ceiling": "GAME_DISPATCH_ONLY_PROCESS_INVENTORY_UNTRUSTWORTHY",
        }
    observed = sorted(after)
    if len(observed) > MAX_ADOPTABLE_SIMS_PROCESSES:
        request_stop(Path(__file__).resolve().parents[1], "SPAWN_STORM")
        return {
            "state": "BLOCKED_GAME_SPAWN_STORM",
            "reason": "POST_DISPATCH_SIMS_PROCESS_COUNT_EXCEEDED",
            "game_executable": str(target),
            "dispatch_process_id": dispatched.get("process_id"),
            "observed_game_process_id": None,
            "observed_process_count": len(observed),
            "observed_process_ids": observed,
            "process_observation_state": observation_state,
            "menu_state": "NOT_OBSERVED",
            "automatic_input": False,
            "save_selection": "PLAYER_ONLY_NO_AUTOMATIC_RESUME",
            "next_step": (
                "Stop the runaway Sims process tree on the host, restore a "
                "single stable TS4 process, then rerun Play. Do not adopt "
                "an ambiguous multi-process session."
            ),
            "proof_ceiling": "PROCESS_DISPATCH_ONLY_SPAWN_STORM_NOT_ADOPTED",
        }
    if len(observed) > 1:
        # Even 2-3 Sims executable identities after one dispatch cannot be
        # adopted as a single safe game. The >3 case above is a stronger
        # positively observed storm signal; this smaller case is ambiguity.
        request_stop(Path(__file__).resolve().parents[1], "AUTOMATION_FAILURE")
        return {
            "state": "BLOCKED_MULTIPLE_GAME_PROCESSES_AFTER_DISPATCH",
            "reason": "AMBIGUOUS_SIMS_PROCESS_IDENTITIES",
            "observed_process_count": len(observed),
            "observed_process_ids": observed,
            "observed_game_process_id": None,
            "automatic_input": False,
            "save_selection": "PLAYER_ONLY_NO_AUTOMATIC_RESUME",
            "proof_ceiling": "MULTIPLE_GAME_PROCESSES_NOT_ADOPTED",
        }
    return {
        "state": "GAME_LAUNCH_DISPATCHED_SAVE_HANDOFF",
        "game_executable": str(target),
        "dispatch_process_id": dispatched.get("process_id"),
        "observed_game_process_id": observed[0] if len(observed) == 1 else None,
        "observed_process_count": len(observed),
        "process_observation_state": observation_state,
        "menu_state": "NOT_OBSERVED",
        "automatic_input": False,
        "save_selection": "PLAYER_ONLY_NO_AUTOMATIC_RESUME",
        "next_step": "The Sims 4 owns loading; choose and verify the save in the game.",
        "proof_ceiling": "PROCESS_DISPATCH_AND_OPTIONAL_NAME_ONLY_NOT_SAVE_OR_LIVE_MODE",
    }


@dataclass(frozen=True)
class GameProcess:
    """Identity of one observed Windows process for a single local host."""

    pid: int
    creation_ticks: str
    executable: str
    game_version: str | None = None


def read_game_processes(runner: Callable[..., object] = subprocess.run) -> tuple[GameProcess, ...]:
    """Observe exact Sims images and creation times without touching game files."""
    if sys.platform != "win32":
        raise FirstRunError("LOCAL_WINDOWS_GAME_HOST_REQUIRED")
    command = (
        "[Console]::OutputEncoding = [Text.UTF8Encoding]::new(); "
        "$ErrorActionPreference = 'Stop'; "
        "$rows = @(Get-CimInstance Win32_Process "
        f"-Filter \"{_CIM_NAME_FILTER}\" | ForEach-Object {{ "
        "[pscustomobject]@{pid=$_.ProcessId; "
        "creation_ticks=$_.CreationDate.ToUniversalTime().Ticks.ToString(); "
        "executable=$_.ExecutablePath; "
        "game_version=$(if ($_.ExecutablePath) { "
        "try { [Diagnostics.FileVersionInfo]::GetVersionInfo($_.ExecutablePath).FileVersion } "
        "catch { $null } })} }); "
        "ConvertTo-Json -InputObject $rows -Compress"
    )
    try:
        result = runner(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
            capture_output=True, encoding="utf-8", check=True, timeout=8,
        )
        if len(result.stdout) > 32_768:
            raise ValueError("oversized output")
        rows = json.loads(result.stdout)
        # Spawn storms can exceed dozens of images; keep a hard upper bound
        # large enough to observe them without treating the storm as sensor failure.
        if not isinstance(rows, list) or len(rows) > 4096:
            raise ValueError("invalid rows")
        observations = []
        for row in rows:
            pid, ticks, executable = row["pid"], row["creation_ticks"], row["executable"]
            image = PureWindowsPath(executable)
            if (type(pid) is not int or pid <= 0 or not isinstance(ticks, str)
                    or not re.fullmatch(r"[1-9][0-9]{14,18}", ticks)
                    or not image.is_absolute() or image.name.casefold() not in SIMGAME_NAMES
                    or image.parent.name.casefold() != "bin"
                    or image.parent.parent.name.casefold() != "game"):
                raise ValueError("invalid process identity")
            version = row.get("game_version")
            if not isinstance(version, str) or not re.fullmatch(r"[0-9]+(?:\.[0-9]+){3}", version):
                version = None
            observations.append(GameProcess(pid, ticks, str(image).casefold(), version))
        if len({row.pid for row in observations}) != len(observations):
            raise ValueError("duplicate process identity")
        return tuple(observations)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        raise FirstRunError("GAME_PROCESS_IDENTITY_UNAVAILABLE") from exc


def require_same_game_process(expected: GameProcess) -> None:
    if read_game_processes() != (expected,):
        raise FirstRunError("GAME_PROCESS_CHANGED_REOBSERVE_SCENE_AND_SAVE")


def observe_launched_process(game: dict) -> GameProcess:
    """Poll only a just-dispatched executable. Never adopt a replacement PID."""
    if game["state"] == "GAME_ALREADY_RUNNING_NO_DUPLICATE_LAUNCH":
        observed = game.get("observed_game_process")
        if not observed:
            raise ValueError("EXISTING_GAME_PROCESS_IDENTITY_UNVERIFIED")
        current = read_game_processes()
        if len(current) != 1 or asdict(current[0]) != observed:
            raise ValueError("GAME_PROCESS_CHANGED_REOBSERVE_SCENE_AND_SAVE")
        return current[0]
    if game.get("process_observation_state") == "PROCESS_INVENTORY_UNAVAILABLE_AFTER_DISPATCH":
        raise ValueError("PROCESS_INVENTORY_UNAVAILABLE_AFTER_DISPATCH")
    expected = str(PureWindowsPath(game["game_executable"])).casefold()
    initial = game.get("observed_game_process")
    for attempt in range(8):
        current = read_game_processes()
        if len(current) == 1 and current[0].executable == expected:
            if initial is not None and asdict(current[0]) != initial:
                raise ValueError("GAME_PROCESS_CHANGED_REOBSERVE_SCENE_AND_SAVE")
            return current[0]
        if initial is not None or current:
            raise ValueError("GAME_PROCESS_CHANGED_REOBSERVE_SCENE_AND_SAVE")
        if attempt < 7:
            time.sleep(1)
    raise ValueError("GAME_PROCESS_NOT_OBSERVED_AFTER_DISPATCH")
