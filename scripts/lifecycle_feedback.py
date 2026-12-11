"""Project sanitized lifecycle gaps to existing Atlas/Strangler owners.

No provider, game, storage or dispatch effects; input is not authenticated here.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

ID = re.compile(r"[a-z0-9][a-z0-9._-]{0,79}\Z")
SHA = re.compile(r"[0-9a-f]{40}\Z")
DIGEST = re.compile(r"[0-9a-f]{64}\Z")
PHASES = {"BUILD", "EVALUATION", "IMPLEMENTATION", "LIVE_CERT", "REVIEW", "INTEGRATION", "RECOVERY", "OTHER"}
SIGNALS = {"REPEATED_COMMAND", "RULE_BOUND_JUDGMENT", "REPEATED_REPORT", "RECOVERY", "KNOWN_RECIPE", "NOVEL_WORK", "IDLE_CAPACITY"}
GAPS = {"REPEATED_WORK", "MANUAL_WORKAROUND", "MISSING_CAPABILITY", "REGRESSION", "UNMAPPED_FEATURE", "HOST_PROOF_MISSING", "CI_NOT_RUN", "NO_OPPORTUNITY"}
FIELDS = {"step", "feature", "function", "gap", "signal", "authority", "evidence", "effect", "evidence_digest", "ready_parent", "required_report"}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def matches(pattern, value):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def project(registry, run):
    require(registry.get("schema") == "betterinstincts.feature-atlas.registry/v1", "ATLAS_SCHEMA")
    features = registry.get("features")
    require(isinstance(features, list) and len(features) <= 4096, "ATLAS_BUDGET")
    owners = {}
    for item in features:
        require(matches(ID, item["id"]) and type(item["issue"]) is int and item["issue"] > 0, "ATLAS_OWNER")
        require(isinstance(item["function_ids"], list) and all(matches(ID, f) for f in item["function_ids"]), "ATLAS_FUNCTIONS")
        for function in item["function_ids"]:
            owners.setdefault((item["id"], function), []).append(item["issue"])
    require(set(run) == {"run_id", "source_sha", "phase", "expected_steps", "observations"}, "RUN_FIELDS")
    require(matches(ID, run["run_id"]) and matches(SHA, run["source_sha"]) and run["phase"] in PHASES, "RUN_IDENTITY")
    expected = run["expected_steps"]
    require(isinstance(expected, list) and 0 < len(expected) <= 256 and all(matches(ID, x) for x in expected), "EXPECTED_STEPS")
    require(len(set(expected)) == len(expected), "DUPLICATE_STEP")
    rows = run["observations"]
    require(isinstance(rows, list) and len(rows) <= 512, "OBSERVATION_BUDGET")
    observed, evidence, findings = {}, {}, []
    for row in rows:
        require(isinstance(row, dict) and set(row) == FIELDS, "OBSERVATION_FIELDS")
        step = row["step"]
        require(step in expected and matches(ID, row["feature"]) and matches(ID, row["function"]), "OBSERVATION_SCOPE")
        require(row["gap"] in GAPS and row["signal"] in SIGNALS, "GAP_OR_SIGNAL")
        require(row["authority"] in {"ADMITTED", "HOLD", "DENIED", "UNKNOWN", "OPERATOR_DECISION"}, "AUTHORITY")
        require(row["evidence"] in {"CURRENT", "MISSING", "STALE", "CONFLICT"} and row["effect"] in {"NONE", "RECONCILED", "UNKNOWN"}, "EVIDENCE_OR_EFFECT")
        require(matches(DIGEST, row["evidence_digest"]) and type(row["ready_parent"]) is bool and type(row["required_report"]) is bool, "RECEIPT")
        fingerprint = digest(row)
        if step in observed:
            require(observed[step] == fingerprint, "CONFLICTING_STEP")
            continue
        require(row["evidence_digest"] not in evidence, "REUSED_EVIDENCE")
        observed[step] = fingerprint
        evidence[row["evidence_digest"]] = step
        choices = owners.get((row["feature"], row["function"]), [])
        unique = len(choices) == 1
        if row["authority"] in {"HOLD", "DENIED", "OPERATOR_DECISION"}:
            route = row["authority"]
        elif row["effect"] == "UNKNOWN":
            route = "RECONCILE_EFFECT"
        elif row["authority"] != "ADMITTED" or row["evidence"] != "CURRENT":
            route = "RECOVER_EVIDENCE"
        elif not unique or row["gap"] == "UNMAPPED_FEATURE":
            route = "ATLAS_OWNER_TRIAGE"
        elif row["required_report"]:
            route = "DELIVER_REQUIRED_REPORT"
        elif row["gap"] == "NO_OPPORTUNITY":
            route = "ANNOTATED_NO_OPPORTUNITY"
        elif row["gap"] == "CI_NOT_RUN":
            route = "RECOVER_CI_INFRASTRUCTURE"
        elif row["gap"] == "HOST_PROOF_MISSING":
            route = "NATIVE_CERTIFICATION_REQUIRED"
        else:
            route = "STRANGLER_CLASSIFY"
        owner = 361 if not unique or row["gap"] == "UNMAPPED_FEATURE" else choices[0]
        finding = {"step": step, "owner_issue": owner, "route": route,
                   "gap": row["gap"], "feature": row["feature"], "function": row["function"],
                   "occurrence": digest([run["run_id"], run["source_sha"], fingerprint]),
                   "recurrence_key": digest([row["feature"], row["function"], step, row["gap"]]),
                   "evidence_digest": row["evidence_digest"]}
        # Reporting obligations survive a primary HOLD or evidence-recovery route.
        if row["required_report"]:
            finding["required_report_pending"] = True
        if route == "NATIVE_CERTIFICATION_REQUIRED":
            finding["routing_issue"] = 360
        elif route == "ATLAS_OWNER_TRIAGE":
            finding["routing_issue"] = 361
        elif route == "STRANGLER_CLASSIFY":
            finding["routing_issue"] = 350
        if route == "STRANGLER_CLASSIFY":
            finding["strangler_input"] = {key: row[key] for key in ("authority", "evidence", "effect", "signal", "ready_parent", "required_report")}
        findings.append(finding)
    missing = sorted(set(expected) - set(observed))
    return {"run_id": run["run_id"], "source_sha": run["source_sha"], "phase": run["phase"],
            "expected": len(expected), "annotated": len(observed), "missing": missing,
            "findings": sorted(findings, key=lambda f: f["step"]),
            "status": "CAPTURE_INCOMPLETE" if missing else "CAPTURE_REPORTED",
            "effect_authority": "NONE", "proof_ceiling": "ADVISORY_INPUTS_NOT_AUTHENTICATED"}


def read(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(2 * 1024**2 + 1)
    require(len(raw) <= 2 * 1024**2, "INPUT_BUDGET")
    return json.loads(raw)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", default="contracts/feature-atlas.v1.json")
    parser.add_argument("--run", required=True)
    args = parser.parse_args(argv)
    try:
        result = project(read(args.registry), read(args.run))
        print(json.dumps(result, sort_keys=True))
        return 2 if result["missing"] else 0
    except (ValueError, TypeError, KeyError, AttributeError, OSError):
        print(json.dumps({"status": "BLOCKED_INVALID_OR_MISSING_INPUT", "effect_authority": "NONE"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
