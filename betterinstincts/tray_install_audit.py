"""Read-only Windows/portable Sims 4 Tray extraction and provenance audit.

No copy, extraction, deletion, network, game process inspection or restart.
A ZIP is only archive evidence. Direct Tray root presence does NOT prove
My Library loaded the lot or that a placement changed the active save.
"""
from __future__ import annotations

import ctypes
import hashlib
import os
import sys
import uuid
from pathlib import Path
from typing import Mapping

from betterinstincts.offline_content_boundary import (
    OfflineContentError,
    inspect_tray_archive,
)

MAX_TRAY_ENTRIES = 8192
MAX_CHILD_DIRECTORIES = 64
MAX_LOT_FILE_BYTES = 12_000_000
LOT_EXTENSIONS = frozenset({".trayitem", ".blueprint", ".bpi"})


class TrayAuditError(ValueError):
    """No filesystem mutations have occurred when raised."""


def windows_documents_known_folder() -> Path:
    """Read actual Windows Documents KnownFolder, including OneDrive redirect.

    Never guess from %USERPROFILE% when Windows KnownFolder is unavailable.
    Windows host must independently test this native shell read.
    """
    if sys.platform != "win32":
        raise TrayAuditError("WINDOWS_NATIVE_KNOWN_FOLDER_REQUIRES_WINDOWS")
    try:
        class GUID(ctypes.Structure):
            _fields_ = [
                ("data1", ctypes.c_uint32),
                ("data2", ctypes.c_uint16),
                ("data3", ctypes.c_uint16),
                ("data4", ctypes.c_uint8 * 8),
            ]
        u = uuid.UUID("FDD39AD0-238F-46AF-ADB4-6C85480369C7")
        guid = GUID.from_buffer_copy(u.bytes_le)
        result = ctypes.c_wchar_p()
        shell = ctypes.windll.shell32
        shell.SHGetKnownFolderPath.argtypes = [
            ctypes.POINTER(GUID), ctypes.c_uint32, ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_wchar_p),
        ]
        shell.SHGetKnownFolderPath.restype = ctypes.c_long
        hr = shell.SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(result))
        if hr != 0 or not result.value:
            raise TrayAuditError("WINDOWS_DOCUMENTS_KNOWN_FOLDER_UNAVAILABLE")
        try:
            return Path(result.value)
        finally:
            memory = ctypes.windll.ole32.CoTaskMemFree
            memory.argtypes = [ctypes.c_void_p]
            memory.restype = None
            memory(ctypes.cast(result, ctypes.c_void_p))
    except (AttributeError, OSError, ValueError) as exc:
        raise TrayAuditError("WINDOWS_DOCUMENTS_KNOWN_FOLDER_UNAVAILABLE") from exc


def propose_local_tray(*, documents: Path | None = None) -> dict:
    """Propose ONE local path for human/host verification; no directory walk."""
    folder = Path(documents) if documents is not None else windows_documents_known_folder()
    if not folder.is_absolute() or folder.is_symlink():
        raise TrayAuditError("DOCUMENTS_ROOT_NOT_ATTESTED")
    expected = folder / "Electronic Arts" / "The Sims 4" / "Tray"
    return {
        "state": "KNOWN_FOLDER_TRAY_CANDIDATE_ONLY",
        "tray_root": str(expected),
        "exists": expected.is_dir() and not expected.is_symlink(),
        "authoritative_active_game_folder": False,
        "execute_allowed": False,
        "network_allowed": False,
        "proof_ceiling": "OS_DOCUMENTS_CANDIDATE_NOT_ACTIVE_GAME_ROOT",
    }


def _validate_tray_root(root: Path) -> None:
    if (root.name.casefold() != "tray" or not root.is_absolute()
            or not root.is_dir() or root.is_symlink()):
        raise TrayAuditError("EXPLICIT_TRAY_ROOT_REQUIRED")
    for parent in root.parents:
        if parent.is_symlink():
            raise TrayAuditError("TRAY_ANCESTOR_SYMLINK_UNVERIFIED")


def _direct_directory(root: Path) -> dict[str, Path]:
    """Enumerate only one directory, never follow folders or recurse."""
    entries = {}
    for n, item in enumerate(root.iterdir(), 1):
        if n > MAX_TRAY_ENTRIES:
            raise TrayAuditError("TRAY_ENTRY_BUDGET_EXCEEDED")
        key = item.name.casefold()
        if key in entries:
            raise TrayAuditError("CASE_COLLISION_IN_TRAY")
        entries[key] = item
    return entries


def _file_digest(path: Path, expected_bytes: int, expected_sha: str) -> str:
    if path.is_symlink() or not path.is_file():
        return "UNSAFE_TARGET"
    if expected_bytes <= 0 or expected_bytes > MAX_LOT_FILE_BYTES:
        return "OVERSIZE_EXPECTED"
    if path.stat().st_size != expected_bytes:
        return "SIZE_MISMATCH"
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while True:
            chunk = stream.read(65_536)
            if not chunk:
                break
            digest.update(chunk)
    return "HASH_MATCH" if digest.hexdigest() == expected_sha else "HASH_MISMATCH"


