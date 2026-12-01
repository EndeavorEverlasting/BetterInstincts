"""Read-only recovery triage for BetterInstincts startup operations.

This module NEVER clicks, installs packages, reads game saves, or grants control.
Actual host effects remain with the existing admitted game adapters.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Mapping

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "contracts" / "startup-recovery.v1.json"
OPERATIONS = ("dismiss_memory_boost", "load_authorized_dev_save")


def load_contract(path: Path = CONTRACT) -> dict:
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 24000:
        raise ValueError("STARTUP_RECOVERY_CONTRACT_UNAVAILABLE")
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != "betterinstincts.startup-recovery/v1":
        raise ValueError("STARTUP_RECOVERY_CONTRACT_MISMATCH")
    operations = data.get("operations")
    if not isinstance(operations, dict) or set(operations) != set(OPERATIONS):
        raise ValueError("STARTUP_RECOVERY_OPERATIONS_INVALID")
    if operations["dismiss_memory_boost"].get("pyautogui_required") is not False:
        raise ValueError("MEMORY_BOOST_DEPENDENCY_DRIFT")
    if operations["load_authorized_dev_save"].get("pyautogui_required_for_template_path") is not True:
        raise ValueError("TEMPLATE_NAVIGATION_DEPENDENCY_DRIFT")
    return data


def assess(
    operation: str,
    *,
    win32_available: bool = False,
    pyautogui_available: bool = False,
    alternate_navigator_verified: bool = False,
    modal_present: bool = False,
    modal_known: bool = False,
    target_fresh: bool = False,
    save_authorized: bool = False,
    host_admitted: bool = False,
    human_active: bool = False,
    unresolved_effect: bool = False,
) -> dict:
    """Classify an *attested* local observation, never discover host state."""
    cfg = load_contract()
    if operation not in cfg["operations"]:
        raise ValueError("UNKNOWN_STARTUP_OPERATION")
    def result(state: str, next_gate: str, owner: str = "repository") -> dict:
        return {
            "schema": "betterinstincts.startup-recovery-assessment/v1",
            "operation": operation, "state": state,
            "next_gate": next_gate, "owner": owner,
            "control_permit": None,
            "proof_ceiling": "POLICY_ONLY_NOT_GAME_EFFECT",
        }

    # These gates outrank interface/dependency recovery.
    if human_active:
        return result("YIELD_TO_PLAYER", "REOBSERVE_AFTER_PLAYER_RELEASE", "player")
    if unresolved_effect:
        return result("RECONCILE_EFFECT_FIRST", "OBSERVE_CURRENT_OUTCOME_BEFORE_RETRY", "host")
    if operation == "load_authorized_dev_save" and not save_authorized:
        return result("DENY_PROTECTED_OR_UNATTESTED_SAVE", "RECOVER_EXPLICIT_LAB_REGISTRY_PROVENANCE", "save_policy")

    if operation == "dismiss_memory_boost":
        if not modal_present:
            return result("ALREADY_CLEAR", "OBSERVE_FRESH_MAIN_MENU")
        if not modal_known:
            return result("OPERATOR_DECISION_REQUIRED", "CLASSIFY_UNKNOWN_MODAL_WITH_PLAYER", "player")
        if not target_fresh:
            return result("RECOVER_FRESH_MODAL_TARGET", "CAPTURE_CLIENT_AND_RESOLVE_CURRENT_X")
        if not win32_available:
            return result("RECOVER_WIN32_ADAPTER", "INSPECT_EXISTING_WIN32_INPUT_AND_HOST_CAPABILITIES")
        if not host_admitted:
            return result("HOST_ADMISSION_REQUIRED", "RECHECK_PID_SCENE_IDLE_FOCUS_AND_INPUT_LEASE", "host")
        return result("READY_FOR_GUARDED_HOST_DISPATCH", "DISMISS_ONCE_AND_INDEPENDENTLY_READ_BACK", "host")

    # This is the *existing* PyAutoGUI template adapter, not all possible loaders.
    if not pyautogui_available and not alternate_navigator_verified:
        return result("RECOVER_TEMPLATE_ADAPTER", "VERIFY_LOCAL_INTERPRETER_AND_EXISTING_SUPPORTED_NAVIGATOR")
    if not target_fresh:
        return result("RECOVER_FRESH_SAVE_TARGET", "OBSERVE_CURRENT_SAVE_PICKER_AND_EXACT_SLOT")
    if not host_admitted:
        return result("HOST_ADMISSION_REQUIRED", "RECHECK_PID_SCENE_IDLE_FOCUS_AND_INPUT_LEASE", "host")
    if not pyautogui_available:
        return result("VERIFY_ALTERNATE_NAVIGATOR", "VERIFY_ACTUAL_ALTERNATE_BINDING_BEFORE_EFFECT", "host")
    return result("READY_FOR_GUARDED_HOST_DISPATCH", "NAVIGATE_AND_VERIFY_SAVE_HOUSEHOLD_AND_ROSTER", "host")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--operation", choices=OPERATIONS, required=True)
    for flag in ("win32_available", "pyautogui_available", "alternate_navigator_verified",
                 "modal_present", "modal_known", "target_fresh", "save_authorized",
                 "host_admitted", "human_active", "unresolved_effect"):
        parser.add_argument("--" + flag.replace("_", "-"), action="store_true")
    args = parser.parse_args(argv)
    try:
        print(json.dumps(assess(**vars(args)), sort_keys=True))
    except (ValueError, OSError, TypeError, json.JSONDecodeError) as exc:
        print(json.dumps({"state": "BLOCKED", "reason": str(exc)}, sort_keys=True))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
