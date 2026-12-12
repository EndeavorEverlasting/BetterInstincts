"""Bounded roster-wide Servo Durability tune-up recommendation.

Uses native four-motive evidence supplied by an exact-build sensor. No
portrait clicks, independent scheduler, queue injection, or game writes.
"""
from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence

SCHEMA = "betterinstincts.servo-care/v1"
MAX_ROSTER = 32
MAX_OBSERVATION_AGE = 180.0
DURABILITY_TUNE_UP_AT = 0.40
DURABILITY_CLEAR_ABOVE = 0.60
REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,119}$")


class ServoCareError(ValueError):
    pass


def _ref(value: object) -> bool:
    return isinstance(value, str) and REF.fullmatch(value) is not None


def _fresh(value: object, now: float) -> bool:
    return (type(value) in (int, float) and math.isfinite(value)
            and 0 <= value <= now and now - value <= MAX_OBSERVATION_AGE)


def evaluate_servo_care(
    *,
    roster: Sequence[Mapping],
    caregivers: Sequence[Mapping],
    game_build: str,
    now: float,
    next_portrait_index: int = 0,
    roster_complete: bool = False,
    player_active: bool = False,
) -> dict:
    """One bounded pass, up to one advisory candidate per invocation.

    Native household scope and actual Servo life-state tags are required.
    The caller owns persistence, cadence, admitted queue operations and
    independent outcomes. A proposed action is not an EA interaction.
    """
    if not _ref(game_build) or type(now) not in (int, float) or not math.isfinite(now) or now < 0:
        raise ServoCareError("BUILD_OR_CLOCK_INVALID")
    if (not isinstance(roster, (list, tuple)) or not 1 <= len(roster) <= MAX_ROSTER
            or not all(isinstance(r, Mapping) and _ref(r.get("sim_ref")) for r in roster)):
        raise ServoCareError("ROSTER_INVALID")
    ids = [r["sim_ref"] for r in roster]
    if len(ids) != len(set(ids)):
        raise ServoCareError("DUPLICATE_SIM_IDENTITY")
    if (not isinstance(caregivers, (list, tuple)) or len(caregivers) > MAX_ROSTER
            or not all(isinstance(r, Mapping) and _ref(r.get("actor_ref")) for r in caregivers)):
        raise ServoCareError("CAREGIVERS_INVALID")
    if type(next_portrait_index) is not int or next_portrait_index < 0:
        raise ServoCareError("CURSOR_INVALID")
    base = {
        "schema": SCHEMA, "game_build": game_build, "roster_size": len(roster),
        "observed_members": 0, "servo_members": 0, "unknown_members": 0,
        "candidate": None, "next_portrait_index": (next_portrait_index + 1) % len(roster),
        "effect_authorized": False,
        "proof_ceiling": "OFFLINE_ADVISORY_NOT_NATIVE_QUEUE_OR_GAME_CERTIFICATION",
    }
    if not roster_complete:
        return {**base, "state": "ROSTER_INCOMPLETE"}
    if player_active:
        return {**base, "state": "YIELD_TO_PLAYER"}
    qualified = []
    for offset in range(len(roster)):
        row = roster[(next_portrait_index + offset) % len(roster)]
        if (row.get("game_build") != game_build or row.get("life_state_source") != "EA_NATIVE"
                or not _ref(row.get("life_state_capture_ref")) or not _fresh(row.get("observed_at"), now)):
            base["unknown_members"] += 1
            continue
        base["observed_members"] += 1
        if row.get("life_state") != "SERVO":
            continue
        base["servo_members"] += 1
        if (row.get("motive_schema") != "SERVO_FOUR"
                or row.get("durability_source") != "EA_NATIVE"
                or not _ref(row.get("durability_capture_ref"))
                or not _fresh(row.get("durability_observed_at"), now)):
            base["unknown_members"] += 1
            continue
        durability = row.get("durability")
        charge = row.get("charge")
        if (type(durability) not in (int, float) or not math.isfinite(durability)
                or not 0 <= durability <= 1
                or type(charge) not in (int, float) or not math.isfinite(charge)
                or not 0 <= charge <= 1):
            base["unknown_members"] += 1
            continue
        if durability > DURABILITY_TUNE_UP_AT or charge < 0.15:
            continue
        queue = row.get("queue")
        if (not isinstance(queue, list) or len(queue) > 16
                or any(not isinstance(q, Mapping) for q in queue)):
            base["unknown_members"] += 1
            continue
        if row.get("player_queue_owned") is not False:
            continue
        if any(q.get("semantic") == "SERVO_TUNE_UP" and q.get("target_ref") == row["sim_ref"] for q in queue):
            continue
        qualified.append(row)
    if not qualified:
        return {**base, "state": "OBSERVE_OR_NO_MAINTENANCE"}
    for row in qualified:
        actor = None
        if row.get("verified_self_maintenance") is True:
            actor = row["sim_ref"]
        else:
            for carer in caregivers:
                if (carer.get("actor_ref") in ids
                        and carer.get("native_tune_up_verified") is True
                        and carer.get("game_build") == game_build
                        and carer.get("available") is True
                        and carer.get("player_queue_owned") is False
                        and _fresh(carer.get("observed_at"), now)
                        and isinstance(carer.get("queue"), list)
                        and len(carer["queue"]) <= 16
                        and all(isinstance(q, Mapping) for q in carer["queue"])
                        and not any(q.get("semantic") == "SERVO_TUNE_UP"
                                    and q.get("target_ref") == row["sim_ref"]
                                    for q in carer["queue"])):
                    actor = carer["actor_ref"]
                    break
        if actor is None:
            continue
        return {
            **base, "state": "TUNE_UP_PROPOSED",
            "candidate": {
                "action_semantic": "SERVO_TUNE_UP",
                "actor_ref": actor, "target_ref": row["sim_ref"],
                "durability_observed": row["durability"],
                "life_state_capture_ref": row["life_state_capture_ref"],
                "durability_capture_ref": row["durability_capture_ref"],
                "requires": ["NATIVE_AFFORDANCE_DISCOVERY", "FRESH_ROSTER",
                             "FRESH_ACTOR_AND_TARGET", "PLAYER_FIRST",
                             "QUEUE_CAPACITY_AND_ORIGIN", "SAVE_AND_PATCH_ADMISSION",
                             "EXACT_BUILD", "ONE_EFFECT", "INDEPENDENT_READBACK"],
            },
        }
    return {**base, "state": "NO_ELIGIBLE_CAREGIVER"}
