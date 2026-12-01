"""Bounded, read-only advice on age-expiring opportunities (never age up)."""
import json
import math
import sys

from betterinstincts.decision_horizon import DecisionHorizonError, optimize_activity_plan
from collections.abc import Mapping

# Semantic IDs, not EA tuning IDs; ordinal priority is policy, not measured gain.
CATALOG = (
    ("scouting", "seasons", "Scouting Aptitude", "reward", "Complete all nine badges"),
    ("goal_oriented", "high_school_years", "Highflier", "reward", "Complete Goal Oriented"),
    ("live_fast", "high_school_years", "Dauntless", "reward", "Complete Live Fast"),
    ("admired_icon", "high_school_years", "Iconic", "reward", "Complete Admired Icon"),
    ("drama_llama", "high_school_years", "Untroubled", "reward", "Complete Drama Llama"),
    ("chess", "high_school_years", "Chess Master", "reward", "Reach top chess team rank"),
    ("computer", "high_school_years", "L33T Hacker", "reward", "Reach top computer team rank"),
    ("football", "high_school_years", "Star Player", "reward", "Reach top football team rank"),
    ("cheer", "high_school_years", "Cheer Champion", "reward", "Reach top cheer team rank"),
    ("prankster", "high_school_years", "Authentic Prankster", "reward", "Max Mischief as teen"),
    ("responsibility", "parenthood", "Responsible", "transition", "Homework and chores"),
    ("manners", "parenthood", "Good Manners", "transition", "Practice manners and clean up"),
    ("empathy", "parenthood", "Compassionate", "transition", "Volunteer and comfort Sims"),
    ("conflict_resolution", "parenthood", "Mediator", "transition", "Apologize and repair relationships"),
    ("emotional_control", "parenthood", "Emotional Control", "transition", "Journal or regulate emotions"),
    ("graduation", "high_school_years", "Valedictorian opportunity", "transition", "Maintain A grade and enrollment; award contingent"),
    ("acne", "high_school_years", "Clear acne before age-up", "precaution", "Use facial cleanser if needed; fix is build-dependent"),
)

def _bellman_candidate(packet, observation, rows, capture_ref):
    """Reuse the canonical PS-0245 engine; independently validate this bridge.

    A claimed reviewed packet is input evidence, not proof the game was observed.
    No model without fresh actor/pack/time evidence can displace the fallback.
    """
    fallback = {"mode": "ORDINAL_FALLBACK", "gate": "NO_QUALIFIED_BELLMAN_PACKET",
                "next_step_id": None, "execute_allowed": False, "control_permit": None}
    if packet is None:
        return fallback
    known = {row["id"] for row in rows if row["state"] == "OPEN"}
    if (not isinstance(packet, Mapping)
            or packet.get("schema") != "betterinstincts.life-stage-bellman-packet/v1"
            or packet.get("capture_ref") != capture_ref
            or packet.get("sim_id") != observation["sim_id"]
            or packet.get("game_build") != observation["game_build"]
            or packet.get("evidence_state") != "LOCAL_OBSERVED"
            or packet.get("independent_reviewed") is not True
            or not all(isinstance(packet.get(k), str) and packet[k].strip()
                       for k in ("producer_ref", "reviewer_ref", "age_window_evidence_ref"))
            or packet.get("producer_ref") == packet.get("reviewer_ref")
            or packet.get("age_window_capture_ref") != capture_ref):
        return {**fallback, "gate": "BELLman_PACKET_PROVENANCE_UNQUALIFIED".upper()}
    minutes = packet.get("minutes_until_transition")
    horizon = packet.get("horizon_minutes")
    if (type(minutes) not in (int, float) or not math.isfinite(minutes)
            or not 0 < minutes <= 10000 or type(horizon) not in (int, float)
            or not math.isfinite(horizon) or not 0 < horizon <= minutes):
        return {**fallback, "gate": "TRANSITION_WINDOW_INVALID"}
    snap, steps, routes = packet.get("snapshot"), packet.get("steps"), packet.get("routes")
    if (not isinstance(snap, Mapping)
            or snap.get("capture_ref") != capture_ref
            or snap.get("sim_ref") != observation["sim_id"]
            or snap.get("selected_sim_ref") != observation["sim_id"]
            or snap.get("game_build") != observation["game_build"]
            or snap.get("mode") != "PLANNING"
            or not isinstance(steps, list) or not 1 <= len(steps) <= 24
            or not isinstance(routes, list) or len(routes) > 96):
        return {**fallback, "gate": "BELLMAN_ACTOR_OR_BOUNDS_INVALID"}
    if not known:
        return {**fallback, "gate": "NO_OPEN_OPPORTUNITIES"}
    for step in steps:
        if (not isinstance(step, Mapping) or step.get("id") not in known
                or step.get("kind") != "ACTIVITY"
                or step.get("domain") not in ("aspirations", "skills_whims", "career")
                or not isinstance(step.get("evidence_ref"), str)
                or not step["evidence_ref"].strip()
                or type(step.get("irreversible", False)) is not bool
                or step.get("irreversible", False)
                or step.get("cheat", False) is not False
                or step.get("operator_authorized", False) is not False
                or type(step.get("deadline_minutes")) not in (int, float)
                or not math.isfinite(step["deadline_minutes"])
                or not 0 < step["deadline_minutes"] <= minutes):
            return {**fallback, "gate": "BELLMAN_STEP_NOT_EXPIRING_OR_UNSAFE"}
    try:
        report = optimize_activity_plan(
            snap, steps, routes, capture_ref=capture_ref,
            horizon_minutes=horizon,
            max_expansions=packet.get("max_expansions", 1000),
            max_depth=packet.get("max_depth", 6),
            markov=packet.get("markov"),
        )
    except (DecisionHorizonError, ValueError, KeyError, TypeError,
            OverflowError, ZeroDivisionError):
        return {**fallback, "gate": "BELLMAN_MODEL_REJECTED"}
    step = report.get("next_step")
    if (report.get("gate") == "FORECAST_STAGED_NOT_DISPATCHABLE"
            and report.get("truncated") is False
            and isinstance(step, Mapping)
            and step.get("step_id") in known
            and type(report.get("expected_net_utility")) in (int, float)
            and report["expected_net_utility"] > 0):
        return {"mode": "BELLMAN_FORECAST", "gate": report["gate"],
                "next_step_id": step["step_id"], "execute_allowed": False,
                "control_permit": None,
                "expected_net_utility": report["expected_net_utility"],
                "forecast_count": len(report.get("forecast_steps", [])),
                "model_evidence_ceiling": "CLAIMED_LOCAL_OBSERVATION_NOT_HOST_CERTIFIED"}
    # A qualified model finding no safe/positive path must not reinstate a
    # blind ordinal suggestion for the same supplied action window.
    return {"mode": "BELLMAN_ABSTAIN", "gate": report.get("gate", "PLANNER_ABSTAIN"),
            "next_step_id": None, "execute_allowed": False, "control_permit": None}


