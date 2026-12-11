"""Pure Strangler commons decisions. Never grants authority or performs effects."""
from __future__ import annotations

import argparse
import json
import re
import sys

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/#-]{0,127}\Z")
_DIGEST = re.compile(r"[0-9a-f]{64}\Z")
_METRICS = ("model_tokens_including_fallback", "avoidable_human_gates",
            "repeated_judgments", "elapsed_ms")
_SIGNALS = {"REPEATED_COMMAND", "RULE_BOUND_JUDGMENT", "REPEATED_REPORT",
            "RECOVERY", "IDLE_CAPACITY", "NOVEL_WORK", "KNOWN_RECIPE"}


def _choice(value, allowed, name):
    if not isinstance(value, str) or value not in allowed:
        raise ValueError("INVALID_" + name)
    return value


def _identifier(value):
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise ValueError("INVALID_OPAQUE_ID")
    return value


def _digest(value):
    if not isinstance(value, str) or not _DIGEST.fullmatch(value):
        raise ValueError("INVALID_DIGEST")
    return value


def classify(*, authority, evidence, effect, signal, ready_parent,
             required_report=False):
    """Route work using upstream classifications; never authorize it."""
    _choice(authority, {"ADMITTED", "HOLD", "DENIED", "UNKNOWN",
                       "OPERATOR_DECISION"}, "AUTHORITY")
    _choice(evidence, {"CURRENT", "MISSING", "STALE", "CONFLICT"}, "EVIDENCE")
    _choice(effect, {"NONE", "RECONCILED", "UNKNOWN"}, "EFFECT")
    _choice(signal, _SIGNALS, "SIGNAL")
    if type(ready_parent) is not bool or type(required_report) is not bool:
        raise ValueError("INVALID_BOOLEAN")
    if authority in {"HOLD", "DENIED", "OPERATOR_DECISION"}:
        disposition = authority
    elif effect == "UNKNOWN":
        disposition = "RECONCILE_EFFECT"
    elif authority == "UNKNOWN" or evidence != "CURRENT":
        disposition = "RECOVER_EVIDENCE"
    elif required_report:
        disposition = "DELIVER_REQUIRED_REPORT"
    elif signal == "KNOWN_RECIPE":
        disposition = ("ADVANCE_PARENT_CAPTURE_OPPORTUNITY" if ready_parent
                       else "ROUTE_EXISTING_OWNER")
    elif signal == "NOVEL_WORK":
        disposition = "ADVANCE_PARENT" if ready_parent else "DISCOVER_BOUNDED"
    elif ready_parent:
        disposition = "ADVANCE_PARENT_CAPTURE_OPPORTUNITY"
    else:
        disposition = "GRADUATION_CANDIDATE"
    result = {"disposition": disposition, "effect_authority": "NONE",
              "proof_ceiling": "ADVISORY_UPSTREAM_INPUTS_NOT_AUTHENTICATED"}
    if required_report:
        # Preserve a reporting obligation independently of the primary effect gate.
        result["required_report_pending"] = True
    return result


def _trial(row):
    if not isinstance(row, dict) or set(row) != {
        "output_digest", "protected_outcomes_equal", "evidence_ref", "metrics"
    }:
        raise ValueError("INVALID_TRIAL")
    _digest(row["output_digest"])
    _identifier(row["evidence_ref"])
    if type(row["protected_outcomes_equal"]) is not bool:
        raise ValueError("INVALID_PROTECTED_OUTCOMES")
    metrics = row["metrics"]
    if not isinstance(metrics, dict) or set(metrics) != set(_METRICS):
        raise ValueError("INVALID_METRICS")
    for val in metrics.values():
        if val is not None and (type(val) is not int or val < 0):
            raise ValueError("INVALID_METRIC")
    return row


