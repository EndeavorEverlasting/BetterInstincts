"""Eco Lifestyle NAP weekend advisory over existing household goal receipts.

Offline, evaluate-only. An actual vote needs a separate exact-build EA-native
adapter and independent outcome proof. Nothing here reads saves or sends input.
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence

SCHEMA = "betterinstincts.nap-advisory/v1"
DAYS = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")
MAX_GOALS = 64
MAX_PLANS = 32
MAX_VOTE_LIMIT = 30


class NeighborhoodActionPlanError(ValueError):
    """Unbounded or structurally invalid advisory evidence."""


def _int(value: object, minimum: int, maximum: int) -> bool:
    return type(value) is int and minimum <= value <= maximum


def _ref(value: object) -> bool:
    return isinstance(value, str) and 1 <= len(value) <= 120 and all(
        char.isalnum() or char in "_-:." for char in value
    )


def voting_window(day: str, minute: int) -> bool:
    """Friday 08:00 <= now < Monday 18:00, in SIM TIME, never host time."""
    if day not in DAYS or not _int(minute, 0, 1439):
        raise NeighborhoodActionPlanError("INVALID_GAME_CLOCK")
    return (day == "FRI" and minute >= 8 * 60 or day in ("SAT", "SUN")
            or day == "MON" and minute < 18 * 60)


def _result(capture: str, gate: str, **extra: object) -> dict:
    return {
        "schema": SCHEMA, "capture_ref": capture, "gate": gate,
        "selected_plan_ref": None, "proposed_votes": 0,
        "dispatch_authorized": False, "native_effect_claim": "NONE",
        "proof_ceiling": "OFFLINE_NAP_POLICY_NOT_GAMEPLAY_CERTIFIED",
        **extra,
    }


def plan_neighborhood_action_turn(
    cascade: Mapping, goals: Sequence[Mapping], observation: Mapping,
) -> dict:
    """Rank only version-scoped, source-declared NAP/goal alignments.

    Observations can be caller assertions: even SOURCE_INSPECTED here is not
    independent authentication of EA. The native port must prove it later.
    """
    if not isinstance(cascade, Mapping) or cascade.get("schema") != "betterinstincts.domain-cascade-result/v1":
        raise NeighborhoodActionPlanError("CASCADE_RECEIPT_REQUIRED")
    if not isinstance(observation, Mapping) or observation.get("schema") != "betterinstincts.nap-observation/v1":
        raise NeighborhoodActionPlanError("NAP_OBSERVATION_REQUIRED")
    capture = observation.get("capture_ref")
    if not _ref(capture) or cascade.get("capture_ref") != capture:
        return _result(str(capture or "unknown"), "FRESH_SAME_CAPTURE_REQUIRED")
    if observation.get("player_directed") is not False or cascade.get("state") == "DOMAIN_CASCADE_YIELDED":
        return _result(capture, "PLAYER_FIRST")
    if observation.get("eco_lifestyle_installed") is not True:
        return _result(capture, "PACK_UNAVAILABLE_OR_UNKNOWN")
    build = observation.get("game_build")
    if not _ref(build) or observation.get("game_build_verified") is not True:
        return _result(capture, "EXACT_BUILD_REQUIRED")
    for field in ("sim_ref", "household_ref", "neighborhood_ref", "cycle_ref"):
        if not _ref(observation.get(field)):
            return _result(capture, "IDENTITY_SCOPE_REQUIRED")
    if observation.get("neighborhood_verified") is not True:
        return _result(capture, "NEIGHBORHOOD_REOBSERVE")
    day, minute = observation.get("game_weekday"), observation.get("game_minute")
    if day not in DAYS or not _int(minute, 0, 1439):
        return _result(capture, "GAME_CLOCK_REOBSERVE")
    if not isinstance(goals, (list, tuple)) or len(goals) > MAX_GOALS:
        raise NeighborhoodActionPlanError("GOALS_UNBOUNDED")
    domain_weights: dict[str, float] = {}
    goal_ids: set[str] = set()
    for goal in goals:
        if not isinstance(goal, Mapping) or not _ref(goal.get("id")) or not _ref(goal.get("domain")):
            raise NeighborhoodActionPlanError("INVALID_GOAL")
        if goal["id"] in goal_ids:
            raise NeighborhoodActionPlanError("DUPLICATE_GOAL")
        goal_ids.add(goal["id"])
        weight = goal.get("priority")
        if type(weight) not in (int, float) or not math.isfinite(weight) or not 0 <= weight <= 100:
            raise NeighborhoodActionPlanError("GOAL_PRIORITY_INVALID")
        if goal.get("status", "READY") == "READY":
            domain_weights[goal["domain"]] = min(400.0, domain_weights.get(goal["domain"], 0) + weight)
    plans = observation.get("candidate_plans")
    active = observation.get("active_plans")
    if not isinstance(plans, list) or len(plans) > MAX_PLANS or not isinstance(active, list) or len(active) > MAX_PLANS:
        raise NeighborhoodActionPlanError("NAP_LIST_UNBOUNDED")
    if any(not _ref(x) for x in active) or len(active) != len(set(active)):
        raise NeighborhoodActionPlanError("NAP_ACTIVE_ID_INVALID")
    scored: list[tuple[float, str]] = []
    seen: set[str] = set()
    for plan in plans:
        if not isinstance(plan, Mapping) or not _ref(plan.get("plan_ref")):
            raise NeighborhoodActionPlanError("NAP_CANDIDATE_INVALID")
        ref = plan["plan_ref"]
        if ref in seen:
            raise NeighborhoodActionPlanError("NAP_CANDIDATE_DUPLICATE")
        seen.add(ref)
        if ref in active or plan.get("eligible") is not True:
            continue
        if (plan.get("effect_build") != build or
                plan.get("effect_evidence") not in ("SOURCE_INSPECTED", "LIVE_OBSERVED") or
                not _ref(plan.get("effect_source_ref"))):
            continue
        positive, negative = plan.get("aligned_domains"), plan.get("opposed_domains")
        if not isinstance(positive, list) or not isinstance(negative, list) or len(positive) > 32 or len(negative) > 32:
            raise NeighborhoodActionPlanError("NAP_EFFECT_DOMAINS_INVALID")
        if any(not _ref(k) for k in positive + negative) or set(positive) & set(negative):
            raise NeighborhoodActionPlanError("NAP_EFFECT_CONTRADICTION")
        utility = sum(domain_weights.get(k, 0) for k in set(positive)) - sum(
            domain_weights.get(k, 0) for k in set(negative))
        if utility > 0:
            scored.append((utility, ref))
    scored.sort(key=lambda x: (-x[0], x[1]))
    if not scored or (len(scored) > 1 and scored[0][0] == scored[1][0]):
        return _result(capture, "NO_EVIDENCE_BACKED_UNIQUE_GOAL_ALIGNMENT", candidate_count=len(scored))
    candidate = scored[0][1]
    common = {"selected_plan_ref": candidate, "relative_alignment_score": scored[0][0],
              "candidate_count": len(scored), "game_cycle_ref": observation["cycle_ref"]}
    if not voting_window(day, minute):
        return _result(capture, "PREPARE_FOR_NEXT_VOTING_WINDOW", **common)
    if observation.get("voting_window_native_observed") is not True:
        return _result(capture, "NATIVE_VOTING_WINDOW_UNVERIFIED", **common)
    if observation.get("player_authorized_nap_delegation") is not True:
        return _result(capture, "OPT_IN_REQUIRED", **common)
    if observation.get("sim_vote_eligible") is not True:
        return _result(capture, "SIM_ELIGIBILITY_UNVERIFIED", **common)
    if observation.get("game_paused") is not False:
        return _result(capture, "PAUSED_OR_UNKNOWN_GAME", **common)
    if observation.get("pending_vote_outcome") in ("PENDING", "UNKNOWN"):
        return _result(capture, "RECONCILE_PRIOR_VOTE_FIRST", **common)
    slots, cap = observation.get("active_plan_count"), observation.get("plan_slot_limit")
    if not _int(slots, 0, 32) or not _int(cap, 1, 32) or slots != len(active):
        return _result(capture, "NAP_CAPACITY_UNVERIFIED", **common)
    if slots >= cap:
        return _result(capture, "NAP_CAPACITY_FULL_REPEAL_REVIEW", **common)
    points, reserve, cost, vote_limit = (observation.get(k) for k in
                                         ("influence_points", "influence_reserve", "vote_cost", "weekly_vote_limit"))
    if not _int(points, 0, 1_000_000) or not _int(reserve, 0, 1_000_000) or not _int(cost, 1, 10000) or not _int(vote_limit, 1, MAX_VOTE_LIMIT):
        return _result(capture, "INFLUENCE_BUDGET_UNVERIFIED", **common)
    if observation.get("vote_cost_build") != build or not _ref(observation.get("vote_cost_source_ref")):
        return _result(capture, "NATIVE_VOTE_COST_UNVERIFIED", **common)
    affordable = max(0, (points - reserve) // cost)
    if affordable == 0:
        return _result(capture, "PRESERVE_INFLUENCE_RESERVE", **common)
    return _result(capture, "RECOMMENDED_NATIVE_VOTE_REVIEW", proposed_votes=min(affordable, vote_limit),
                   affordable_votes=affordable, cost_per_vote=cost, **common)


def reconcile_single_vote(before: Mapping, after: Mapping, *,
                          native_acknowledged: bool) -> dict:
    """Validate a claimed one-vote readback; never retry uncertain submission."""
    if not isinstance(before, Mapping) or not isinstance(after, Mapping):
        return {"gate": "UNKNOWN_EFFECT_HOLD", "can_retry": False}
    keys = ("game_build", "household_ref", "sim_ref", "neighborhood_ref", "cycle_ref", "plan_ref")
    if any(not _ref(before.get(k)) or before.get(k) != after.get(k) for k in keys):
        return {"gate": "UNKNOWN_EFFECT_HOLD", "can_retry": False}
    point_cost = before.get("vote_cost")
    if not _int(point_cost, 1, 10000):
        return {"gate": "UNKNOWN_EFFECT_HOLD", "can_retry": False}
    if (native_acknowledged is True and _ref(before.get("capture_ref")) and
            _ref(after.get("capture_ref")) and before["capture_ref"] != after["capture_ref"] and
            _int(before.get("influence_points"), 0, 1_000_000) and
            _int(after.get("influence_points"), 0, 1_000_000) and
            _int(before.get("plan_votes"), 0, 1_000_000) and
            _int(after.get("plan_votes"), 0, 1_000_000) and
            after["influence_points"] == before["influence_points"] - point_cost and
            after["plan_votes"] == before["plan_votes"] + 1):
        return {"gate": "ONE_VOTE_REPORTED_CONFIRMED", "can_retry": False,
                "proof_ceiling": "CALLER_ATTESTED_READBACK_NOT_NATIVE_CERTIFIED"}
    return {"gate": "UNKNOWN_EFFECT_HOLD", "can_retry": False}
