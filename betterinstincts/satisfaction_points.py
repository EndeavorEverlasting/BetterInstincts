"""Player-directed exact Satisfaction target planning (policy only).

The EA console command adds points; this planner never treats it as an
absolute setter or guesses native EA APIs. An installed, source-verified
game adapter remains responsible for effects and independent readback.
"""
from __future__ import annotations

import math
import re
from collections.abc import Mapping

SCHEMA = "betterinstincts.satisfaction-target/v1"
MAX_POLICY_POINTS = 2_000_000_000
MAX_OBSERVATION_AGE = 120.0
REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,119}$")


class SatisfactionTargetError(ValueError):
    pass


def _ref(value: object) -> bool:
    return isinstance(value, str) and REF.fullmatch(value) is not None


def _points(value: object, label: str) -> int:
    if type(value) is not int or not 0 <= value <= MAX_POLICY_POINTS:
        raise SatisfactionTargetError(label + "_INVALID")
    return value


def plan_satisfaction_target(
    *,
    actor_ref: str,
    target_points: int,
    observed: Mapping | None,
    game_build: str,
    now: float,
    player_requested: bool,
    native_exact_set_verified: bool = False,
    native_source_ref: str | None = None,
) -> dict:
    """Compute a one-Sim exact target without executing any game action.

    Recheck actor, build, observation freshness and live player authority
    before a host invokes any proposed operation. Native source proof
    cannot be replaced by a caller-supplied claim in live integration.
    """
    if not _ref(actor_ref) or not _ref(game_build):
        raise SatisfactionTargetError("ACTOR_OR_BUILD_INVALID")
    target = _points(target_points, "TARGET")
    if type(now) not in (int, float) or not math.isfinite(now) or now < 0:
        raise SatisfactionTargetError("CLOCK_INVALID")
    base = {
        "schema": SCHEMA, "actor_ref": actor_ref, "game_build": game_build,
        "target_points": target, "current_points": None, "delta": None,
        "suggested_command": None, "effect_authorized": False,
        "observation_capture_ref": None, "observation_timestamp": None,
        "proof_ceiling": "OFFLINE_ADVISORY_NOT_NATIVE_EFFECT_OR_GAME_CERTIFICATION",
    }
    if player_requested is not True:
        return {**base, "state": "PLAYER_REQUEST_REQUIRED"}
    if not isinstance(observed, Mapping):
        return {**base, "state": "OBSERVATION_REQUIRED"}
    if (observed.get("actor_ref") != actor_ref
            or observed.get("game_build") != game_build
            or observed.get("source") != "EA_NATIVE"
            or not _ref(observed.get("capture_ref"))):
        return {**base, "state": "OBSERVATION_SCOPE_UNVERIFIED"}
    stamp = observed.get("observed_at")
    if type(stamp) not in (int, float) or not math.isfinite(stamp):
        return {**base, "state": "OBSERVATION_TIME_UNVERIFIED"}
    if stamp > now or now - stamp > MAX_OBSERVATION_AGE:
        return {**base, "state": "OBSERVATION_STALE"}
    current = _points(observed.get("points"), "OBSERVED_POINTS")
    base.update(current_points=current, delta=target - current,
                observation_capture_ref=observed["capture_ref"],
                observation_timestamp=stamp)
    if target == current:
        return {**base, "state": "ALREADY_AT_TARGET"}
    if native_exact_set_verified is True and _ref(native_source_ref):
        return {
            **base, "state": "NATIVE_EXACT_SET_CANDIDATE",
            "native_operation": {
                "semantic": "SET_SATISFACTION_BALANCE",
                "actor_ref": actor_ref, "target_points": target,
                "source_ref": native_source_ref,
                "requires": ["FRESH_TARGET_IDENTITY", "PLAYER_FIRST",
                             "EXACT_BUILD", "ADMITTED_SAVE",
                             "ONE_EFFECT", "INDEPENDENT_READBACK"],
            },
        }
    if target < current:
        return {**base, "state": "NATIVE_SET_SOURCE_REQUIRED"}
    # The official cheat is additive. This is a non-native, lab-only
    # operator-assisted fallback, NEVER a queued autonomy action.
    return {
        **base, "state": "LAB_ADD_ONLY_CANDIDATE",
        "suggested_command": f"sims.give_satisfaction_points {target - current}",
        "fallback_mode": "LAB_ONLY_NOT_NATIVE_AUTONOMY",
    }


def verify_satisfaction_outcome(
    *, plan: Mapping, observed: Mapping, now: float
) -> dict:
    """Read back exact target and identity from an independent later capture."""
    if not isinstance(plan, Mapping) or plan.get("schema") != SCHEMA:
        raise SatisfactionTargetError("PLAN_INVALID")
    if not isinstance(observed, Mapping) or type(now) not in (int, float):
        return {"state": "RECONCILE_UNKNOWN", "verified": False}
    stamp = observed.get("observed_at")
    if (observed.get("actor_ref") != plan["actor_ref"]
            or observed.get("game_build") != plan["game_build"]
            or observed.get("source") != "EA_NATIVE"
            or not _ref(observed.get("capture_ref"))
            or type(stamp) not in (int, float) or not math.isfinite(stamp)
            or not math.isfinite(now) or stamp > now or now - stamp > MAX_OBSERVATION_AGE):
        return {"state": "RECONCILE_UNKNOWN", "verified": False}
    first = plan.get("observation_capture_ref")
    if (first and first == observed["capture_ref"]
            or type(plan.get("observation_timestamp")) in (int, float)
            and stamp <= plan["observation_timestamp"]):
        return {"state": "REPLAYED_CAPTURE", "verified": False}
    try:
        amount = _points(observed.get("points"), "OUTCOME_POINTS")
    except SatisfactionTargetError:
        return {"state": "RECONCILE_UNKNOWN", "verified": False}
    return {"state": "EXACT_TARGET_VERIFIED" if amount == plan["target_points"]
            else "TARGET_NOT_REACHED", "verified": amount == plan["target_points"],
            "observed_points": amount}
