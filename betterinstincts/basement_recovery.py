"""Read-only diagnosis for an existing Sims 4 basement's room/floor/stair geometry.

This module never controls the game or reinterprets a screenshot as an EA room
certificate. Facts are typed and source-tagged; the operator retains Build Mode.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Mapping

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "contracts" / "basement-recovery.v1.json"
MAX_BYTES = 24_000
SCHEMA = "betterinstincts.basement-recovery/v1"


class BasementRecoveryError(ValueError):
    pass


def load_contract(path: Path = CONTRACT) -> dict:
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BYTES:
        raise BasementRecoveryError("BASEMENT_CONTRACT_UNSAFE")
    cfg = json.loads(path.read_text(encoding="utf-8"))
    if cfg.get("schema") != SCHEMA or cfg.get("architecture") != "READ_ONLY_EXISTING_STORY_DIAGNOSTIC":
        raise BasementRecoveryError("BASEMENT_CONTRACT_INVALID")
    required = {
        "STORY_UNCHANGED_NO_LOWER_ELEVATION",
        "GRID_NOT_FLOOR_PROOF",
        "LIBRARY_CHECKPOINT_BEFORE_MUTATION",
        "PLAYER_ACTION_NOT_AGENT_CONTROL",
        "UNKNOWN_NOT_GAME_CERTIFIED",
    }
    if not required.issubset(set(cfg.get("invariants", []))):
        raise BasementRecoveryError("BASEMENT_INVARIANT_MISSING")
    return cfg


def _fact(facts: Mapping, name: str, sources: set[str]) -> tuple[bool | None, str]:
    entry = facts.get(name)
    if entry is None:
        return None, "UNKNOWN"
    if not isinstance(entry, Mapping):
        raise BasementRecoveryError("FACT_NOT_SOURCE_TAGGED:" + name)
    val = entry.get("value")
    src = entry.get("source")
    if src not in sources:
        raise BasementRecoveryError("FACT_SOURCE_INVALID:" + name)
    if val is not None and not isinstance(val, bool):
        raise BasementRecoveryError("FACT_VALUE_INVALID:" + name)
    if src == "UNKNOWN" and val is not None:
        raise BasementRecoveryError("UNKNOWN_SOURCE_MUST_HAVE_UNKNOWN_VALUE:" + name)
    return val, src


def assess(snapshot: Mapping, *, cfg: dict | None = None) -> dict:
    """Return a non-executable recovery order; do not infer hidden EA geometry.

    'value=False' means the cited observer reports absence, not that a native
    Sims 4 engine query established absence. Such evidence is useful for choosing
    the next test but must not be promoted to live certification.
    """
    cfg = cfg or load_contract()
    if not isinstance(snapshot, Mapping) or snapshot.get("schema") != "betterinstincts.basement-observation/v1":
        raise BasementRecoveryError("BASEMENT_OBSERVATION_SCHEMA_INVALID")
    story = snapshot.get("story")
    if story not in cfg["stories"]:
        raise BasementRecoveryError("INVALID_EXISTING_STORY")
    facts = snapshot.get("facts")
    if not isinstance(facts, Mapping) or set(facts) - set(cfg["fact_names"]):
        raise BasementRecoveryError("FACTS_INVALID")
    allowed = set(cfg["source_states"])
    observed = {name: _fact(facts, name, allowed) for name in cfg["fact_names"]}
    def v(name: str) -> bool | None:
        return observed[name][0]

    diagnosis = []
    if v("wall_geometry_visible") is True and v("room_recognized") is not True:
        diagnosis.append("VISIBLE_WALLS_DO_NOT_PROVE_ENCLOSED_ROOM")
    if v("floor_present") is not True:
        diagnosis.append("FLOOR_MISSING_OR_UNVERIFIED")
    if v("exterior_glass_rejected") is True:
        diagnosis.append("REJECTED_BASEMENT_EXTERIOR_IS_NOT_INTERIOR_WALL")
    if v("stairs_blocked") is True:
        diagnosis.append("STAIRS_LINK_BLOCKED_CAUSE_NOT_YET_CERTIFIED")
    if v("pool_glass_intact") is True:
        diagnosis.append("PRESERVE_SUCCESSFUL_POOL_GLASS")
    if v("upper_story_exists") is True:
        diagnosis.append("UPPER_STORY_ALREADY_EXISTS_DO_NOT_REBUILD_OR_LOWER")

    if v("room_recognized") is not True:
        recovery = cfg["steps"]["room"]
    elif v("floor_present") is not True:
        recovery = cfg["steps"]["floor"]
    elif v("stairs_blocked") is True:
        recovery = cfg["steps"]["stair"]
    else:
        recovery = cfg["steps"]["verify"]

    # A backup is a prerequisite for a physical build change, not a license for one.
    backup = cfg["steps"]["backup"] if v("library_checkpoint_fresh") is not True else None
    proof = (
        "EA_NATIVE_GEOMETRY_REPORTED_NOT_INDEPENDENTLY_CERTIFIED"
        if all(observed[n][1] == "EA_NATIVE_OBSERVED" and v(n) is not None
               for n in ("room_recognized", "floor_present"))
        else "OPERATOR_OR_SCREENSHOT_ADVISORY_NOT_EA_NATIVE_CERT"
    )
    return {
        "schema": SCHEMA,
        "story": story,
        "level_change_allowed": False,
        "observations": {k: {"value": val, "source": src} for k, (val, src) in observed.items()},
        "diagnosis": diagnosis,
        "before_structure_change": backup,
        "first_diagnostic_step": recovery,
        "stair_next_gate": cfg["steps"]["stair"],
        "preserve": ["EXISTING_UPPER_STORY", "POOL_GLASS", "EXISTING_STORY_ELEVATION"],
        "never_suggest": cfg["forbidden_suggestions"],
        "game_input_authorized": False,
        "proof_state": proof,
        "proof_ceiling": cfg["proof_ceiling"],
    }
