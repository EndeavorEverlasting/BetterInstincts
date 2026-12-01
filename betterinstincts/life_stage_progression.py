"""Bounded, read-only advice on age-expiring opportunities (never age up)."""
import json
import sys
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
    return dict(result, state=("OPPORTUNITIES_OPEN" if pending else "OBSERVATION_REQUIRED"
                               if unknown else "REVIEW_UNAVAILABLE" if unavailable else "REVIEW_PREPARED"),
                opportunities=rows, next_opportunity=pending[0] if pending else None,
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
