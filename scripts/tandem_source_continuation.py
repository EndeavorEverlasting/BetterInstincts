"""BetterInstincts consumer for MoonWake's bounded source-continuation advice.

Consumes a claimant-only MoonWake envelope; requires independent BetterInstincts
consultation and branch evidence. Never permits Sims input, approval clicks,
unknown save effects, or native certification by inference.
"""
from __future__ import annotations

import re

REF = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/#-]{0,127}\Z")
CANDIDATE_ACTIONS = {"INSPECT_CURRENT_SOURCE", "IMPLEMENT_ADMITTED_SOURCE",
                     "RUN_ADMITTED_LOCAL_TESTS", "BUILD_ADMITTED_SOURCE",
                     "VERIFY_PROVIDER_OR_SOURCE_READBACK"}


def assess(*, shared: dict, consultation_pass: bool, writer_verified: bool,
           game_effect_unknown: bool, player_busy: bool, operator_stop: bool,
           exact_parent_open: bool, startup_result: dict | None = None) -> dict:
    """Project portable advice onto the BI source lane without granting effects."""
    for name, val in (("consultation_pass", consultation_pass), ("writer_verified", writer_verified),
                      ("game_effect_unknown", game_effect_unknown), ("player_busy", player_busy),
                      ("operator_stop", operator_stop), ("exact_parent_open", exact_parent_open)):
        if type(val) is not bool:
            raise ValueError("INVALID_BOOLEAN:" + name)
    if type(shared) is not dict or shared.get("schema_version") != "moonwake.boundary-to-work/v1":
        raise ValueError("UNSUPPORTED_SHARED_ENVELOPE")
    if shared.get("proof_ceiling") != "CALLER_ATTESTED_POLICY_ONLY_NO_RUNTIME_OR_PROVIDER_EFFECT":
        raise ValueError("UNTRUSTED_SHARED_PROOF")
    if shared.get("disposition") not in {
        "STOP", "RECONCILE_EFFECT_CONTINUE_DISJOINT", "OPERATOR_EFFECT_GATE_CONTINUE_DISJOINT",
        "CONTINUE_ADMITTED_WORK", "RECOVER_CAPABILITY_OR_AUTHORITY"
    }:
        raise ValueError("UNKNOWN_SHARED_DISPOSITION")
    if shared.get("approval_granted") is not False or shared.get("game_effect_performed") is not False:
        raise ValueError("SHARED_EFFECT_CLAIM_FORBIDDEN")
    candidates = shared.get("admitted")
    if type(candidates) is not list or len(candidates) > 32:
        raise ValueError("INVALID_SHARED_CANDIDATES")
    if startup_result is not None:
        if type(startup_result) is not dict or startup_result.get("schema") != "betterinstincts.startup-recovery-assessment/v1":
            raise ValueError("INVALID_STARTUP_ASSESSMENT")
        if startup_result.get("control_permit") is not None:
            raise ValueError("UNEXPECTED_STARTUP_CONTROL_PERMIT")
    seen, permitted = set(), []
    for c in candidates:
        if type(c) is not dict or set(c) != {"id", "action", "transport"}:
            raise ValueError("INVALID_CANDIDATE")
        if (not isinstance(c["id"], str) or not REF.fullmatch(c["id"]) or
                c["id"] in seen or c["action"] not in CANDIDATE_ACTIONS or
                c["transport"] not in {"LOCAL_NATIVE", "CONNECTED_PROVIDER", "TRUSTED_PUBLISHER"}):
            raise ValueError("UNRECOGNIZED_CANDIDATE")
        seen.add(c["id"])
        permitted.append(c)
    if operator_stop or not exact_parent_open or shared["disposition"] == "STOP":
        decision, permitted = "STOP_NO_SOURCE_OR_GAME_EFFECT", []
    elif not consultation_pass:
        decision, permitted = "RUN_EXISTING_SEMANTIC_PREFLIGHT", []
    elif not writer_verified:
        decision, permitted = "VERIFY_ONE_WRITER_LANE", []
    elif permitted:
        decision = "CONTINUE_BOUNDED_SOURCE_WORK"
    else:
        decision = "RECOVER_EXISTING_SOURCE_OR_CAPABILITY"
    if game_effect_unknown:
        game_gate = "RECONCILE_GAME_EFFECT_BEFORE_RETRY"
    elif player_busy:
        game_gate = "YIELD_GAME_INPUT_TO_PLAYER"
    elif startup_result is not None:
        game_gate = startup_result.get("next_gate")
    else:
        game_gate = "EXACT_BUILD_SAVE_SCENE_HOST_ADMISSION_REQUIRED"
    return {"schema": "betterinstincts.tandem-source-continuation/v1",
            "decision": decision, "candidate_source_actions": permitted,
            "game_gate": game_gate, "game_effect_permit": None,
            "approval_click_permit": None, "source_execution_performed": False,
            "native_game_certified": False, "strangler_capture_stored": False,
            "proof_ceiling": "CANDIDATE_ONLY_REQUIRES_LOCAL_PREFLIGHT_PROVIDER_AND_HOST_PROOF"}


def main() -> int:
    """Bounded JSON-stdin bridge for local agents; never executes game effects."""
    import json
    import sys
    try:
        raw = sys.stdin.read(65537)
        if len(raw) > 65536:
            raise ValueError("PACKET_TOO_LARGE")
        result = assess(**json.loads(raw))
        print(json.dumps(result, sort_keys=True))
        return 0 if result["decision"] == "CONTINUE_BOUNDED_SOURCE_WORK" else 20
    except (TypeError, ValueError, KeyError):
        print(json.dumps({"decision": "INVALID_INPUT", "game_effect_permit": None}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