def _compare_one_directory(root: Path, expected: list[Mapping]) -> dict:
    observed = _direct_directory(root)
    matches = []
    absent = []
    failures = []
    for row in expected:
        filename = row["file"]
        actual = observed.get(filename.casefold())
        if actual is None:
            absent.append(filename)
            continue
        state = _file_digest(actual, row["bytes"], row["sha256"])
        if state == "HASH_MATCH":
            matches.append(filename)
        else:
            failures.append({"file": filename, "reason": state})
    return {"matching": matches, "missing": absent, "mismatched": failures}


def audit_extracted_lot(*, tray_root: Path, archive_path: Path) -> dict:
    """Compare creator archive files against direct Tray root and one wrapper.

    Never change files. Never infer game-side Library visibility from hashes.
    """
    root = Path(tray_root)
    _validate_tray_root(root)
    try:
        inspected = inspect_tray_archive(Path(archive_path))
    except OfflineContentError as exc:
        raise TrayAuditError("SOURCE_ARCHIVE_NOT_ADMITTED:" + str(exc)) from exc
    expected = [row for row in inspected["contents"]
                if row["type"] in LOT_EXTENSIONS]
    if len(expected) < 3 or len(expected) > 64:
        raise TrayAuditError("ARCHIVE_LOT_COMPONENTS_UNVERIFIED")
    direct = _compare_one_directory(root, expected)
    basic = {
        "schema": "betterinstincts.tray-extraction-audit/v1",
        "archive_sha256": inspected["archive_sha256"],
        "expected_components": len(expected),
        "direct": direct,
        "execute_allowed": False,
        "move_allowed": False,
        "overwrite_allowed": False,
        "restart_allowed": False,
        "network_allowed": False,
        "game_library_observed": False,
        "game_build_verified": False,
        "native_callback_verified": False,
        "proof_ceiling": "OFFLINE_TRAY_BYTES_ONLY_NO_GAME_LIBRARY_OR_GAMEPLAY_PROOF",
    }
    if direct["mismatched"]:
        return {**basic, "state": "TRAY_FILE_COLLISION_HOLD",
                "next": "Preserve all files; reconcile collisions without overwriting."}
    if len(direct["matching"]) == len(expected):
        return {**basic, "state": "DIRECT_TRAY_FILES_VERIFIED",
                "next": "Observe local My Library with operator, then independent game readback."}
    directories = []
    for child in _direct_directory(root).values():
        if child.is_symlink():
            continue
        if child.is_dir():
            directories.append(child)
            if len(directories) > MAX_CHILD_DIRECTORIES:
                raise TrayAuditError("TRAY_WRAPPER_BUDGET_EXCEEDED")
    candidates = []
    for folder in directories:
        match = _compare_one_directory(folder, expected)
        if match["mismatched"]:
            continue
        if len(match["matching"]) == len(expected):
            candidates.append(folder.name)
    if direct["matching"]:
        state = "PARTIAL_DIRECT_TRAY_HOLD"
    elif len(candidates) == 1:
        state = "ONE_WRAPPER_FOLDER_DETECTED"
    elif len(candidates) > 1:
        state = "MULTIPLE_WRAPPER_FOLDERS_HOLD"
    else:
        state = "LOT_NOT_VERIFIED_IN_SELECTED_TRAY"
    return {**basic, "state": state, "wrapper_candidates": candidates,
            "next": ("A single wrapper contains the exact ZIP lot bytes; operator may "
                     "choose whether to move only reviewed components into Tray root."
                     if state == "ONE_WRAPPER_FOLDER_DETECTED" else
                     "Verify selected active game Documents/Tray root, ZIP and component files.")}


def summary_without_archive(*, tray_root: Path) -> dict:
    """Count direct lot extensions without claiming any particular lot exists."""
    root = Path(tray_root)
    _validate_tray_root(root)
    entries = _direct_directory(root)
    counts = {extension: 0 for extension in sorted(LOT_EXTENSIONS)}
    folders = 0
    for item in entries.values():
        if item.is_symlink():
            continue
        if item.is_dir():
            folders += 1
        elif item.is_file() and item.suffix.casefold() in counts:
            counts[item.suffix.casefold()] += 1
    return {
        "state": "TRAY_ROOT_SCOPED_INVENTORY_ONLY",
        "direct_lot_file_counts": counts,
        "immediate_subfolder_count": folders,
        "specific_archive_match_proved": False,
        "game_library_observed": False,
        "execute_allowed": False,
        "network_allowed": False,
        "proof_ceiling": "FILE_COUNTS_NOT_LOT_IDENTITY",
    }
