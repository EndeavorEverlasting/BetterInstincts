"""Pure, no-input action/traversal alternation from supplied VOI/SLAM evidence.

Not a Sims adapter. An attested native affordance and a separate player/scene/
queue/effect permit remain mandatory before a host may enqueue any step.
"""
from __future__ import annotations

import math
import re

SCHEMA = "betterinstincts.queue-travel-intent/v1"
OUTCOME = "OFFLINE_CANDIDATE_NOT_GAME_CERTIFIED"
TOKEN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:/#-]{0,119}$")
MAX_TASKS = 16
TRAVEL_THRESHOLD = 3.0  # strictly greater than three seconds in explicit calibrated clock


class QueueTravelError(ValueError):
    pass


def _ref(value):
    return isinstance(value, str) and TOKEN.fullmatch(value) is not None


def _hold(reason, source):
    return {"schema": SCHEMA, "state": "HOLD", "reason": reason,
            "source_ref": source, "steps": [], "execute_allowed": False,
            "native_event_feed_certified": False, "proof": OUTCOME}


def plan(observation):
    """Make a review-only plan; no HUD, EA, window or queue mutation occurs."""
    if type(observation) is not dict or set(observation) != {
        "source_ref", "game_build", "scene", "actor_ref", "queue_owner",
        "player_present", "source_status", "time_basis", "tasks",
    }:
        raise QueueTravelError("INVALID_OBSERVATION_SHAPE")
    src = observation["source_ref"]
    if not all(_ref(observation.get(k)) for k in ("source_ref", "game_build", "actor_ref")):
        raise QueueTravelError("INVALID_PROVENANCE")
    tasks = observation["tasks"]
    if type(tasks) is not list or not 1 <= len(tasks) <= MAX_TASKS:
        raise QueueTravelError("TASK_BOUNDS")
    if observation["player_present"] is not False or observation["queue_owner"] != "AGENT":
        return _hold("PLAYER_OR_QUEUE_AUTHORITY", src)
    if observation["scene"] != "LIVE" or observation["source_status"] != "FRESH_NATIVE_OBSERVATION":
        return _hold("SCENE_OR_SOURCE_NOT_VERIFIED", src)
    if observation["time_basis"] not in ("WALL_SECONDS", "ACTIVE_SIM_SECONDS"):
        return _hold("UNSUPPORTED_TIME_BASIS", src)
    steps = []
    seen = set()
    for position, row in enumerate(tasks):
        if type(row) is not dict or set(row) != {"task_ref", "target_ref", "route_from_previous"}:
            raise QueueTravelError("TASK_SHAPE")
        if not _ref(row["task_ref"]) or not _ref(row["target_ref"]) or row["task_ref"] in seen:
            raise QueueTravelError("INVALID_OR_REPLAYED_TASK")
        seen.add(row["task_ref"])
        route = row["route_from_previous"]
        if position == 0:
            if route is not None:
                raise QueueTravelError("FIRST_TASK_MUST_NOT_HAVE_ROUTE")
        else:
            if type(route) is not dict or set(route) != {
                "traversal_seconds", "basis", "clock_basis", "evidence_ref", "evidence_age_seconds",
                "game_build", "teleport_affordance_ref", "teleport_exact_build_verified",
            }:
                return _hold("VOI_SLAM_ROUTE_UNKNOWN", src)
            duration, age = route["traversal_seconds"], route["evidence_age_seconds"]
            if (type(duration) not in (int, float) or not math.isfinite(duration)
                    or duration < 0 or duration > 3600 or type(age) not in (int, float)
                    or not math.isfinite(age) or age < 0 or age > 2.0
                    or route["basis"] != "CALIBRATED_VOI_SLAM"
                    or route["clock_basis"] != observation["time_basis"]
                    or route["game_build"] != observation["game_build"]
                    or not _ref(route["evidence_ref"])):
                return _hold("UNVERIFIED_STALE_OR_WRONG_BUILD_ROUTE", src)
            if duration > TRAVEL_THRESHOLD:
                if route["teleport_exact_build_verified"] is not True or not _ref(route["teleport_affordance_ref"]):
                    return _hold("NATIVE_TELEPORT_AFFORDANCE_NOT_VERIFIED", src)
                steps.append({"kind": "TELEPORT", "destination_ref": row["target_ref"],
                              "evidence_ref": route["evidence_ref"],
                              "affordance_ref": route["teleport_affordance_ref"]})
        steps.append({"kind": "TASK", "task_ref": row["task_ref"], "target_ref": row["target_ref"]})
    return {"schema": SCHEMA, "state": "PLAN_REVIEW_ONLY", "reason": None,
            "source_ref": src, "steps": steps, "execute_allowed": False,
            "native_event_feed_certified": False, "proof": OUTCOME}
