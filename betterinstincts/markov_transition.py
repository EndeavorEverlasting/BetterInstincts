"""Bounded, action-conditioned Markov forecasts; no history or game IO.

The caller owns event verification and aggregation. This policy checks the
shape and declared scope of reviewed summaries, not authenticity of claims.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import math
import re

SCHEMA = "betterinstincts.markov-transition/v1"
MAX_ROWS = 256
MAX_COUNT = 100_000
MIN_TRAIN = 12
MIN_HOLDOUT = 8
MIN_IMPROVEMENT = 0.01
REF = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,95}")
BUILD = re.compile(r"[0-9]+(?:\.[0-9]+){3}")


def valid_transition_ref(value):
    return type(value) is str and REF.fullmatch(value) is not None


def _count(value):
    return type(value) is int and 0 <= value <= MAX_COUNT


def _probability(value):
    return type(value) in (int, float) and 0 <= value <= 1 and math.isfinite(value)


def _brier(p, successes, failures):
    return (successes * (1 - p) ** 2 + failures * p ** 2) / (successes + failures)


@dataclass(frozen=True)
class TransitionEstimate:
    probability: float
    training_count: int
    holdout_count: int
    baseline_brier: float
    markov_brier: float


def compile_transitions(packet, snapshot, *, capture_ref, baselines):
    """Index reviewed conditional rows once per plan; each lookup is O(1).

    A row is P(success, next=action | previous, chosen action), with the
    complement absorbing into re-observation. Unknown/sparse/losing rows
    retain the supplied action probability; the model never creates actions.
    """
    def receipt(state, reason, **extra):
        return {"state": state, "reason": reason, "execute_allowed": False,
                "control_permit": None, **extra}

    if packet is None:
        return {}, receipt("BASELINE", "NO_MARKOV_SUMMARY")
    if not isinstance(packet, Mapping) or packet.get("schema") != SCHEMA:
        return {}, receipt("BASELINE", "MARKOV_SCHEMA_INVALID")
    scope_keys = ("sim_ref", "household_ref", "game_build", "installation_profile")
    if (not isinstance(snapshot, Mapping) or not valid_transition_ref(capture_ref)
            or packet.get("capture_ref") != capture_ref
            or snapshot.get("capture_ref") != capture_ref
            or snapshot.get("selected_sim_ref") != snapshot.get("sim_ref")
            or any(not valid_transition_ref(snapshot.get(k)) or packet.get(k) != snapshot[k]
                   for k in scope_keys)
            or not BUILD.fullmatch(snapshot["game_build"])
            or not valid_transition_ref(snapshot.get("markov_state_ref"))
            or snapshot.get("markov_state_capture_ref") != capture_ref
            or not valid_transition_ref(snapshot.get("markov_state_evidence_ref"))):
        return {}, receipt("BASELINE", "MARKOV_SCOPE_OR_STATE_UNVERIFIED")
    refs = [packet.get(k) for k in ("producer_ref", "reviewer_ref",
                                    "training_ref", "holdout_ref")]
    times = [packet.get(k) for k in ("training_end_ms", "holdout_start_ms",
                                     "holdout_end_ms")] + [snapshot.get("observed_at_ms")]
    if (any(not valid_transition_ref(v) for v in refs) or len(set(refs)) != len(refs)
            or packet.get("independent_reviewed") is not True
            or any(type(v) is not int or v <= 0 for v in times)
            or not times[0] < times[1] <= times[2] < times[3]):
        return {}, receipt("BASELINE", "MARKOV_REVIEW_OR_CHRONOLOGY_INVALID")
    rows = packet.get("rows")
    if (not isinstance(rows, list) or not 1 <= len(rows) <= MAX_ROWS
            or not isinstance(baselines, Mapping) or len(baselines) > 24
            or any(not valid_transition_ref(k) or not _probability(v) for k, v in baselines.items())):
        return {}, receipt("BASELINE", "MARKOV_ROW_BOUND_OR_BASELINE_INVALID")
    index, seen = {}, set()
    for row in rows:
        if not isinstance(row, Mapping):
            return {}, receipt("BASELINE", "MARKOV_ROW_INVALID")
        previous, action = row.get("previous"), row.get("action")
        counts = [row.get(k) for k in ("successes", "failures",
                                      "holdout_successes", "holdout_failures")]
        if (not valid_transition_ref(previous) or not valid_transition_ref(action)
                or any(not _count(v) for v in counts)):
            return {}, receipt("BASELINE", "MARKOV_ROW_INVALID")
        key = (previous, action)
        if key in seen:
            return {}, receipt("BASELINE", "MARKOV_DUPLICATE_ROW")
        seen.add(key)
        s, f, hs, hf = counts
        if action not in baselines or s + f < MIN_TRAIN or hs + hf < MIN_HOLDOUT:
            continue
        # Laplace smoothing prevents certainty from a finite sample. Compare
        # the fitted probability to the *current* baseline on held-out outcomes.
        p = (s + 1) / (s + f + 2)
        base_error = _brier(float(baselines[action]), hs, hf)
        model_error = _brier(p, hs, hf)
        if base_error - model_error < MIN_IMPROVEMENT:
            continue
        index[key] = TransitionEstimate(p, s + f, hs + hf, base_error, model_error)
    return index, receipt("MARKOV_QUALIFIED" if index else "BASELINE",
                          "HOLDOUT_IMPROVEMENT" if index else "NO_QUALIFIED_ROWS",
                          rows_examined=len(rows), rows_qualified=len(index),
                          training_ref=refs[2], holdout_ref=refs[3], reviewer_ref=refs[1])