def evaluate_life_stage(observation, *, life_stage, capture_ref, player_directed=False,
                        needs_urgent=False):
    result = {"schema": "betterinstincts.life-stage-advice/v1", "control_permit": None,
              "age_up_authorized": False, "proof_ceiling": "SUPPLIED_OBSERVATION_POLICY_ONLY",
              "opportunities": []}
    if player_directed or needs_urgent:
        return dict(result, state="DEFER_PLAYER_OR_NEEDS")
    if life_stage != "teen":
        return dict(result, state="STAGE_NOT_COVERED" if life_stage else "OBSERVATION_REQUIRED")
    if (not isinstance(observation, Mapping) or observation.get("enabled") is not True
            or observation.get("capture_ref") != capture_ref
            or not isinstance(capture_ref, str) or not capture_ref.strip()
            or not all(isinstance(observation.get(k), str) and observation[k].strip()
                       for k in ("sim_id", "game_build"))):
        return dict(result, state="OBSERVATION_REQUIRED")
    packs, progress = observation.get("packs"), observation.get("progress")
    if not isinstance(packs, Mapping) or not isinstance(progress, Mapping):
        return dict(result, state="OBSERVATION_REQUIRED")
    rows = []
    states = {"reward": {"earned": "EARNED", "missing": "OPEN"},
              "transition": {"target_met": "PREPARED_NOT_AWARDED", "below_target": "OPEN",
                             "unavailable": "UNAVAILABLE"},
              "precaution": {"clear": "PRECAUTION_MET", "present": "OPEN",
                             "fix_verified": "PRECAUTION_NOT_REQUIRED"}}
    for key, pack, reward, kind, preparation in CATALOG:
        owned, observed = packs.get(pack), progress.get(key)
        state = ("NOT_APPLICABLE" if owned is False else
                 states[kind].get(observed, "UNKNOWN") if owned is True and isinstance(observed, str)
                 else "UNKNOWN")
        rows.append(dict(id=key, pack=pack, reward=reward, kind=kind,
                         state=state, preparation=preparation))
    pending = [r["id"] for r in rows if r["state"] == "OPEN"]
    unknown = [r["id"] for r in rows if r["state"] == "UNKNOWN"]
    unavailable = [r["id"] for r in rows if r["state"] == "UNAVAILABLE"]
    bellman = _bellman_candidate(observation.get("bellman_packet"), observation, rows, capture_ref)
    selected = (bellman["next_step_id"] if bellman["mode"] == "BELLMAN_FORECAST"
                else None if bellman["mode"] == "BELLMAN_ABSTAIN"
                else pending[0] if pending else None)
    return dict(result, state=("OPPORTUNITIES_OPEN" if pending else "OBSERVATION_REQUIRED"
                               if unknown else "REVIEW_UNAVAILABLE" if unavailable else "REVIEW_PREPARED"),
                opportunities=rows, next_opportunity=selected,
                ranking_mode=bellman["mode"], bellman=bellman,
                unknown_ids=unknown, unavailable_ids=unavailable,
                ordinary_skills="DEFER_WHEN_AGE_EXCLUSIVE_OPPORTUNITY_OPEN",
                transition_policy="PLAYER_DECISION_ONLY")

def main():
    raw = sys.stdin.read(65537)
    if len(raw) > 65536:
        raise SystemExit("Observation too large")
    data = json.loads(raw)
    print(json.dumps(evaluate_life_stage(data["observation"], life_stage=data.get("life_stage"),
          capture_ref=data["capture_ref"], player_directed=data.get("player_directed", False),
          needs_urgent=data.get("needs_urgent", False)), indent=2))

if __name__ == "__main__":
    main()
