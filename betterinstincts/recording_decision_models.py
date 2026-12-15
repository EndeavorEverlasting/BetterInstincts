"""Deterministic moment, whole-sequence and observed-path decisions (#430).

Consumes the existing reviewed recording-training packet and the SAME
source-bound annotation sidecar. Never decodes video, records inputs, patches
EA data, chooses an actuator, or claims counterfactual/causal optimization.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping
from hashlib import sha256
from statistics import median
from typing import Callable

from betterinstincts.recording_training_bridge import (
    ANNOTATION_SCHEMA, DIGEST, MAX_EPISODES, PACKET_SCHEMA,
    RecordingBridgeError, _id, _sha, render_advisory_policy, terminal_gate,
)

SCHEMA = "betterinstincts.recording-decision-report/v1"
MAX_TRIALS = 64
MAX_STEPS_PER_TRIAL = 32
MAX_PATHS = 64
LONG_STEP_MS = 5000
MIN_TRAIN_TRIALS = 2
MIN_HOLDOUT_TRIALS = 1
STEPS = frozenset({"SUCCESS", "FAILED", "BLOCKED"})
GOALS = frozenset({"IN_PROGRESS", "MET", "NOT_MET", "UNKNOWN"})
RISK = frozenset({0, 1, 2, 3})


class RecordingDecisionError(ValueError):
    """Untrustworthy source, attempt membership or counterfactual comparison."""


def _token(value: object, field: str) -> str:
    try:
        return _id(value, field)
    except RecordingBridgeError as exc:
        raise RecordingDecisionError(str(exc)) from exc


def _integer(value: object, low: int, high: int, field: str) -> int:
    if type(value) is not int or not low <= value <= high:
        raise RecordingDecisionError("INVALID_" + field.upper())
    return value


def _verified_packet(packet: Mapping, sidecar: Mapping) -> tuple[dict, dict, dict, dict]:
    """Rejoin EXACT accepted/heldout episode details without trusting a re-label.

    The base bridge authenticates neither reviewer nor provider; it validates
    source and annotation structure. This layer rejects tampered membership.
    """
    if not isinstance(packet, Mapping) or packet.get("schema") != PACKET_SCHEMA:
        raise RecordingDecisionError("RECORDING_PACKET_REQUIRED")
    if packet.get("execute_allowed") is not False or packet.get("control_permit") is not None:
        raise RecordingDecisionError("RECORDING_PACKET_MAY_EXECUTE")
    try:
        render_advisory_policy(packet)  # existing packet hash/advisory authority guard
    except (RecordingBridgeError, KeyError, TypeError, ValueError) as exc:
        raise RecordingDecisionError("RECORDING_PACKET_DIGEST_INVALID") from exc
    if (not isinstance(sidecar, Mapping) or sidecar.get("schema") != ANNOTATION_SCHEMA
            or sidecar.get("recording_sha256") != packet.get("recording_sha256")):
        raise RecordingDecisionError("ANNOTATION_SOURCE_MISMATCH")
    rows = sidecar.get("episodes")
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_EPISODES:
        raise RecordingDecisionError("ANNOTATION_EPISODES_INVALID")
    original: dict[str, dict] = {}
    previous_end = -1
    refs: set[str] = set()
    for raw in rows:
        if not isinstance(raw, dict):
            raise RecordingDecisionError("ANNOTATION_ROW_INVALID")
        eid = _token(raw.get("id"), "episode_id")
        if eid in original:
            raise RecordingDecisionError("DUPLICATE_EPISODE")
        start = _integer(raw.get("start_ms"), 0, 86_400_000, "start_ms")
        end = _integer(raw.get("end_ms"), 1, 86_400_000, "end_ms")
        if not previous_end <= start < end:
            raise RecordingDecisionError("ANNOTATION_CHRONOLOGY")
        previous_end = end
        before = _token(raw.get("before_ref"), "before_ref")
        after = _token(raw.get("after_ref"), "after_ref")
        if before == after or before in refs or after in refs:
            raise RecordingDecisionError("REPLAYED_FRAME_EVIDENCE")
        refs.update((before, after))
        original[eid] = raw
    accepted: dict[str, tuple[str, dict]] = {}
    all_trial_splits: dict[str, str] = {}
    for split in ("train", "holdout"):
        entries = packet.get(split)
        if not isinstance(entries, list):
            raise RecordingDecisionError("PACKET_PARTITION_INVALID")
        for item in entries:
            if not isinstance(item, dict):
                raise RecordingDecisionError("PACKET_EPISODE_INVALID")
            eid = _token(item.get("id"), "episode_id")
            if eid in accepted or eid not in original:
                raise RecordingDecisionError("PACKET_MEMBERSHIP_INVALID")
            source = original[eid]
            for field in ("id", "start_ms", "end_ms", "scene", "event",
                          "outcome", "review_ref", "before_ref", "after_ref", "trial_id"):
                if item.get(field) != source.get(field):
                    raise RecordingDecisionError("PACKET_EPISODE_SOURCE_DRIFT")
            if source.get("reviewed") is not True or source.get("player_interrupted") is not False:
                raise RecordingDecisionError("UNREVIEWED_EPISODE_PROMOTED")
            trial_id = _token(item.get("trial_id"), "trial_id")
            bucket = int(sha256((packet["recording_sha256"] + ":trial:" + trial_id)
                                .encode("ascii")).hexdigest(), 16) % 5
            if split != ("holdout" if bucket == 0 else "train"):
                raise RecordingDecisionError("TRIAL_PARTITION_ASSIGNMENT_INVALID")
            old_split = all_trial_splits.setdefault(trial_id, split)
            if old_split != split:
                raise RecordingDecisionError("TRIAL_HOLDOUT_LEAKAGE")
            accepted[eid] = split, source
    excluded = packet.get("excluded")
    if not isinstance(excluded, list) or any(
        not isinstance(row, dict) or row.get("id") not in original
        or row["id"] in accepted for row in excluded
    ):
        raise RecordingDecisionError("EXCLUDED_MEMBERSHIP_INVALID")
    if set(accepted) | {r["id"] for r in excluded} != set(original):
        raise RecordingDecisionError("UNACCOUNTED_ANNOTATION")
    if len({r["id"] for r in excluded}) != len(excluded):
        raise RecordingDecisionError("DUPLICATE_EXCLUSION")
    blocked_trials = {row.get("trial_id") for row in original.values()
                      if row.get("reviewed") is not True or row.get("player_interrupted") is not False}
    for item in excluded:
        row = original[item["id"]]
        if (row.get("reviewed") is True and row.get("player_interrupted") is False
                and row.get("trial_id") not in blocked_trials):
            raise RecordingDecisionError("UNJUSTIFIED_TRIAL_EXCLUSION")
    if any(row.get("trial_id") in blocked_trials for _, row in accepted.values()):
        raise RecordingDecisionError("PARTIALLY_EXCLUDED_TRIAL")
    if len(accepted) != sum(len(packet[split]) for split in ("train", "holdout")):
        raise RecordingDecisionError("DUPLICATE_ACCEPTED_EPISODE")
    return original, accepted, all_trial_splits, {r["id"]: r["reason"] for r in excluded}


def _decision(raw: Mapping) -> dict:
    d = raw.get("decision")
    if not isinstance(d, Mapping):
        raise RecordingDecisionError("DECISION_ANNOTATION_REQUIRED")
    result = {
        "goal_id": _token(d.get("goal_id"), "goal_id"),
        "context_id": _token(d.get("context_id"), "context_id"),
        "route_id": _token(d.get("route_id"), "route_id"),
        "start_state": _token(d.get("start_state"), "start_state"),
        "step_status": d.get("step_status"),
        "goal_status": d.get("goal_status"),
        "player_directed": d.get("player_directed"),
        "risk_units": _integer(d.get("risk_units"), 0, 3, "risk_units"),
        "resource_cost_units": _integer(d.get("resource_cost_units"), 0, 100_000, "resource_cost_units"),
    }
    if result["step_status"] not in STEPS or result["goal_status"] not in GOALS:
        raise RecordingDecisionError("STEP_OR_GOAL_STATUS_INVALID")
    if type(result["player_directed"]) is not bool:
        raise RecordingDecisionError("PLAYER_DIRECTION_UNKNOWN")
    final_ref = d.get("goal_evidence_ref")
    if final_ref is not None:
        result["goal_evidence_ref"] = _token(final_ref, "goal_evidence_ref")
    return result


def _assemble_trials(accepted: dict[str, tuple[str, dict]]) -> list[dict]:
    grouped: dict[str, list[tuple[str, dict, dict]]] = defaultdict(list)
    closed: set[str] = set()
    previous_trial = None
    for eid, (split, row) in sorted(accepted.items(), key=lambda p: p[1][1]["start_ms"]):
        trial_id = _token(row.get("trial_id"), "trial_id")
        if trial_id != previous_trial:
            if trial_id in closed:
                raise RecordingDecisionError("INTERLEAVED_TRIALS")
            if previous_trial is not None:
                closed.add(previous_trial)
            previous_trial = trial_id
        grouped[trial_id].append((split, row, _decision(row)))
    if len(grouped) > MAX_TRIALS:
        raise RecordingDecisionError("TOO_MANY_TRIALS")
    result = []
    for tid, episodes in grouped.items():
        if len(episodes) > MAX_STEPS_PER_TRIAL:
            raise RecordingDecisionError("TRIAL_STEP_BOUND")
        first = episodes[0][2]
        context = tuple(first[k] for k in ("goal_id", "context_id", "route_id", "start_state"))
        directions = []
        actions = []
        events = []
        for i, (split, row, d) in enumerate(episodes):
            if split != episodes[0][0] or tuple(d[k] for k in (
                    "goal_id", "context_id", "route_id", "start_state")) != context:
                raise RecordingDecisionError("TRIAL_CONTEXT_DRIFT")
            if i < len(episodes) - 1 and (d["goal_status"] != "IN_PROGRESS"
                                          or d.get("goal_evidence_ref") is not None):
                raise RecordingDecisionError("PREMATURE_GOAL_OUTCOME")
            directions.append(d["player_directed"])
            actions.append(_token(row.get("event"), "event"))
            events.append((row, d))
        final_row, final = events[-1]
        outcome = final["goal_status"]
        if outcome == "IN_PROGRESS":
            outcome = "UNKNOWN"
        if outcome in {"MET", "NOT_MET"} and final.get("goal_evidence_ref") != final_row["after_ref"]:
            raise RecordingDecisionError("FINAL_GOAL_EVIDENCE_MISMATCH")
        if outcome == "UNKNOWN" and final.get("goal_evidence_ref") is not None:
            raise RecordingDecisionError("UNKNOWN_GOAL_WITH_EVIDENCE")
        duration = events[-1][0]["end_ms"] - events[0][0]["start_ms"]
        active = sum(r["end_ms"] - r["start_ms"] for r, _ in events)
        failures = sum(d["step_status"] != "SUCCESS" for _, d in events)
        retries = sum(
            events[i][0]["event"] == events[i - 1][0]["event"]
            and events[i - 1][1]["step_status"] in {"FAILED", "BLOCKED"}
            for i in range(1, len(events))
        )
        risks = max(d["risk_units"] for _, d in events)
        result.append({
            "trial_id": tid, "split": episodes[0][0],
            "goal_id": first["goal_id"], "context_id": first["context_id"],
            "route_id": first["route_id"], "start_state": first["start_state"],
            "action_path": actions, "start_ms": events[0][0]["start_ms"],
            "end_ms": events[-1][0]["end_ms"], "duration_ms": duration,
            "active_ms": active, "unobserved_gap_ms": duration - active,
            "action_count": len(events), "failed_steps": failures,
            "retries": retries, "max_risk_units": risks,
            "resource_cost_units": sum(d["resource_cost_units"] for _, d in events),
            "goal_status": outcome, "goal_evidence_ref": final.get("goal_evidence_ref"),
            "contains_player_direction": any(directions),
            "eligible_for_path_comparison": outcome in {"MET", "NOT_MET"}
                and not any(directions) and risks < 3,
        })
    return result


def _moment_windows(original: dict, accepted: dict, excluded: dict) -> list[dict]:
    moments = []
    # Learning baselines are based on TRAINING only; never use holdout times
    # to move a threshold or influence path selection.
    training_durations: dict[str, list[int]] = defaultdict(list)
    for split, row in accepted.values():
        if split == "train":
            training_durations[row["event"]].append(row["end_ms"] - row["start_ms"])
    previous = None
    previous2 = None
    for row in original.values():
        eid = row["id"]
        flags = []
        if eid not in accepted:
            flags.append("PLAYER_INTERRUPTION" if row.get("player_interrupted") is not False
                         else "REVIEW_REQUIRED")
        else:
            d = _decision(row)
            elapsed = row["end_ms"] - row["start_ms"]
            samples = training_durations.get(row["event"], [])
            baseline = median(samples) if samples else 0
            if (elapsed >= LONG_STEP_MS
                    or (len(samples) >= 3 and elapsed >= max(1000, 2 * baseline))):
                flags.append("LONG_ACTION_WINDOW")
            if d["step_status"] != "SUCCESS":
                flags.append("BLOCKED_OR_FAILED_ACTION")
            if previous is not None and row.get("trial_id") != previous.get("trial_id"):
                previous = previous2 = None
            if previous is not None:
                if row["scene"] != previous["scene"]:
                    flags.append("SCENE_TRANSITION")
                if row["event"] == previous["event"]:
                    flags.append("REPEATED_ACTION")
                    if _decision(previous)["step_status"] in {"FAILED", "BLOCKED"}:
                        flags.append("RETRY_AFTER_FAILURE")
            if (previous2 is not None and previous is not None
                    and row["event"] == previous2["event"]
                    and row["event"] != previous["event"]):
                flags.append("POSSIBLE_BACKTRACK")
            if d["goal_status"] == "MET":
                flags.append("GOAL_CONFIRMED_IN_ANNOTATION")
            elif d["goal_status"] == "NOT_MET":
                flags.append("GOAL_FAILED_IN_ANNOTATION")
            if d["player_directed"]:
                flags.append("PLAYER_DIRECTION_PROTECTED")
        if flags:
            moments.append({
                "episode_id": eid, "trial_id": row.get("trial_id"),
                "start_ms": row["start_ms"], "end_ms": row["end_ms"],
                "before_ref": row["before_ref"] if eid in accepted else None,
                "after_ref": row["after_ref"] if eid in accepted else None,
                "signals": sorted(set(flags)),
                "review_state": "REVIEWED_CLAIM" if eid in accepted else "EXCLUDED",
            })
        if eid not in accepted:
            previous = previous2 = None
        else:
            previous2, previous = previous, row
    return moments


def _averages(trials: list[dict]) -> dict:
    """Train-only metrics, with medians for elapsed time and action count."""
    return {
        "trials": len(trials), "met": sum(t["goal_status"] == "MET" for t in trials),
        "success_fraction": round(sum(t["goal_status"] == "MET" for t in trials) / len(trials), 6),
        "median_duration_ms": float(median(t["duration_ms"] for t in trials)),
        "median_actions": float(median(t["action_count"] for t in trials)),
        "mean_retries": round(sum(t["retries"] for t in trials) / len(trials), 6),
        "mean_resource_cost": round(sum(t["resource_cost_units"] for t in trials) / len(trials), 6),
        "max_risk_units": max(t["max_risk_units"] for t in trials),
    }


def _dominates(a: dict, b: dict) -> bool:
    maximize = a["success_fraction"] >= b["success_fraction"]
    dimensions = ("median_duration_ms", "median_actions", "mean_retries",
                  "mean_resource_cost", "max_risk_units")
    costs = all(a[k] <= b[k] for k in dimensions)
    strict = a["success_fraction"] > b["success_fraction"] or any(
        a[k] < b[k] for k in dimensions
    )
    return maximize and costs and strict


def _observed_paths(trials: list[dict]) -> list[dict]:
    grouped: dict[tuple, dict[str, list[dict]]] = defaultdict(lambda: {"train": [], "holdout": []})
    for t in trials:
        if not t["eligible_for_path_comparison"]:
            continue
        # No stitched path: all actions from a real, reviewed *whole* trial.
        key = (t["goal_id"], t["context_id"], t["start_state"],
               t["route_id"], tuple(t["action_path"]))
        grouped[key][t["split"]].append(t)
    if len(grouped) > MAX_PATHS:
        raise RecordingDecisionError("TOO_MANY_OBSERVED_PATHS")
    rows = []
    for key in sorted(grouped):
        tr = grouped[key]["train"]
        ho = grouped[key]["holdout"]
        # Do not expose a novel holdout-only path as a selectable candidate.
        # This prevents holdout route discovery from becoming model selection.
        if not tr:
            continue
        metrics = _averages(tr)
        holdout_metrics = _averages(ho) if ho else None
        rows.append({
            "goal_id": key[0], "context_id": key[1], "start_state": key[2],
            "route_id": key[3], "observed_action_path": list(key[4]),
            "training": metrics, "holdout_evaluation": holdout_metrics,
            "train_trial_ids": [t["trial_id"] for t in tr],
            "holdout_trial_ids": [t["trial_id"] for t in ho],
            "status": "UNQUALIFIED_SPARSE_OR_HELDOUT" if len(tr) < MIN_TRAIN_TRIALS
                      else "OBSERVED_PATH_CANDIDATE",
            "dominated_by": [],
            "not_causal": True,
        })
    for row in rows:
        if row["status"] != "OBSERVED_PATH_CANDIDATE":
            continue
        scope = (row["goal_id"], row["context_id"], row["start_state"])
        for other in rows:
            if other is row or other["status"] == "UNQUALIFIED_SPARSE_OR_HELDOUT":
                continue
            if (other["goal_id"], other["context_id"], other["start_state"]) != scope:
                continue
            if _dominates(other["training"], row["training"]):
                row["dominated_by"].append(other["route_id"])
        if row["dominated_by"]:
            row["status"] = "TRAINING_PARETO_DOMINATED"
        elif row["holdout_evaluation"] is None or row["holdout_evaluation"]["trials"] < MIN_HOLDOUT_TRIALS:
            row["status"] = "PARETO_CANDIDATE_HOLDOUT_REQUIRED"
        else:
            row["status"] = "PARETO_CANDIDATE_HOLDOUT_MEASURED"
    return rows


def analyze_decision_sequences(packet: Mapping, sidecar: Mapping) -> dict:
    """Produce three source-bound advisory models. No counterfactual effects.

    Training selects Pareto paths. Holdout is reported independently and is
    never used to alter the train ranking or generate a new action path.
    """
    original, accepted, splits, excluded = _verified_packet(packet, sidecar)
    trials = _assemble_trials(accepted)
    paths = _observed_paths(trials)
    moments = _moment_windows(original, accepted, excluded)
    report = {
        "schema": SCHEMA, "recording_sha256": packet["recording_sha256"],
        "packet_sha256": packet["packet_sha256"],
        "reviewed_annotation_sha256": _sha(sidecar),
        "platform": packet["platform"], "exact_game_build": packet["exact_game_build"],
        "moment_model": {"signals": moments, "count": len(moments)},
        "sequence_model": {
            "trials": trials,
            "reviewed_trial_count": len(trials),
            "excluded_episode_count": len(excluded),
            "train_trial_count": sum(t["split"] == "train" for t in trials),
            "holdout_trial_count": sum(t["split"] == "holdout" for t in trials),
        },
        "path_model": {
            "observed_paths": paths,
            "frontier": [p["route_id"] for p in paths
                         if p["status"].startswith("PARETO_CANDIDATE")],
            "selection_basis": "TRAIN_ONLY_MATCHED_GOAL_CONTEXT_START",
            "counterfactual_search_allowed": False,
            "causal_optimality_proven": False,
        },
        "execute_allowed": False, "control_permit": None,
        "proof_ceiling": "REVIEWED_SIDECAR_ADVISORY_ONLY_NO_FRAME_OR_PROVIDER_OR_GAMEPLAY_CERT",
    }
    report["report_sha256"] = _sha(report)
    return report


def decision_terminal_gate(packet: Mapping, report: Mapping, claimed: Mapping,
                           provider_reader: Callable[[str], Mapping] | None,
                           *, source_commit: str) -> dict:
    """Compose existing provider-backed gate; add exact decision-report proof.

    No self-asserted report can raise gameplay or host authority. The returned
    PASS, if any, certifies only a read-only provider-staged decision report.
    """
    hold = lambda reason: {"state": "HOLD", "reason": reason, "gameplay_certified": False}
    if not isinstance(packet, Mapping) or not isinstance(report, Mapping) or report.get("schema") != SCHEMA:
        return hold("DECISION_REPORT_INVALID")
    copy = dict(report)
    digest = copy.pop("report_sha256", None)
    if digest != _sha(copy) or report.get("packet_sha256") != packet.get("packet_sha256"):
        return hold("DECISION_REPORT_TAMPERED")
    if any(report.get(field) != packet.get(field) for field in (
            "recording_sha256", "platform", "exact_game_build")):
        return hold("DECISION_SCOPE_MISMATCH")
    if not isinstance(claimed, Mapping) or claimed.get("decision_report_sha256") != digest:
        return hold("CLAIM_DECISION_REPORT_MISMATCH")
    captured: dict = {}
    def verified_reader(receipt_id: str) -> Mapping:
        observed = provider_reader(receipt_id)
        if isinstance(observed, Mapping):
            captured.update(observed)
        return observed
    upstream = terminal_gate(packet, claimed, verified_reader if callable(provider_reader)
                             else None, source_commit=source_commit)
    if upstream["state"] != "PASS_PROVIDER_RECORDING_PIPELINE_ONLY":
        return upstream
    if captured.get("decision_report_sha256") != digest:
        return hold("PROVIDER_DECISION_REPORT_MISMATCH")
    return {
        "state": "PASS_PROVIDER_DECISION_REPORT_ONLY",
        "report_sha256": digest, "receipt_id": upstream["receipt_id"],
        "source_commit": source_commit, "platform": report["platform"],
        "gameplay_certified": False, "control_permit": None,
        "proof_ceiling": "PROVIDER_READONLY_DECISION_REPORT_ONLY_NOT_MODEL_CAUSALITY_OR_GAMEPLAY",
    }


def coalesce_decision_reports(reports: list[Mapping]) -> dict:
    """Combine explicit, independently sourced reviewed trials for analysis.

    A source SHA may appear only once; a single platform+exact-game-build
    cohort is required. This is offline report coalescence, not provider
    authentication, native playback or cross-device UI equivalence.
    """
    if not isinstance(reports, list) or not 1 <= len(reports) <= 16:
        raise RecordingDecisionError("REPORT_BATCH_BOUND")
    unique = set()
    source_rows = []
    trials = []
    notable_moments = []
    moment_counts: Counter[str] = Counter()
    platform, game_build = None, None
    for report in reports:
        if not isinstance(report, Mapping) or report.get("schema") != SCHEMA:
            raise RecordingDecisionError("BATCH_REPORT_SCHEMA_INVALID")
        clone = dict(report)
        digest = clone.pop("report_sha256", None)
        if (not isinstance(digest, str) or DIGEST.fullmatch(digest) is None
                or digest != _sha(clone)
                or report.get("execute_allowed") is not False
                or report.get("control_permit") is not None):
            raise RecordingDecisionError("BATCH_REPORT_DIGEST_OR_AUTHORITY_INVALID")
        recording = report.get("recording_sha256")
        if not isinstance(recording, str) or DIGEST.fullmatch(recording) is None:
            raise RecordingDecisionError("BATCH_SOURCE_SHA_INVALID")
        if recording in unique:
            raise RecordingDecisionError("DUPLICATE_SOURCE_RECORDING")
        unique.add(recording)
        if platform is None:
            platform, game_build = report.get("platform"), report.get("exact_game_build")
            _token(platform, "platform")
            _token(game_build, "exact_game_build")
        if report.get("platform") != platform or report.get("exact_game_build") != game_build:
            raise RecordingDecisionError("BATCH_PLATFORM_OR_BUILD_MISMATCH")
        moments = report.get("moment_model")
        if not isinstance(moments, Mapping) or not isinstance(moments.get("signals"), list):
            raise RecordingDecisionError("BATCH_MOMENTS_INVALID")
        if len(moments["signals"]) > MAX_EPISODES:
            raise RecordingDecisionError("BATCH_MOMENT_BOUND")
        for window in moments["signals"]:
            if not isinstance(window, Mapping):
                raise RecordingDecisionError("BATCH_MOMENT_INVALID")
            start = _integer(window.get("start_ms"), 0, 86_400_000, "start_ms")
            end = _integer(window.get("end_ms"), 1, 86_400_000, "end_ms")
            signals = window.get("signals")
            if not start < end or not isinstance(signals, list) or not 1 <= len(signals) <= 12:
                raise RecordingDecisionError("BATCH_MOMENT_WINDOW_INVALID")
            if any(not isinstance(flag, str) or not flag.isupper()
                   or not flag.replace("_", "").isalpha() or len(flag) > 64 for flag in signals):
                raise RecordingDecisionError("BATCH_MOMENT_FLAG_INVALID")
            notable_moments.append({
                "recording_sha256": recording, "start_ms": start, "end_ms": end,
                "signals": sorted(set(signals)),
            })
            moment_counts.update(set(signals))
        sequence = report.get("sequence_model")
        if not isinstance(sequence, Mapping) or not isinstance(sequence.get("trials"), list):
            raise RecordingDecisionError("BATCH_TRIALS_INVALID")
        if len(sequence["trials"]) > MAX_TRIALS:
            raise RecordingDecisionError("BATCH_TRIAL_BOUND")
        source_trial_ids: set[str] = set()
        for raw in sequence["trials"]:
            if not isinstance(raw, Mapping):
                raise RecordingDecisionError("BATCH_TRIAL_INVALID")
            tid = _token(raw.get("trial_id"), "trial_id")
            if tid in source_trial_ids:
                raise RecordingDecisionError("BATCH_DUPLICATE_TRIAL_ID")
            source_trial_ids.add(tid)
            split = raw.get("split")
            if split not in {"train", "holdout"}:
                raise RecordingDecisionError("BATCH_TRIAL_SPLIT_INVALID")
            bucket = int(sha256((recording + ":trial:" + tid)
                                .encode("ascii")).hexdigest(), 16) % 5
            if split != ("holdout" if bucket == 0 else "train"):
                raise RecordingDecisionError("BATCH_TRIAL_SPLIT_FORGED")
            path = raw.get("action_path")
            if not isinstance(path, list) or not 1 <= len(path) <= MAX_STEPS_PER_TRIAL:
                raise RecordingDecisionError("BATCH_ACTION_PATH_INVALID")
            for event in path:
                _token(event, "event")
            for field in ("goal_id", "context_id", "route_id", "start_state"):
                _token(raw.get(field), field)
            if raw.get("goal_status") not in {"MET", "NOT_MET", "UNKNOWN"}:
                raise RecordingDecisionError("BATCH_GOAL_INVALID")
            for field, maximum in (
                ("duration_ms", 86_400_000), ("action_count", MAX_STEPS_PER_TRIAL),
                ("retries", MAX_STEPS_PER_TRIAL), ("resource_cost_units", 3_200_000),
                ("max_risk_units", 3),
            ):
                _integer(raw.get(field), 0, maximum, field)
            if raw.get("action_count") != len(path):
                raise RecordingDecisionError("BATCH_ACTION_COUNT_DRIFT")
            if (type(raw.get("eligible_for_path_comparison")) is not bool
                    or type(raw.get("contains_player_direction")) is not bool):
                raise RecordingDecisionError("BATCH_PLAYER_PROOF_INVALID")
            admissible = (raw["goal_status"] in {"MET", "NOT_MET"}
                          and not raw["contains_player_direction"] and raw["max_risk_units"] < 3)
            if raw["eligible_for_path_comparison"] != admissible:
                raise RecordingDecisionError("BATCH_EFFECT_AUTHORITY_DRIFT")
            # Copy only fields understood by canonical path comparison;
            # namespacing prevents duplicate trial IDs across distinct clips.
            trials.append({
                "trial_id": recording + ":" + tid, "split": split,
                "goal_id": raw["goal_id"], "context_id": raw["context_id"],
                "route_id": raw["route_id"], "start_state": raw["start_state"],
                "action_path": list(path),
                "goal_status": raw["goal_status"],
                "eligible_for_path_comparison": admissible,
                "duration_ms": raw["duration_ms"], "action_count": raw["action_count"],
                "retries": raw["retries"], "resource_cost_units": raw["resource_cost_units"],
                "max_risk_units": raw["max_risk_units"],
            })
        source_rows.append({
            "recording_sha256": recording, "report_sha256": digest,
            "packet_sha256": report["packet_sha256"],
            "trial_count": len(sequence["trials"]),
        })
    if len(trials) > 16 * MAX_TRIALS:
        raise RecordingDecisionError("BATCH_TOTAL_TRIAL_BOUND")
    trials.sort(key=lambda row: row["trial_id"])
    paths = _observed_paths(trials)
    outcome = {
        "schema": "betterinstincts.recording-decision-batch/v1",
        "platform": platform, "exact_game_build": game_build,
        "sources": sorted(source_rows, key=lambda x: x["recording_sha256"]),
        "trial_count": len(trials),
        "notable_moments": sorted(notable_moments, key=lambda w: (
            w["recording_sha256"], w["start_ms"], w["end_ms"])),
        "moment_counts": dict(sorted(moment_counts.items())),
        "observed_paths": paths,
        "pareto_frontier": [p["route_id"] for p in paths
                            if p["status"].startswith("PARETO_CANDIDATE")],
        "selection_basis": "TRAIN_ONLY_MATCHED_GOAL_CONTEXT_START",
        "all_sources_require_independent_provider_readback": True,
        "causal_optimality_proven": False,
        "execute_allowed": False, "control_permit": None,
        "proof_ceiling": "MULTI_RECORDING_OFFLINE_ADVISORY_NO_ORIGINAL_PROVIDER_OR_GAMEPLAY_PROOF",
    }
    outcome["batch_sha256"] = _sha(outcome)
    return outcome
