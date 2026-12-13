"""BIMM read-only custom-content refresh advisor.

Evidence labels describe caller input; they are not independently validated
Windows/macOS game/save/process proofs. This module NEVER exits or starts Sims,
touches Tray/Mods/Saves, or authorizes a host effect.
"""
from __future__ import annotations

from pathlib import PurePath

SCHEMA = "betterinstincts.bimm.content-refresh/v1"
PRODUCT = "BetterInstincts Mod Manager (BIMM)"
MIN_IDLE_MS = 15_000
KNOWN_KINDS = (
    "TRAY_LOT", "TRAY_ROOM", "TRAY_HOUSEHOLD", "TRAY_UNCLASSIFIED",
    "PACKAGE_CC", "PACKAGE_GAME_MOD", "PACKAGE_UNCLASSIFIED",
    "SCRIPT_MOD", "IN_GAME_LIBRARY_ITEM", "UNKNOWN",
)
SAVE_STATES = ("UNKNOWN", "UNSAVED", "SAVING", "FAILED", "PERSISTED_CURRENT")


def infer_content_kind(filename: str) -> dict:
    """Safe filename-only hint; no disk reads, archive extraction or identity claims."""
    if not isinstance(filename, str) or not filename or len(filename) > 255:
        raise ValueError("INVALID_ASSET_NAME")
    if "/" in filename or "\\" in filename or filename in (".", ".."):
        raise ValueError("ASSET_NAME_MUST_BE_BASENAME")
    suffix = PurePath(filename).suffix.casefold()
    if suffix in (".trayitem", ".blueprint", ".bpi", ".householdbinary",
                  ".hhi", ".sgi", ".rmi", ".room"):
        kind = "TRAY_UNCLASSIFIED"
    elif suffix == ".package":
        kind = "PACKAGE_UNCLASSIFIED"
    elif suffix == ".ts4script":
        kind = "SCRIPT_MOD"
    else:
        kind = "UNKNOWN"
    return {
        "kind": kind,
        "provenance": "FILENAME_ONLY_UNVERIFIED",
        "note": "A ZIP is not automatically trusted; Tray group kind and package purpose require metadata inspection.",
        "install_authorized": False,
    }