def compare(*, recipe_digest, candidate_digest, cases):
    """Compare matched normal and recovery cases; no cutover authority."""
    _digest(recipe_digest)
    _digest(candidate_digest)
    if not isinstance(cases, list) or not 2 <= len(cases) <= 64:
        raise ValueError("INVALID_CASE_COUNT")
    seen_ids, seen_refs, kinds = set(), set(), set()
    regression, unknown, improved = False, False, False
    for case in cases:
        if not isinstance(case, dict) or set(case) != {
            "case_id", "kind", "recipe_digest", "candidate_digest",
            "baseline", "candidate"
        }:
            raise ValueError("INVALID_CASE")
        case_id = _identifier(case["case_id"])
        if case_id in seen_ids:
            raise ValueError("DUPLICATE_CASE")
        seen_ids.add(case_id)
        kinds.add(_choice(case["kind"], {"NORMAL", "RECOVERY"}, "CASE_KIND"))
        if (case["recipe_digest"] != recipe_digest
                or case["candidate_digest"] != candidate_digest):
            raise ValueError("RECIPE_OR_CANDIDATE_DRIFT")
        before, after = _trial(case["baseline"]), _trial(case["candidate"])
        for row in (before, after):
            ref = row["evidence_ref"]
            if ref in seen_refs:
                raise ValueError("REUSED_EVIDENCE")
            seen_refs.add(ref)
        if (before["output_digest"] != after["output_digest"]
                or not before["protected_outcomes_equal"]
                or not after["protected_outcomes_equal"]):
            regression = True
        for name in _METRICS:
            a, b = before["metrics"][name], after["metrics"][name]
            if a is None or b is None:
                unknown = True
            elif b > a:
                regression = True
            elif b < a:
                improved = True
    if kinds != {"NORMAL", "RECOVERY"}:
        raise ValueError("NORMAL_AND_RECOVERY_REQUIRED")
    result = ("REGRESSION" if regression else "UNKNOWN" if unknown else
              "ADVISORY_QUALIFIED" if improved else "EQUIVALENT")
    return {"disposition": result, "case_count": len(cases),
            "effect_authority": "NONE", "cutover_authority": "NONE",
            "proof_ceiling": "SUPPLIED_TRIALS_NOT_INDEPENDENTLY_AUTHENTICATED"}


def coverage(*, parent_id, expected_steps, annotations):
    """Validate capture coverage, not completion or truth of the source evidence."""
    _identifier(parent_id)
    if not isinstance(expected_steps, list) or not 1 <= len(expected_steps) <= 256:
        raise ValueError("INVALID_EXPECTED_STEPS")
    expected = {_identifier(step) for step in expected_steps}
    if len(expected) != len(expected_steps):
        raise ValueError("DUPLICATE_EXPECTED_STEP")
    if not isinstance(annotations, list) or len(annotations) > len(expected):
        raise ValueError("INVALID_ANNOTATIONS")
    found, refs = set(), set()
    for row in annotations:
        if not isinstance(row, dict) or set(row) != {
            "parent_id", "step_id", "kind", "evidence_ref"
        }:
            raise ValueError("INVALID_ANNOTATION")
        step, ref = _identifier(row["step_id"]), _identifier(row["evidence_ref"])
        _choice(row["kind"], {"OBSERVED", "NO_OPPORTUNITY"}, "ANNOTATION")
        if row["parent_id"] != parent_id or step not in expected:
            raise ValueError("FOREIGN_ANNOTATION")
        if step in found or ref in refs:
            raise ValueError("DUPLICATE_ANNOTATION")
        found.add(step)
        refs.add(ref)
    missing = sorted(expected - found)
    return {"disposition": "CAPTURE_INCOMPLETE" if missing else "CAPTURE_RECORDED",
            "annotated": len(found), "expected": len(expected), "missing": missing,
            "effect_authority": "NONE",
            "proof_ceiling": "COVERAGE_ONLY_NOT_SPRINT_COMPLETE_OR_EVIDENCE_AUTHENTICATION"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("classify", "compare", "coverage"))
    args = parser.parse_args(argv)
    try:
        payload = json.load(sys.stdin)
        if not isinstance(payload, dict):
            raise ValueError("INVALID_PAYLOAD")
        result = {"classify": classify, "compare": compare,
                  "coverage": coverage}[args.operation](**payload)
        print(json.dumps(result, sort_keys=True))
        return 2 if result["disposition"] == "CAPTURE_INCOMPLETE" else 0
    except (ValueError, TypeError, KeyError):
        print(json.dumps({"disposition": "INVALID_INPUT", "effect_authority": "NONE"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
