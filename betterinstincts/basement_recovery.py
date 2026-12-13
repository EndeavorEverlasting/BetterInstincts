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

def assess_reproduction(record: Mapping, *, cfg: dict | None = None) -> dict:
    """Validate ordered manual video evidence; never infer EA engine root cause.

    The operator-reported target correspondence is distinguished from a
    geometrically calibrated native grid-point assertion.
    """
    import re

    cfg = cfg or load_contract()
    spec = cfg.get("reproduction") or {}
    if not isinstance(record, Mapping) or record.get("schema") != spec.get("schema"):
        raise BasementRecoveryError("REPRO_SCHEMA_INVALID")
    if record.get("story") not in {"BASEMENT_1", "BASEMENT_2"}:
        raise BasementRecoveryError("REPRO_EXISTING_BASEMENT_REQUIRED")
    if record.get("lot") != "GIBBI POINT GYM & POOL":
        raise BasementRecoveryError("REPRO_LOT_ID_MISMATCH")
    locus = record.get("locus_key")
    if not isinstance(locus, str) or not re.fullmatch(r"[A-Z][A-Z0-9_]{2,79}", locus):
        raise BasementRecoveryError("REPRO_LOCUS_INVALID")
    claim = record.get("same_target_operator_claimed")
    if not isinstance(claim, bool):
        raise BasementRecoveryError("REPRO_SAME_TARGET_CLAIM_UNTYPED")
    events = record.get("events")
    if not isinstance(events, list) or len(events) != spec.get("max_events"):
        raise BasementRecoveryError("REPRO_EVENTS_INCOMPLETE")
    expected = spec["event_order"]
    times = []
    seen = []
    for i, event in enumerate(events):
        if not isinstance(event, Mapping) or event.get("kind") != expected[i]:
            raise BasementRecoveryError("REPRO_EVENT_ORDER_INVALID")
        if event.get("source") != spec["source"]:
            raise BasementRecoveryError("REPRO_VIDEO_SOURCE_REQUIRED")
        ref = event.get("capture_ref")
        if not isinstance(ref, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{2,63}", ref):
            raise BasementRecoveryError("REPRO_CAPTURE_REFERENCE_INVALID")
        ms = event.get("at_ms")
        if type(ms) is not int or not 0 <= ms <= 120_000:
            raise BasementRecoveryError("REPRO_TIME_INVALID")
        times.append(ms)
        seen.append({"kind": event["kind"], "at_ms": ms,
                     "source": spec["source"], "capture_ref": ref})
    if times != sorted(set(times)):
        raise BasementRecoveryError("REPRO_TIME_ORDER_INVALID")
    if events[0].get("error") != spec["required_error"]:
        raise BasementRecoveryError("REPRO_EXACT_ERROR_MISSING")
    if any("error" in item for item in events[1:]):
        raise BasementRecoveryError("REPRO_POST_EVENT_ERROR_UNEXPECTED")
    provenance = record.get("capture_provenance")
    if not isinstance(provenance, Mapping) or provenance.get("provider") != "USER_SUPPLIED_PRIVATE_DRIVE_VIDEOS":
        raise BasementRecoveryError("REPRO_PRIVATE_PROVENANCE_REQUIRED")
    if provenance.get("raw_source_urls") != "PRIVATE_NOT_MIRRORED_TO_PUBLIC_GIT":
        raise BasementRecoveryError("REPRO_RAW_LINK_EXPOSURE")
    if provenance.get("exact_grid_coordinates") != "UNKNOWN":
        raise BasementRecoveryError("REPRO_GRID_CANNOT_SELF_CERTIFY")
    return {
        "schema": spec["schema"],
        "status": "OBSERVED_BEFORE_AFTER_MANUAL_REPRODUCTION",
        "lot": record["lot"],
        "story": record["story"],
        "locus_key": locus,
        "events": seen,
        "proof_state": spec["proof_state"],
        "same_grid_segment": (
            "OPERATOR_REPORTED_NOT_GEOMETRY_CALIBRATED"
            if claim else "NOT_ESTABLISHED"
        ),
        "root_cause": "UNKNOWN_EA_BLOCK_CLUSTER_CLASSIFICATION",
        "native_game_fix": False,
        "room_floor_stair_certified": False,
        "game_input_authorized": False,
        "level_change_allowed": False,
        "before_structure_change": cfg["steps"]["backup"],
        "next_recovery": spec["next_recovery"],
        "preserve": ["EXISTING_UPPER_STORY", "POOL_GLASS", "EXISTING_BASEMENT_ELEVATION"],
        "forbidden_claims": spec["forbidden_claims"],
        "proof_ceiling": cfg["proof_ceiling"],
    }

def assess_spatial_context(record: Mapping, *, cfg: dict | None = None) -> dict:
    """Assess reported lot locality without claiming a Sims engine diagnosis.

    A pool across the house contradicts *local shell adjacency* as the
    default explanation. It does not exonerate a possible lot-wide system.
    All settings and native block topology remain uninspected.
    """
    import re

    cfg = cfg or load_contract()
    spec = cfg["spatial_context"]
    if not isinstance(record, Mapping) or record.get("schema") != spec["schema"]:
        raise BasementRecoveryError("SPATIAL_CONTEXT_SCHEMA_INVALID")
    if set(record) != {
        "schema", "lot", "story", "clip_alias", "frame_ms", "pool_to_failure_relation",
        "relation_source", "candidate_systems", "prior_local_wall_replay_observed",
    }:
        raise BasementRecoveryError("SPATIAL_CONTEXT_FIELDS_INVALID")
    if record["lot"] != "GIBBI POINT GYM & POOL" or record["story"] not in {"BASEMENT_1", "BASEMENT_2"}:
        raise BasementRecoveryError("SPATIAL_CONTEXT_LOT_STORY_INVALID")
    alias = record["clip_alias"]
    if not isinstance(alias, str) or not re.fullmatch(r"[A-Z][A-Z0-9_]{4,79}", alias):
        raise BasementRecoveryError("SPATIAL_CONTEXT_CAPTURE_ALIAS_INVALID")
    frame_ms = record["frame_ms"]
    if type(frame_ms) is not int or not (0 <= frame_ms <= 120_000):
        raise BasementRecoveryError("SPATIAL_CONTEXT_FRAME_TIME_INVALID")
    relation = record["pool_to_failure_relation"]
    source = record["relation_source"]
    if relation not in spec["site_relation_values"] or source not in spec["source_values"]:
        raise BasementRecoveryError("SPATIAL_CONTEXT_RELATION_INVALID")
    if source == "UNKNOWN" and relation != "UNKNOWN":
        raise BasementRecoveryError("SPATIAL_CONTEXT_UNKNOWN_CANNOT_ATTEST_RELATION")
    if relation != "UNKNOWN" and source == "UNKNOWN":
        raise BasementRecoveryError("SPATIAL_CONTEXT_RELATION_UNSOURCED")
    candidates = record["candidate_systems"]
    if (not isinstance(candidates, list) or not candidates
            or any(not isinstance(c, str) for c in candidates)
            or len(candidates) != len(set(candidates))
            or any(c not in spec["cause_candidates"] for c in candidates)):
        raise BasementRecoveryError("SPATIAL_CONTEXT_CANDIDATES_INVALID")
    prior = record["prior_local_wall_replay_observed"]
    if type(prior) is not bool:
        raise BasementRecoveryError("SPATIAL_CONTEXT_PRIOR_REPLAY_UNTYPED")

    proximity = {
        "OPPOSITE_SIDE": "LOCAL_POOL_PROXIMITY_DISFAVORED_BY_OBSERVED_DISTANCE",
        "NEARBY": "LOCAL_POOL_PROXIMITY_POSSIBLE_NOT_CAUSALITY",
        "UNKNOWN": "LOCAL_POOL_PROXIMITY_UNKNOWN",
    }[relation]
    return {
        "schema": spec["schema"],
        "status": "LOCATION_CORRECTION_RECONCILED",
        "story": record["story"],
        "source": {"clip_alias": alias, "frame_ms": frame_ms, "relation_source": source},
        "spatial_relation": relation,
        "pool_proximity_assessment": proximity,
        "cause_hypotheses": {candidate: "HYPOTHESIS_NOT_NATIVE_CERTIFIED" for candidate in candidates},
        "observed_local_wall_topology_response": (
            "PRIOR_BEFORE_AFTER_VIDEO_SUPPORTED_NOT_ROOT_CAUSE"
            if prior else "NOT_ESTABLISHED"
        ),
        "pool_system_ruled_out": False,
        "terrain_or_level_settings_verified": False,
        "root_cause": "UNDETERMINED",
        "native_game_fix": False,
        "game_input_authorized": False,
        "before_structure_change": cfg["steps"]["backup"],
        "next_diagnostic": "CONTROL_LOCAL_WALL_GEOMETRY_AND_LEVEL_TERRAIN_STATE_SEPARATELY_ON_BACKED_UP_COPY",
        "forbidden_inferences": spec["forbidden_inferences"],
        "proof_ceiling": spec["root_cause_proof_ceiling"],
    }
