"""NeuroForge: BIB-owned, offline build-brief planning and review.

No game I/O, native hook, OS scheduling, saves, catalog purchases or screen input.
Existing spatial, room census, optimization and Library checkpoint owners
remain authoritative. A plan is never a control permit.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Mapping

CONTRACT = Path(__file__).resolve().parents[1] / "contracts" / "neuroforge.v1.json"
SCHEMA = "betterinstincts.neuroforge/v1"
QUALIFIED = frozenset(("LOCAL_OBSERVED", "GAME_CERTIFIED"))
_STEPS = ("REUSE_FIRST", "BRIEF_AND_CAPABILITIES", "ROOM_AND_FLOOR_GRAPH",
          "SHELL_IF_EDITABLE", "ROUTING_AND_SERVICES", "CATALOG_AND_FURNISHINGS",
          "STYLE_FINISHES", "INDEPENDENT_FINAL_CENSUS")
_MAX_BYTES = 64_000


class NeuroForgeError(ValueError):
    pass


def load_contract(path: Path = CONTRACT) -> dict:
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > _MAX_BYTES:
        raise NeuroForgeError("UNSAFE_STYLE_CONTRACT")
    cfg = json.loads(path.read_text(encoding="utf-8"))
    if cfg.get("schema") != SCHEMA or cfg.get("name") != "NeuroForge":
        raise NeuroForgeError("INVALID_NEUROFORGE_SCHEMA")
    styles = cfg.get("styles")
    types = cfg.get("lot_types")
    if not isinstance(styles, list) or not isinstance(types, dict):
        raise NeuroForgeError("MISSING_STYLE_OR_LOT_CATALOG")
    ids = [row.get("id") for row in styles if isinstance(row, dict)]
    if len(ids) != len(styles) or len(ids) != len(set(ids)):
        raise NeuroForgeError("DUPLICATE_OR_INVALID_STYLE")
    if not {"casa-verde", "meridian", "willow-court", "palm-grove-residence"}.issubset(ids):
        raise NeuroForgeError("OPERATOR_STYLES_MUST_BE_RETAINED")
    for row in styles:
        if not all(row.get(key) for key in ("name", "family", "palette", "features", "provenance")):
            raise NeuroForgeError("INCOMPLETE_STYLE")
    aliases = [a.casefold() for value in types.values() for a in value.get("aliases", [])]
    if not types or len(aliases) != len(set(aliases)):
        raise NeuroForgeError("DUPLICATE_LOT_ALIAS")
    if set(cfg.get("construction_phases", [])) != set(_STEPS):
        raise NeuroForgeError("INCOMPLETE_CONSTRUCTION_PHASES")
    rubric = cfg.get("quality_rubric", {})
    if set(rubric) != {"functional", "routing", "aesthetic", "budget", "accessibility"} or abs(sum(rubric.values()) - 1) > 0.000001:
        raise NeuroForgeError("INVALID_QUALITY_RUBRIC")
    if cfg.get("effect_boundary", {}).get("execute_allowed") is not False:
        raise NeuroForgeError("UNSAFE_EFFECT_DEFAULT")
    if int(cfg.get("sampling", {}).get("minimum_interval_hours", 0)) < 24:
        raise NeuroForgeError("UNSAFE_SAMPLE_INTERVAL")
    return cfg


def _styles(cfg: dict) -> dict:
    return {row["id"]: row for row in cfg["styles"]}


def parse_brief(command: str, cfg: dict | None = None) -> dict:
    """Parse a conservative operator brief; ambiguous words never invent intent."""
    cfg = cfg or load_contract()
    if not isinstance(command, str) or len(command) > 300:
        raise NeuroForgeError("INVALID_BUILD_BRIEF")
    phrase = re.sub(r"\s+", " ", command.strip()).casefold()
    if not phrase.startswith("build "):
        raise NeuroForgeError("BUILD_VERB_REQUIRED")
    phrase = re.sub(r"^build (?:an? |the )?", "", phrase)
    aliases = sorted(((alias.casefold(), key)
                      for key, item in cfg["lot_types"].items()
                      for alias in item["aliases"]), key=lambda x: -len(x[0]))
    selected = None
    suffix = ""
    for alias, lot_type in aliases:
        if phrase == alias or phrase.startswith(alias + " "):
            selected, suffix = lot_type, phrase[len(alias):].strip()
            break
    if not selected:
        raise NeuroForgeError("UNKNOWN_LOT_TYPE")
    if suffix and not (suffix.startswith("with ") or suffix.startswith("in ")):
        raise NeuroForgeError("AMBIGUOUS_BRIEF_TAIL")
    raw_style = re.sub(r"^(?:with|in)\s+", "", suffix).removesuffix(" style").strip()
    style_aliases = {s["name"].casefold(): s["id"] for s in cfg["styles"]}
    style_aliases.update({s["id"]: s["id"] for s in cfg["styles"]})
    return {"lot_type": selected, "style_id": style_aliases.get(raw_style) if raw_style else None,
            "style_requested": bool(raw_style), "raw_style": raw_style}


def plan_build(command: str, context: Mapping, *, cfg: dict | None = None) -> dict:
    """Return typed advisory dispatch only, never physical/game execution."""
    cfg = cfg or load_contract()
    if not isinstance(context, Mapping):
        raise NeuroForgeError("CONTEXT_MAPPING_REQUIRED")
    brief = parse_brief(command, cfg)
    lot = cfg["lot_types"][brief["lot_type"]]
    reasons = []
    style_id = brief["style_id"]
    if brief["style_requested"] and not style_id:
        reasons.append("UNKNOWN_STYLE_NO_SILENT_SUBSTITUTION")
    if not brief["style_requested"]:
        style_id = context.get("delegated_style_id") if context.get("style_delegation") is True else None
        if style_id not in _styles(cfg):
            reasons.append("STYLE_SELECTION_REQUIRED")
    game_build = context.get("game_build")
    if not isinstance(game_build, str) or not game_build.strip() or game_build == "UNKNOWN":
        reasons.append("UNKNOWN_GAME_BUILD")
    if context.get("source_build") != game_build or context.get("source_state") not in QUALIFIED or not context.get("source_ref"):
        reasons.append("UNVERIFIED_EXACT_BUILD_CAPABILITIES")
    available = context.get("available_lot_types")
    if not isinstance(available, (list, tuple)) or brief["lot_type"] not in available:
        reasons.append("LOT_TYPE_NOT_SOURCE_VERIFIED")
    if context.get("editable_envelope") != lot["envelope"]:
        reasons.append("EDITABLE_ENVELOPE_UNVERIFIED")
    if lot.get("feature") and lot["feature"] not in (context.get("installed_features") or []):
        reasons.append("REQUIRED_FEATURE_NOT_VERIFIED")
    units = context.get("units", 1)
    if brief["lot_type"] == "residential_rental" and (type(units) is not int or not 1 <= units <= lot["max_units"]):
        reasons.append("UNSUPPORTED_RENTAL_UNIT_COUNT")
    budget, estimated = context.get("budget"), context.get("estimated_cost")
    if type(budget) is not int or budget < 0 or type(estimated) is not int or estimated < 0:
        reasons.append("BUDGET_OR_CATALOG_ESTIMATE_MISSING")
    elif estimated > budget:
        reasons.append("ESTIMATE_EXCEEDS_BUDGET")
    if context.get("player_effect_authorized") is True:
        # A caller cannot smuggle an effect permit into an advisory planning request.
        reasons.append("EFFECT_AUTHORITY_CANNOT_BE_DELEGATED_TO_PLANNER")
    style = _styles(cfg).get(style_id)
    steps = [step for step in cfg["construction_phases"]
             if step != "SHELL_IF_EDITABLE" or not lot.get("fixed_shell")]
    return {
        "schema": "betterinstincts.neuroforge-dispatch/v1",
        "capability": "BIB_NEUROFORGE",
        "status": "BLOCKED" if reasons else "PLAN_READY_FOR_INDEPENDENT_NATIVE_REVIEW",
        "reasons": reasons,
        "lot_type": brief["lot_type"], "style_id": style_id,
        "style": None if style is None else {
            "name": style["name"], "family": style["family"],
            "palette": list(style["palette"]), "features": list(style["features"]),
            "provenance": style["provenance"]},
        "rooms_required": list(lot["rooms"]),
        "units": units if brief["lot_type"] == "residential_rental" else None,
        "editable_envelope": lot["envelope"], "fixed_shell": bool(lot.get("fixed_shell")),
        "exterior_style_application": not bool(lot.get("fixed_shell")),
        "phases": steps,
        "budget": budget if type(budget) is int and budget >= 0 else None,
        "estimated_cost": estimated if type(estimated) is int and estimated >= 0 else None,
        "reuse_first": True,
        "existing_owners": ["room_census", "build_spatial", "build_optimize",
                            "build_library_checkpoint", "build_integrity"],
        "next_gate": "EXACT_BUILD_NATIVE_SOURCE_AND_FULL_LOT_LIBRARY_CHECKPOINT",
        "strangler_stage": "SEMANTIC_POLICY_CANDIDATE",
        "execute_allowed": False, "control_permit": None,
    }


def review_sample(sample: Mapping, *, cfg: dict | None = None) -> dict:
    """Review independent quality evidence; scores are not a learn/control grant."""
    cfg = cfg or load_contract()
    required = ("sample_id", "source_ref", "before_ref", "after_ref",
                "game_build", "lot_type", "style_id")
    reasons = [f"MISSING_{key.upper()}" for key in required if not sample.get(key)]
    if sample.get("source_state") not in QUALIFIED or sample.get("review_origin") != "INDEPENDENT_HUMAN" or sample.get("outcome_confirmed") is not True:
        reasons.append("INDEPENDENT_OUTCOME_EVIDENCE_REQUIRED")
    if sample.get("holdout") is not True or sample.get("reviewed") is not True:
        reasons.append("REVIEWED_HOLDOUT_REQUIRED")
    if sample.get("before_ref") == sample.get("after_ref"):
        reasons.append("NON_DISTINCT_BEFORE_AFTER")
    if sample.get("lot_type") not in cfg["lot_types"] or sample.get("style_id") not in _styles(cfg):
        reasons.append("UNKNOWN_LOT_OR_STYLE")
    rubric = cfg["quality_rubric"]
    scores = sample.get("scores", {})
    if not isinstance(scores, Mapping) or any(type(scores.get(k)) not in (int, float) or not 0 <= scores.get(k, -1) <= 5 for k in rubric):
        reasons.append("INCOMPLETE_QUALITY_AXES")
    score = round(sum(scores[k] * weight for k, weight in rubric.items()), 3) if not reasons else None
    return {
        "status": "QUALITY_EVIDENCE_ACCEPTED" if not reasons else "REVIEW_REQUIRED",
        "reasons": reasons, "sample_id": sample.get("sample_id"), "quality_score_0_to_5": score,
        "training_authorized": False, "execute_allowed": False, "control_permit": None,
        "next_gate": "BIB_HUMAN_APPROVED_LEARNING_AND_SEPARATE_HOLDOUT_GRADUATION"
    }


def suggest_sample_sprint(*, consent: bool, now: datetime,
                          last_review: datetime | None, candidates: list,
                          cfg: dict | None = None) -> dict:
    """An opt-in due suggestion, not a task/daemon, training run or game effect."""
    cfg = cfg or load_contract()
    if now.tzinfo is None or (last_review is not None and last_review.tzinfo is None):
        raise NeuroForgeError("TIMEZONE_AWARE_TIMES_REQUIRED")
    interval = timedelta(hours=cfg["sampling"]["minimum_interval_hours"])
    due = last_review is None or now.astimezone(timezone.utc) >= last_review.astimezone(timezone.utc) + interval
    qualified = [c for c in candidates
                 if isinstance(c, dict) and c.get("source_state") in QUALIFIED
                 and isinstance(c.get("sample_id"), str) and c.get("sample_id")]
    candidates_out = list(dict.fromkeys(c["sample_id"] for c in qualified))[:cfg["sampling"]["max_candidates"]]
    status = "SUGGESTED_FOR_OPERATOR_REVIEW" if consent and due and candidates_out else "NOT_DUE_OR_NOT_AUTHORIZED"
    return {
        "status": status, "candidates": candidates_out if status.startswith("SUGGESTED") else [],
        "cadence_hours": cfg["sampling"]["minimum_interval_hours"],
        "background_job_created": False, "build_dispatched": False,
        "training_started": False, "execute_allowed": False,
    }