def assess_refresh(
    *,
    content_kind: str,
    import_complete: bool | None = None,
    game_running: bool | None = None,
    content_visible: bool | None = None,
    main_menu_retry: bool = False,
    full_process_restart_attempted: bool = False,
    save_state: str = "UNKNOWN",
    current_save_revision_verified: bool = False,
    idle_ms: int | None = None,
    operator_busy: bool | None = None,
    restart_opt_in: bool = False,
    process_identity_verified: bool = False,
    scene_safe: bool = False,
    desktop_owner_available: bool = False,
    effects_reconciled: bool = False,
) -> dict:
    """Return bounded, read-only restart guidance; never a restart permit.

    Every positive gate is merely *caller reported*. A separate, explicitly
    adopted local host adapter must obtain fresh independent observations,
    re-check them under the exclusive screen lease, and obtain separately
    authorized close+relaunch authority. No adapter is supplied here.
    """
    if content_kind not in KNOWN_KINDS:
        raise ValueError("UNKNOWN_CONTENT_KIND")
    if save_state not in SAVE_STATES:
        raise ValueError("INVALID_SAVE_STATE")
    for name, value in (
        ("import_complete", import_complete), ("game_running", game_running),
        ("content_visible", content_visible), ("operator_busy", operator_busy),
    ):
        if value is not None and type(value) is not bool:
            raise ValueError("INVALID_TRI_STATE:" + name)
    for name, value in (
        ("main_menu_retry", main_menu_retry),
        ("full_process_restart_attempted", full_process_restart_attempted),
        ("current_save_revision_verified", current_save_revision_verified),
        ("restart_opt_in", restart_opt_in),
        ("process_identity_verified", process_identity_verified),
        ("scene_safe", scene_safe),
        ("desktop_owner_available", desktop_owner_available),
        ("effects_reconciled", effects_reconciled),
    ):
        if type(value) is not bool:
            raise ValueError("INVALID_BOOLEAN:" + name)
    if idle_ms is not None and (type(idle_ms) is not int or idle_ms < 0):
        raise ValueError("INVALID_IDLE_AGE")

    report = {
        "schema": SCHEMA,
        "product": PRODUCT,
        "content_kind": content_kind,
        "evidence": "CALLER_REPORTED_NOT_HOST_CERTIFIED",
        "main_menu_retry": main_menu_retry,
        "full_process_restart_attempted": full_process_restart_attempted,
        "state": "UNDETERMINED",
        "refresh_path": "REVIEW",
        "restart_candidate": False,
        "missing_gates": [],
        "execute_allowed": False,
        "gameplay_certified": False,
        "host_revalidation_required": True,
        "note": "No game/process/save observation or restart effect is implemented.",
    }

    def finish(state: str, path: str) -> dict:
        report["state"], report["refresh_path"] = state, path
        return report

    if content_visible is True:
        if full_process_restart_attempted:
            return finish("VISIBLE_AFTER_RESTART_REPORTED", "NONE")
        return finish("CONTENT_ALREADY_VISIBLE", "NONE")
    if import_complete is not True:
        return finish("VERIFY_IMPORT_COMPLETION", "CHECK_EXPLICIT_IMPORT_RECEIPT")
    if content_kind == "UNKNOWN":
        return finish("UNCLASSIFIED_CONTENT", "INSPECT_CONTENT_TYPE_WITHOUT_MUTATION")
    if game_running is False:
        return finish("GAME_STOPPED_NO_RESTART_NEEDED", "NEXT_NORMAL_LAUNCH")
    if game_running is None:
        return finish("GAME_PROCESS_UNOBSERVED", "VERIFY_PROCESS_WITH_NATIVE_ADAPTER")
    if content_visible is None:
        return finish("VISIBILITY_UNOBSERVED", "CHECK_CONTENT_IN_GAME_FIRST")
    if full_process_restart_attempted:
        return finish("RESTART_UNSUCCESSFUL_NO_BLIND_RETRY", "DIAGNOSE_IMPORT_LOCATION_AND_CONTENT")
    if content_kind == "IN_GAME_LIBRARY_ITEM" and not main_menu_retry:
        return finish("REQUERY_IN_GAME_LIBRARY_FIRST", "IN_GAME_GALLERY_REFRESH")
    # An imported file is missing while the game is running. A full process
    # restart is a conservative candidate, NOT a universal proven necessity.
    report["restart_candidate"] = True
    report["refresh_path"] = "FULL_GAME_PROCESS_RESTART_CANDIDATE"
    needs = [
        ("EXPLICIT_OPT_IN", restart_opt_in),
        ("FRESH_PROCESS_IDENTITY", process_identity_verified),
        ("SAVE_PERSISTED_CURRENT", save_state == "PERSISTED_CURRENT"),
        ("CURRENT_SAVE_REVISION", current_save_revision_verified),
        ("TRUSTED_IDLE_GE_15000", idle_ms is not None and idle_ms >= MIN_IDLE_MS),
        ("OPERATOR_NOT_BUSY", operator_busy is False),
        ("SAFE_SCENE_AND_NO_UNSAVED_BUILD_EDITS", scene_safe),
        ("EXCLUSIVE_DESKTOP_OWNER_AVAILABLE", desktop_owner_available),
        ("PENDING_EFFECTS_RECONCILED", effects_reconciled),
    ]
    report["missing_gates"] = [name for name, ok in needs if not ok]
    if report["missing_gates"]:
        report["state"] = "RESTART_DEFERRED_RETAIN_INTENT"
    else:
        report["state"] = "HOST_REVALIDATION_AND_SEPARATE_RESTART_AUTHORITY_REQUIRED"
    return report
