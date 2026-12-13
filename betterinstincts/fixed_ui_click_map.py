"""Fixed-HUD click ledger: record every agent click; learn attested coords.

Moving world/Sim targets are out of scope — use a separate system.
Never SendInput from this module.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Mapping, Optional, Sequence

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "contracts" / "fixed-ui-click-map.v1.json"
DEFAULT_LEDGER = ROOT / "dist" / "game-host" / "fixed-ui-click-ledger.json"
MAX_BYTES = 256_000


class FixedUiClickMapError(ValueError):
    pass


def load_contract(path: Path = CONTRACT) -> dict:
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BYTES:
        raise FixedUiClickMapError("FIXED_UI_CLICK_MAP_CONTRACT_UNSAFE")
    cfg = json.loads(path.read_text(encoding="utf-8"))
    if cfg.get("schema") != "betterinstincts.fixed-ui-click-map/v1":
        raise FixedUiClickMapError("BAD_FIXED_UI_CLICK_MAP_SCHEMA")
    if cfg.get("execute_allowed_default") is not False:
        raise FixedUiClickMapError("FIXED_UI_MAP_MUST_DEFAULT_EXECUTE_FALSE")
    return cfg


def default_ledger_path(cfg: Optional[dict] = None) -> Path:
    cfg = cfg or load_contract()
    rel = str(cfg.get("ledger_path_default") or "dist/game-host/fixed-ui-click-ledger.json")
    path = Path(rel)
    return path if path.is_absolute() else ROOT / path


def empty_ledger(*, profile: str = "1920x1080") -> dict:
    return {
        "schema": "betterinstincts.fixed-ui-click-ledger/v1",
        "profile": profile,
        "targets": {},
        "attempts": [],
        "note": "Append-only click attempts for FIXED HUD only. Moving targets forbidden.",
    }


def load_ledger(path: Path | None = None) -> dict:
    path = Path(path) if path is not None else default_ledger_path()
    if not path.is_file():
        return empty_ledger()
    if path.is_symlink() or path.stat().st_size > MAX_BYTES:
        raise FixedUiClickMapError("FIXED_UI_LEDGER_UNSAFE")
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != "betterinstincts.fixed-ui-click-ledger/v1":
        raise FixedUiClickMapError("BAD_FIXED_UI_LEDGER_SCHEMA")
    if not isinstance(data.get("attempts"), list):
        data["attempts"] = []
    if not isinstance(data.get("targets"), dict):
        data["targets"] = {}
    return data


def save_ledger(ledger: Mapping[str, object], path: Path | None = None) -> Path:
    path = Path(path) if path is not None else default_ledger_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dict(ledger), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def seed_targets_from_contract(cfg: Optional[dict] = None) -> dict:
    """Return seed target rows for the default resolution profile."""
    cfg = cfg or load_contract()
    seeds = cfg.get("seed_targets_1920x1080") or {}
    if not isinstance(seeds, Mapping):
        raise FixedUiClickMapError("SEED_TARGETS_REQUIRED")
    out: dict[str, dict] = {}
    for tid, row in seeds.items():
        if not isinstance(row, Mapping):
            continue
        xy = row.get("client_xy")
        if not (
            isinstance(xy, (list, tuple))
            and len(xy) == 2
            and all(isinstance(v, int) for v in xy)
        ):
            continue
        out[str(tid)] = {
            "target_id": str(tid),
            "role": str(row.get("role") or ""),
            "client_xy": [int(xy[0]), int(xy[1])],
            "status": str(row.get("status") or "CANDIDATE"),
            "hit_count": 0,
            "miss_count": 0,
            "wrong_control_count": 0,
            "notes": str(row.get("notes") or ""),
            "roster_index": row.get("roster_index"),
            "display_name_hint": row.get("display_name_hint"),
            "attested": False,
        }
    return out


def ensure_seeded_ledger(ledger: dict | None = None, *, cfg: Optional[dict] = None) -> dict:
    book = dict(ledger) if isinstance(ledger, Mapping) else empty_ledger()
    targets = book.get("targets")
    if not isinstance(targets, dict):
        targets = {}
    for tid, row in seed_targets_from_contract(cfg).items():
        if tid not in targets:
            targets[tid] = row
    book["targets"] = targets
    return book


def classify_click(
    *,
    intended_xy: Sequence[int],
    observed_xy: Sequence[int],
    cfg: Optional[dict] = None,
    observed_control_id: str | None = None,
    intended_target_id: str | None = None,
) -> dict:
    """Score one click. WRONG_CONTROL when a different fixed control opened."""
    cfg = cfg or load_contract()
    if len(intended_xy) != 2 or len(observed_xy) != 2:
        raise FixedUiClickMapError("XY_MUST_BE_TWO_INTS")
    if any(type(v) is not int for v in list(intended_xy) + list(observed_xy)):
        raise FixedUiClickMapError("XY_MUST_BE_TWO_INTS")
    thr = cfg.get("thresholds_px") or {}
    hit_r = int(thr.get("hit_radius") or 12)
    near_r = int(thr.get("near_miss_radius") or 36)
    dx = int(observed_xy[0]) - int(intended_xy[0])
    dy = int(observed_xy[1]) - int(intended_xy[1])
    err = math.hypot(dx, dy)
    if (
        observed_control_id
        and intended_target_id
        and str(observed_control_id) != str(intended_target_id)
    ):
        classification = "WRONG_CONTROL"
    elif err <= hit_r:
        classification = "HIT"
    elif err <= near_r:
        classification = "NEAR_MISS"
    else:
        classification = "MISS"
    return {
        "classification": classification,
        "error_px": round(err, 3),
        "dx": dx,
        "dy": dy,
        "intended_xy": [int(intended_xy[0]), int(intended_xy[1])],
        "observed_xy": [int(observed_xy[0]), int(observed_xy[1])],
        "intended_target_id": intended_target_id,
        "observed_control_id": observed_control_id,
    }


def is_forbidden_target(target_id: str, *, cfg: Optional[dict] = None) -> bool:
    """True when the contract seed is a deny target (status FORBIDDEN*/action deny)."""
    cfg = cfg or load_contract()
    from betterinstincts.offline_content_boundary import is_online_red_zone
    row = (cfg.get("seed_targets_1920x1080") or {}).get(str(target_id).strip())
    role = str(row.get("role") or "") if isinstance(row, Mapping) else ""
    if is_online_red_zone(str(target_id), role=role):
        return True
    if not isinstance(row, Mapping):
        return False
    return str(row.get("status") or "").startswith("FORBIDDEN") or str(row.get("action") or "") == "deny"


def record_click_attempt(
    ledger: dict,
    *,
    target_id: str,
    client_xy: Sequence[int],
    classification: str,
    intended_xy: Sequence[int] | None = None,
    observed_control_id: str | None = None,
    note: str = "",
    moving_target: bool = False,
    cfg: Optional[dict] = None,
) -> dict:
    """Append one click attempt and update target stats (fixed UI only)."""
    cfg = cfg or load_contract()
    if moving_target:
        attempt = {
            "target_id": str(target_id or "UNKNOWN"),
            "client_xy": list(client_xy) if client_xy is not None else None,
            "classification": "OUT_OF_SCOPE_MOVING_TARGET",
            "note": note or "Moving targets have a separate system",
        }
        ledger.setdefault("attempts", []).append(attempt)
        return attempt
    tid = str(target_id or "").strip()
    if not tid:
        raise FixedUiClickMapError("TARGET_ID_REQUIRED")
    if (
        not isinstance(client_xy, (list, tuple))
        or len(client_xy) != 2
        or any(type(v) is not int for v in client_xy)
    ):
        raise FixedUiClickMapError("CLIENT_XY_MUST_BE_TWO_INTS")
    allowed = set(cfg.get("classifications") or [])
    label = str(classification)
    if label not in allowed:
        raise FixedUiClickMapError("UNKNOWN_CLICK_CLASSIFICATION")
    if label == "HIT" and is_forbidden_target(tid, cfg=cfg):
        raise FixedUiClickMapError("FORBIDDEN_TARGET_CANNOT_ATTEST_HIT:" + tid)
    book = ensure_seeded_ledger(ledger, cfg=cfg)
    targets = book["targets"]
    row = dict(targets.get(tid) or {"target_id": tid, "client_xy": [int(client_xy[0]), int(client_xy[1])], "status": "CANDIDATE", "hit_count": 0, "miss_count": 0, "wrong_control_count": 0, "attested": False})
    if label == "HIT":
        row["hit_count"] = int(row.get("hit_count") or 0) + 1
        row["client_xy"] = [int(client_xy[0]), int(client_xy[1])]
        row["attested"] = True
        row["status"] = "ATTESTED_HIT"
    elif label == "WRONG_CONTROL":
        row["wrong_control_count"] = int(row.get("wrong_control_count") or 0) + 1
        # Do not rewrite intended target coords from a wrong-control click.
    else:
        row["miss_count"] = int(row.get("miss_count") or 0) + 1
    targets[tid] = row
    book["targets"] = targets
    attempt = {
        "target_id": tid,
        "client_xy": [int(client_xy[0]), int(client_xy[1])],
        "intended_xy": list(intended_xy) if intended_xy is not None else [int(client_xy[0]), int(client_xy[1])],
        "classification": label,
        "observed_control_id": observed_control_id,
        "note": str(note or ""),
    }
    book.setdefault("attempts", []).append(attempt)
    ledger.clear()
    ledger.update(book)
    return attempt


def resolve_target_xy(ledger: Mapping[str, object], target_id: str, *, cfg: Optional[dict] = None) -> dict:
    """Resolve the best known client_xy for a fixed target."""
    cfg = cfg or load_contract()
    book = ensure_seeded_ledger(dict(ledger), cfg=cfg)
    tid = str(target_id).strip()
    row = (book.get("targets") or {}).get(tid)
    if not isinstance(row, Mapping) or not row.get("client_xy"):
        raise FixedUiClickMapError("TARGET_XY_UNKNOWN:" + tid)
    return {
        "target_id": tid,
        "client_xy": [int(row["client_xy"][0]), int(row["client_xy"][1])],
        "status": str(row.get("status") or "CANDIDATE"),
        "attested": bool(row.get("attested")),
        "role": str(row.get("role") or ""),
        "denied": is_forbidden_target(tid, cfg=cfg),
        "proof_ceiling": cfg["proof_ceiling"],
    }


def load_inventory_multiselect_coords(*, cfg: Optional[dict] = None) -> dict[str, tuple[int, int]]:
    """Return inventory Multiselect toggle + FORBIDDEN Sell client_xy (1920x1080).

    The Sell entry is for avoidance only; callers must never click it.
    """
    cfg = cfg or load_contract()
    block = cfg.get("inventory_multiselect_1920x1080")
    if not isinstance(block, Mapping):
        raise FixedUiClickMapError("INVENTORY_MULTISELECT_BLOCK_REQUIRED")
    targets = block.get("targets")
    if not isinstance(targets, Mapping):
        raise FixedUiClickMapError("INVENTORY_MULTISELECT_TARGETS_REQUIRED")
    out: dict[str, tuple[int, int]] = {}
    for key in ("multiselect_toggle", "sell_button"):
        row = targets.get(key)
        xy = row.get("client_xy") if isinstance(row, Mapping) else None
        if not (isinstance(xy, (list, tuple)) and len(xy) == 2 and all(isinstance(v, int) for v in xy)):
            raise FixedUiClickMapError(f"INVENTORY_MULTISELECT_XY_REQUIRED:{key}")
        out[key] = (int(xy[0]), int(xy[1]))
    sell = targets["sell_button"]
    if sell.get("action") != "deny" or not str(sell.get("status") or "").startswith("FORBIDDEN"):
        raise FixedUiClickMapError("INVENTORY_SELL_MUST_BE_FORBIDDEN_DENY")
    return out


def plan_arm_to_console_handoff(*, cfg: Optional[dict] = None) -> dict:
    """Plan LMB/RMB arm then CHEAT_CONSOLE microsystem handoff."""
    cfg = cfg or load_contract()
    hand = cfg.get("handoff") or {}
    from betterinstincts.diy_skill_force import plan_live_hotkey_arm

    arm = plan_live_hotkey_arm()
    return {
        "schema": "betterinstincts.arm-to-console-handoff/v1",
        "step": "ARM_TO_CHEAT_CONSOLE",
        "order": list(hand.get("order") or []),
        "arm": arm,
        "console": {
            "hotkey_id": str(hand.get("console_hotkey_id") or "CHEAT_CONSOLE"),
            "chord": list(hand.get("console_chord") or ["CTRL", "SHIFT", "C"]),
            "require_white_strip_observed": bool(
                hand.get("console_strip_required_before_type", True)
            ),
            "owner": "scripts.diy_skill_force._toggle_cheat_console",
            "refocus_strip_target": "live.cheat_console_strip",
        },
        "forbidden": [
            "TYPE_WITHOUT_CONSOLE_STRIP",
            "TREAT_CANCEL_RMB_AS_PORTRAIT_FOLLOW",
            "BARE_HOTKEY_WITHOUT_ARM",
        ],
        "note": str(hand.get("note") or ""),
        "execute_allowed": False,
        "proof_ceiling": cfg["proof_ceiling"],
    }


def load_escape_menu_coords(*, cfg: Optional[dict] = None) -> dict[str, tuple[int, int]]:
    """Return escape-menu client_xy tuples (1920x1080) for script consumers."""
    cfg = cfg or load_contract()
    block = cfg.get("escape_menu_1920x1080")
    if not isinstance(block, Mapping):
        raise FixedUiClickMapError("ESCAPE_MENU_BLOCK_REQUIRED")
    targets = block.get("targets")
    if not isinstance(targets, Mapping):
        raise FixedUiClickMapError("ESCAPE_MENU_TARGETS_REQUIRED")
    key_map = {
        "menu_options": "options_gear",
        "save": "save",
        "save_as": "save_as",
    }
    out: dict[str, tuple[int, int]] = {}
    for out_key, block_key in key_map.items():
        row = targets.get(block_key)
        if not isinstance(row, Mapping):
            raise FixedUiClickMapError(f"ESCAPE_MENU_TARGET_MISSING:{block_key}")
        xy = row.get("client_xy")
        if not (
            isinstance(xy, (list, tuple))
            and len(xy) == 2
            and all(isinstance(v, int) for v in xy)
        ):
            raise FixedUiClickMapError(f"ESCAPE_MENU_XY_REQUIRED:{block_key}")
        out[out_key] = (int(xy[0]), int(xy[1]))
    return out


def load_camera_dependent_fridge_seeds(*, cfg: Optional[dict] = None) -> dict:
    """Return camera-dependent fridge seeds with their zoom precondition.

    These are NOT fixed-HUD seeds and are never ingested into the ledger.
    """
    cfg = cfg or load_contract()
    block = cfg.get("camera_dependent_seeds_1920x1080")
    if not isinstance(block, Mapping):
        raise FixedUiClickMapError("CAMERA_DEPENDENT_SEEDS_REQUIRED")
    targets = block.get("targets")
    if not isinstance(targets, Mapping):
        raise FixedUiClickMapError("CAMERA_DEPENDENT_TARGETS_REQUIRED")
    out: dict = {"zoom_precondition": dict(block.get("zoom_precondition") or {})}
    for key, tid in (("hit_zoomed", "world.fridge_pie_zoomed"), ("stale_wide", "world.fridge_pie_wide_stale")):
        row = targets.get(tid)
        xy = row.get("client_xy") if isinstance(row, Mapping) else None
        if not (isinstance(xy, (list, tuple)) and len(xy) == 2 and all(isinstance(v, int) for v in xy)):
            raise FixedUiClickMapError(f"CAMERA_DEPENDENT_XY_REQUIRED:{tid}")
        out[key] = {"client_xy": (int(xy[0]), int(xy[1])), "camera_state": str(row.get("camera_state") or "")}
    return out


def load_load_play_recovery_coords(*, cfg: Optional[dict] = None) -> dict[str, tuple[int, int]]:
    """Return Load/Play/Exit-CAS recovery client_xy tuples (1920x1080).

    Camera-dependent fridge seeds are excluded; use load_camera_dependent_fridge_seeds.
    """
    cfg = cfg or load_contract()
    block = cfg.get("load_play_recovery_1920x1080")
    if not isinstance(block, Mapping):
        raise FixedUiClickMapError("LOAD_PLAY_RECOVERY_BLOCK_REQUIRED")
    targets = block.get("targets")
    if not isinstance(targets, Mapping):
        raise FixedUiClickMapError("LOAD_PLAY_RECOVERY_TARGETS_REQUIRED")
    key_map = {
        "main_menu_load_game": "main_menu_load_game",
        "load_game_play_slot_6": "load_game_play_my_saved_game_6",
        "cas_cancel_x": "cas_cancel_x",
        "exit_create_a_sim": "exit_create_a_sim",
        "willow_creek_world": "willow_creek_world",
        "lablab_lot_house": "lablab_lot_house",
        "manage_worlds_play": "manage_worlds_play_household",
    }
    out: dict[str, tuple[int, int]] = {}
    for out_key, block_key in key_map.items():
        row = targets.get(block_key)
        if not isinstance(row, Mapping):
            raise FixedUiClickMapError(f"LOAD_PLAY_RECOVERY_TARGET_MISSING:{block_key}")
        xy = row.get("client_xy")
        if not (
            isinstance(xy, (list, tuple))
            and len(xy) == 2
            and all(isinstance(v, int) for v in xy)
        ):
            raise FixedUiClickMapError(f"LOAD_PLAY_RECOVERY_XY_REQUIRED:{block_key}")
        out[out_key] = (int(xy[0]), int(xy[1]))
    denials = block.get("forbidden_denials")
    if isinstance(denials, Mapping):
        row = denials.get("create_new_household")
        if isinstance(row, Mapping):
            xy = row.get("client_xy")
            if (
                isinstance(xy, (list, tuple))
                and len(xy) == 2
                and all(isinstance(v, int) for v in xy)
            ):
                out["forbidden_blue_person"] = (int(xy[0]), int(xy[1]))
    return out


def plan_escape_menu_save(*, intent: str = "SAVE_AS", cfg: Optional[dict] = None) -> dict:
    """Plan centered MENU save path; guard Save vs Save As 2px collision."""
    cfg = cfg or load_contract()
    block = cfg.get("escape_menu_1920x1080")
    if not isinstance(block, Mapping):
        raise FixedUiClickMapError("ESCAPE_MENU_BLOCK_REQUIRED")
    intent_u = str(intent or "").strip().upper()
    if intent_u not in {"SAVE", "SAVE_AS"}:
        raise FixedUiClickMapError("ESCAPE_MENU_INTENT_UNKNOWN")
    coords = load_escape_menu_coords(cfg=cfg)
    thr = cfg.get("thresholds_px") or {}
    hit_r = int(thr.get("hit_radius") or 12)
    hazard = block.get("save_vs_save_as_hazard")
    if not isinstance(hazard, Mapping):
        raise FixedUiClickMapError("ESCAPE_MENU_HAZARD_REQUIRED")
    sep = int(hazard.get("vertical_separation_px") or 2)
    save_dialog = block.get("save_game_dialog_1920x1080")
    if not isinstance(save_dialog, Mapping):
        raise FixedUiClickMapError("SAVE_GAME_DIALOG_BLOCK_REQUIRED")
    sd_targets = save_dialog.get("targets")
    if not isinstance(sd_targets, Mapping):
        raise FixedUiClickMapError("SAVE_GAME_DIALOG_TARGETS_REQUIRED")
    add_new = sd_targets.get("add_new_save")
    if not isinstance(add_new, Mapping):
        raise FixedUiClickMapError("ADD_NEW_SAVE_TARGET_REQUIRED")
    row_key = "save" if intent_u == "SAVE" else "save_as"
    target_block = (block.get("targets") or {}).get(row_key)
    if not isinstance(target_block, Mapping):
        raise FixedUiClickMapError(f"ESCAPE_MENU_TARGET_MISSING:{row_key}")
    menu_forbidden = list(block.get("forbidden") or [])
    dialog_forbidden = list(save_dialog.get("forbidden") or [])
    return {
        "schema": "betterinstincts.escape-menu-save/v1",
        "intent": intent_u,
        "options_gear": {
            "target_id": str(
                (block.get("open_via") or {}).get("options_gear_target_id")
                or "live.top_options"
            ),
            "client_xy": list(coords["menu_options"]),
        },
        "menu_row": {
            "target_id": str(target_block.get("target_id") or f"live.escape_menu_{row_key}"),
            "client_xy": list(coords[row_key]),
            "role": str(target_block.get("role") or ""),
        },
        "save_vs_save_as_hazard": {
            "vertical_separation_px": sep,
            "within_default_hit_radius": sep <= hit_r,
            "never_use_menu_save_for_new_slot": bool(
                hazard.get("never_use_menu_save_for_new_slot", True)
            ),
        },
        "save_game_dialog": {
            "add_new_save": dict(add_new),
            "forbidden": dialog_forbidden,
            "allowed_click": list(save_dialog.get("allowed_click") or []),
        },
        "forbidden": menu_forbidden,
        "dialog_forbidden": dialog_forbidden,
        "execute_allowed": False,
        "proof_ceiling": cfg["proof_ceiling"],
        "note": (
            "Save and Save As are only 2px apart — use SAVE_AS target for new slots; "
            "SAVE GAME dialog: ADD NEW SAVE only; never Delete or overwrite rows."
        ),
    }


def plan_skills_burger_expand(*, cfg: Optional[dict] = None) -> dict:
    """Plan L → locate MIN burger → stepped LMB drag to MAX for full Skills list.

    Endpoints are PrintWindow-measured on 1920×1080. This plan never SendInputs;
    live drag requires ACTIVE host session + screen admit outside this module.
    """
    cfg = cfg or load_contract()
    block = cfg.get("skills_burger_bar_1920x1080") or {}
    if not isinstance(block, Mapping):
        raise FixedUiClickMapError("SKILLS_BURGER_BAR_BLOCK_REQUIRED")
    endpoints = block.get("endpoints") if isinstance(block.get("endpoints"), Mapping) else {}
    amin = endpoints.get("min") if isinstance(endpoints.get("min"), Mapping) else {}
    amax = endpoints.get("max") if isinstance(endpoints.get("max"), Mapping) else {}
    expand = block.get("expand_drag") if isinstance(block.get("expand_drag"), Mapping) else {}
    from_xy = list(expand.get("from_xy") or amin.get("client_xy") or [])
    to_xy = list(expand.get("to_xy") or amax.get("client_xy") or [])
    if len(from_xy) != 2 or len(to_xy) != 2:
        raise FixedUiClickMapError("SKILLS_BURGER_ENDPOINTS_REQUIRED")
    if from_xy == to_xy:
        raise FixedUiClickMapError("SKILLS_BURGER_MIN_MAX_MUST_DIFFER")
    return {
        "schema": "betterinstincts.skills-burger-expand/v1",
        "step": "EXPAND_SKILLS_BURGER",
        "order": [
            "ARM_LIVE_HOTKEYS",
            "OPEN_SKILLS_HOTKEY_L",
            "LOCATE_BURGER_MIN",
            "LEFT_DRAG_MIN_TO_MAX",
            "CONFIRM_GREEN_HEADER_NEAR_MAX_Y",
        ],
        "open_hotkey": str(block.get("open_hotkey") or "L"),
        "min": {
            "target_id": str(amin.get("target_id") or "live.skills_burger_grip_min"),
            "client_xy": [int(from_xy[0]), int(from_xy[1])],
        },
        "max": {
            "target_id": str(amax.get("target_id") or "live.skills_burger_grip_max"),
            "client_xy": [int(to_xy[0]), int(to_xy[1])],
        },
        "drag": {
            "from_xy": [int(from_xy[0]), int(from_xy[1])],
            "to_xy": [int(to_xy[0]), int(to_xy[1])],
            "input": str(expand.get("input") or "LEFT_BUTTON_STEPPED_DRAG"),
            "owner": str(expand.get("owner") or "scripts.win32_input.left_drag"),
        },
        "forbidden": [
            "SCROLLBAR_ALONE_AS_FULL_PANEL_READ",
            "TREAT_BURGER_DRAG_AS_SKILLS_PANEL_PASS",
            "SENDINPUT_FROM_MAP_MODULE",
        ],
        "execute_allowed": False,
        "proof_ceiling": cfg["proof_ceiling"],
        "note": (
            "Grab the two-line burger above SKILL MASTERY PERKS at MIN height and "
            "drag upward to MAX before panel-record. Remeasure if green header Y drifts."
        ),
    }
