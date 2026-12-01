"""Read-only recovery triage for BetterInstincts startup operations.

This module NEVER clicks, installs packages, reads game saves, or grants control.
Actual host effects remain with the existing admitted game adapters.
"""
from __future__ import annotations

import argparse
import ast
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


def inspect_source_dependencies(root: Path = ROOT) -> dict:
    """Check the actual current owners, not a guessed install requirement.

    AST inspection proves source routing only, not that Windows libraries are
    installed or that an input adapter has current game authority.
    """
    game_path = root / "scripts" / "game_host.py"
    blocker_path = root / "scripts" / "menu_blockers.py"
    game = game_path.read_text(encoding="utf-8")
    blocker = blocker_path.read_text(encoding="utf-8")
    game_tree = ast.parse(game)
    blocker_tree = ast.parse(blocker)
    nav = next((node for node in game_tree.body
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and node.name == "dispatch_navigation"), None)
    if nav is None:
        raise ValueError("TEMPLATE_NAVIGATION_OWNER_MISSING")
    pyauto = any(isinstance(node, ast.Import)
                 and any(alias.name == "pyautogui" for alias in node.names)
                 for node in ast.walk(nav))
    pyauto_error = "PYAutoGUI_NOT_INSTALLED" in ast.get_source_segment(game, nav)
    win32_input = any(isinstance(node, ast.ImportFrom)
                      and node.module == "scripts.win32_input"
                      and any(alias.name == "send_click" for alias in node.names)
                      for node in ast.walk(blocker_tree))
    hidden_pyauto = any(isinstance(node, (ast.Import, ast.ImportFrom))
                        and ((isinstance(node, ast.Import)
                              and any(alias.name == "pyautogui" for alias in node.names))
                             or (isinstance(node, ast.ImportFrom)
                                 and node.module == "pyautogui"))
                        for node in ast.walk(blocker_tree))
    if not pyauto or not pyauto_error or not win32_input or hidden_pyauto:
        raise ValueError("STARTUP_DEPENDENCY_SOURCE_DRIFT")
    return {"template_navigation_imports_pyautogui": True,
            "template_navigation_reports_missing_pyautogui": True,
            "memory_blocker_imports_win32_click": True,
            "memory_blocker_imports_pyautogui": False,
            "proof_ceiling": "SOURCE_ONLY_NOT_WINDOWS_INSTALL_OR_GAME_PROOF"}


def assess(
    operation: str,
    *,
    win32_available: bool | None = None,
    pyautogui_available: bool | None = None,
    alternate_navigator_verified: bool = False,
    modal_present: bool | None = None,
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
        if modal_present is None:
            return result("RECOVER_MODAL_OBSERVATION", "OBSERVE_CURRENT_MODAL_PRESENT_OR_ABSENT")
        if modal_present is False:
            return result("ALREADY_CLEAR", "OBSERVE_FRESH_MAIN_MENU")
        if not modal_known:
            return result("OPERATOR_DECISION_REQUIRED", "CLASSIFY_UNKNOWN_MODAL_WITH_PLAYER", "player")
        if not target_fresh:
            return result("RECOVER_FRESH_MODAL_TARGET", "CAPTURE_CLIENT_AND_RESOLVE_CURRENT_X")
        if win32_available is None:
            return result("INSPECT_WIN32_ADAPTER", "VERIFY_CURRENT_HOST_WIN32_CAPABILITY")
        if win32_available is False:
            return result("RECOVER_WIN32_ADAPTER", "INSPECT_EXISTING_WIN32_INPUT_AND_HOST_CAPABILITIES")
        if not host_admitted:
            return result("HOST_ADMISSION_REQUIRED", "RECHECK_PID_SCENE_IDLE_FOCUS_AND_INPUT_LEASE", "host")
        return result("READY_FOR_GUARDED_HOST_DISPATCH", "DISMISS_ONCE_AND_INDEPENDENTLY_READ_BACK", "host")

    # This is the *existing* PyAutoGUI template adapter, not all possible loaders.
    if pyautogui_available is None and not alternate_navigator_verified:
        return result("INSPECT_TEMPLATE_ADAPTER", "PROBE_PYAUTOGUI_IN_SELECTED_PYTHON_INTERPRETER")
    if pyautogui_available is False and not alternate_navigator_verified:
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
    for name in ("win32", "pyautogui"):
        option = name + "_available"
        group = parser.add_mutually_exclusive_group()
        group.add_argument("--" + name + "-available", action="store_const",
                           const=True, dest=option, default=None)
        group.add_argument("--" + name + "-missing", action="store_const",
                           const=False, dest=option)
    modal = parser.add_mutually_exclusive_group()
    modal.add_argument("--modal-present", action="store_const",
                       const=True, dest="modal_present", default=None)
    modal.add_argument("--modal-absent", action="store_const",
                       const=False, dest="modal_present")
    for flag in ("alternate_navigator_verified", "modal_known", "target_fresh",
                 "save_authorized", "host_admitted", "human_active", "unresolved_effect"):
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
