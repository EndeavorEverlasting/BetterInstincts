"""Pure, read-only BetterInstincts feature/host evidence and merge qualification."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import re

VERSION = "1.0.0"
SHA = re.compile(r"[0-9a-f]{40}\Z")
DIGEST = re.compile(r"[0-9a-f]{64}\Z")
ID = re.compile(r"[a-z0-9][a-z0-9._-]{0,79}\Z")
BUILD = re.compile(r"[0-9]+(?:\.[0-9]+){3}\Z")
REF = re.compile(r"(?:local:sha256:[0-9a-f]{64}|https://github\.com/EndeavorEverlasting/BetterInstincts/(?:issues|pull|commit)/[0-9a-f]+)\Z")
ROUTES = {"FUNCTIONAL_TEST", "USER_OPERABILITY", "LIFECYCLE_PROOF"}
STAGES = {"NATIVE_TESTED", "INSTALLED", "LIVE_CERTIFIED", "BLOCKED", "FAILED"}
APPLICABILITY = {"APPLICABLE", "NOT_APPLICABLE", "UNKNOWN"}
PROTECTED_PREFIXES = (".github/", ".cursor/", ".agents/", "contracts/", "scripts/", "docs/AGENT_", "docs/DOCTRINE", "docs/ONTOLOGY", "docs/LIVE_CERT", "docs/VALIDATION", "docs/FEATURE_ATLAS", "betterinstincts/feature_atlas.py", "tests/test_feature_atlas.py", "AGENTS.md", "native_mod/", "tuning/", "compatibility/")
ROUTINE_PREFIXES = ("betterinstincts/", "tests/", "docs/")
# Existing policy/effect owners cannot be classified as routine solely by provider metadata.
PROTECTED_PRODUCT_OWNERS = frozenset({
    "effect_authority", "player_presence", "control_handoff", "live_host_ops",
    "lot_boundary", "agent_control_runner", "control_discovery", "host_listener",
    "workflow_interop", "scene_intelligence", "save_safety", "operator_boundary",
    "peripheral_boundary", "native_gameplay_authority", "cooperative_screen_queue",
    "save_policy", "build_library_checkpoint", "screen_admit",
    "queue_supervision", "purchase_dialog", "installed_player_runtime",
    "installation_profiles", "host_automate", "build_integrity", "room_census",
    "compatibility", "modlab",
})


def matches(pattern, value):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def fingerprint(row):
    """Bind a trust decision to the entire canonical record, not a reusable URL."""
    return hashlib.sha256(json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode()).hexdigest()


def trusted(row, verified):
    return isinstance(row, dict) and matches(REF, row.get("evidence_ref")) and fingerprint(row) in verified


def unique_ids(values):
    return isinstance(values, list) and bool(values) and all(matches(ID, v) for v in values) and len(set(values)) == len(values)


def time_of(row):
    stamp = datetime.fromisoformat(row["observed_at"].replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("TIMEZONE_REQUIRED")
    return stamp.astimezone(timezone.utc)


def executed_counts(row):
    counts = row.get("tests", {})
    if (not isinstance(counts, dict) or not all(type(counts.get(k)) is int and counts[k] >= 0 for k in ("executed", "passed", "failed", "skipped"))
            or counts["executed"] <= 0 or counts["passed"] + counts["failed"] + counts["skipped"] != counts["executed"]):
        return None
    return counts


def positive_counts(row):
    counts = executed_counts(row)
    return bool(counts and counts["passed"] == counts["executed"] and counts["failed"] == counts["skipped"] == 0)


def qualify_source(candidate, receipts, verified, eligible_runtimes):
    """One complete authenticated proof route qualifies source, never a host quorum."""
    if not isinstance(candidate, dict) or not matches(SHA, candidate.get("sha")) or not unique_ids(candidate.get("function_ids")):
        raise ValueError("INVALID_CANDIDATE")
    if not isinstance(receipts, list) or len(receipts) > 10000 or not isinstance(verified, frozenset) or not all(matches(DIGEST, d) for d in verified):
        raise ValueError("INVALID_SOURCE_RECEIPTS_OR_TRUST_SET")
    required = set(candidate["function_ids"])
    successes, failures = [], []
    for row in receipts:
        if (not trusted(row, verified) or row.get("candidate_sha") != candidate["sha"]
                or row.get("runtime_id") not in eligible_runtimes
                or row.get("route") not in ROUTES or row.get("executed") is not True
                or not unique_ids(row.get("function_ids"))):
            continue
        covered = set(row["function_ids"])
        route = row["route"]
        counts = None
        if route == "FUNCTIONAL_TEST":
            if not matches(SHA, candidate.get("test_sha")) or row.get("test_sha") != candidate["test_sha"]:
                continue
            counts = executed_counts(row)
            if counts is None:
                continue
        failed_exact = route == "FUNCTIONAL_TEST" and counts["failed"] > 0
        if (row.get("passed") is False or failed_exact) and covered & required:
            if route == "FUNCTIONAL_TEST" and counts["failed"] == 0:
                continue
            if route != "FUNCTIONAL_TEST" and row.get("failure_observed") is not True:
                continue
            failures.append(row["evidence_ref"])
            continue
        if row.get("passed") is not True or not required <= covered:
            continue
        if route == "FUNCTIONAL_TEST" and not positive_counts(row):
            continue
        if route == "USER_OPERABILITY" and row.get("user_success_observed") is not True:
            continue
        if route == "LIFECYCLE_PROOF" and not (row.get("lifecycle_completed") is True and row.get("effect_readback_verified") is True):
            continue
        successes.append({"route": route, "runtime_id": row["runtime_id"], "evidence_ref": row["evidence_ref"]})
    return {"candidate_sha": candidate["sha"], "status": "FAILED_APPLICABLE_CHECK" if failures else "QUALIFIED" if successes else "NOT_QUALIFIED",
            "proofs": successes, "failures": sorted(set(failures)), "platform_quorum_required": False}


def protected_paths(paths):
    if not isinstance(paths, list) or not paths:
        return True
    for path in paths:
        if (not isinstance(path, str) or path.startswith("/") or "\\" in path or ".." in path.split("/")
                or path.startswith(PROTECTED_PREFIXES) or not path.startswith(ROUTINE_PREFIXES)
                or (path.startswith("betterinstincts/") and path.rsplit("/", 1)[-1].removesuffix(".py") in PROTECTED_PRODUCT_OWNERS)
                or path.rsplit("/", 1)[-1] in {"__init__.py", "conftest.py", "sitecustomize.py", "usercustomize.py"}
                or not path.endswith((".py", ".md", ".json"))):
            return True
    return False


def classify_merge(candidate, receipts, provider, verified, eligible_runtimes, *, trusted_main_policy=None):
    """Recompute qualification from exact trusted receipts; never accept a caller verdict."""
    source = qualify_source(candidate, receipts, verified, eligible_runtimes)
    blocked = []
    if source.get("status") != "QUALIFIED":
        blocked.append("SOURCE_EVIDENCE")
    if not trusted(provider, verified) or provider.get("candidate_sha") != candidate.get("sha"):
        return {"status": "HOLD", "blockers": ["UNVERIFIED_PROVIDER"], "review": "UNVERIFIED", "executes_merge": False}
    for field in ("open_nondraft", "mergeable", "scope_owned", "provider_requirements_passed", "applicable_safety_passed", "no_hold", "no_changes_requested", "no_executed_failure"):
        if provider.get(field) is not True:
            blocked.append(field.upper())
    protected = protected_paths(provider.get("changed_paths")) or provider.get("effect_scope") != "ROUTINE_NON_EFFECT_SOURCE"
    review = provider.get("review", "UNVERIFIED")
    if review == "INDEPENDENT_APPROVED" and provider.get("review_head_sha") != candidate["sha"]:
        review = "STALE_REVIEW"
    if protected:
        if provider.get("task_specific_merge_authorized") is not True:
            blocked.append("PROTECTED_AUTHORITY")
        if review != "INDEPENDENT_APPROVED":
            blocked.append("INDEPENDENT_REVIEW")
    else:
        policy = trusted_main_policy or {}
        policy_ok = (trusted(policy, verified) and policy.get("main_sha") == provider.get("current_main_sha")
                     and matches(SHA, policy.get("main_sha")) and policy.get("routine_merge_grant") is True)
        if not policy_ok:
            blocked.append("TRUSTED_MAIN_ROUTINE_AUTHORITY")
        if review != "INDEPENDENT_APPROVED":
            debt = provider.get("outstanding_review_receipt")
            debt_ok = (trusted(debt, verified) and debt.get("candidate_sha") == candidate["sha"]
                       and debt.get("status") == "OUTSTANDING" and debt.get("kind") == "INDEPENDENT_REVIEW")
            if (policy_ok and debt_ok and policy.get("deferred_review_enabled") is True
                    and review == "NOT_REVIEWED" and provider.get("isolated_tests_verified") is True
                    and any(p["route"] == "FUNCTIONAL_TEST" for p in source["proofs"])
                    and all(p.startswith(("tests/", "docs/")) for p in provider["changed_paths"])):
                review = "REVIEW_DEFERRED_NOT_APPROVED"
            else:
                blocked.append("INDEPENDENT_REVIEW")
    return {"status": "ELIGIBLE_FOR_TRUSTED_PUBLISHER" if not blocked else "HOLD",
            "blockers": blocked, "review": review, "protected_scope": protected, "executes_merge": False}


def context_matches(host, row):
    return all(row.get(k) == host.get(k) for k in ("platform", "game_build", "artifact_sha256", "configuration_sha256"))


def project(registry, payload, verified=frozenset(), *, now=None):
    """Current per-host, exact-context projection; historical inputs are never rewritten."""
    if registry.get("schema") != "betterinstincts.feature-atlas.registry/v1" or payload.get("schema") != "betterinstincts.feature-atlas.input/v1":
        raise ValueError("INVALID_SCHEMA")
    if not isinstance(verified, frozenset) or not all(matches(DIGEST, d) for d in verified):
        raise ValueError("INVALID_TRUST_SET")
    features = registry["features"]
    hosts = payload["hosts"]
    if len(features) > 2000 or len(hosts) > 128 or len(payload["observations"]) > 50000:
        raise ValueError("ATLAS_BUDGET")
    if not unique_ids([f["id"] for f in features]) or (hosts and not unique_ids([h["id"] for h in hosts])):
        raise ValueError("DUPLICATE_OR_INVALID_ID")
    fmap = {f["id"]: f for f in features}
    hmap = {h["id"]: h for h in hosts}
    revisions = payload.get("feature_revisions", {})
    if any(k not in fmap or not matches(SHA, v) for k, v in revisions.items()):
        raise ValueError("INVALID_FEATURE_REVISION")
    for f in features:
        if type(f.get("issue")) is not int or f["issue"] < 1 or not unique_ids(f["function_ids"]):
            raise ValueError("INVALID_FEATURE_OWNER")
    for h in hosts:
        if (not matches(ID, h.get("platform")) or not isinstance(h.get("applicability"), dict)
                or any(k not in fmap or v not in APPLICABILITY for k,v in h["applicability"].items())):
            raise ValueError("INVALID_HOST")
        if h.get("game_capable") is True and (not matches(BUILD, h.get("game_build")) or not matches(DIGEST, h.get("artifact_sha256")) or not matches(DIGEST, h.get("configuration_sha256"))):
            raise ValueError("MISSING_EXACT_GAME_CONTEXT")
    clock = now or datetime.now(timezone.utc)
    if clock.tzinfo is None:
        raise ValueError("TIMEZONE_REQUIRED")
    selected, admitted_adverse, history = {}, {}, {}
    for row in payload["observations"]:
        fid, hid, stage = row["feature_id"], row["host_id"], row["stage"]
        if fid not in fmap or hid not in hmap or stage not in STAGES or not matches(SHA, row.get("source_sha")) or not matches(REF, row.get("evidence_ref")):
            raise ValueError("UNBOUND_OBSERVATION")
        stamp = time_of(row)
        if stamp > clock:
            raise ValueError("FUTURE_OBSERVATION")
        key = (fid, hid, stage)
        old = selected.get(key)
        if old and old[0] == stamp and old[1] != row:
            raise ValueError("CONTRADICTORY_OBSERVATION")
        if old is None or stamp > old[0]:
            selected[key] = stamp, row
        host = hmap[hid]
        if (stage in {"FAILED", "BLOCKED"} and trusted(host, verified) and trusted(row, verified)
                and host["applicability"].get(fid) == "APPLICABLE"
                and row["source_sha"] == revisions.get(fid) and context_matches(host, row)):
            previous = admitted_adverse.get(key)
            if previous is None or stamp > previous[0]:
                admitted_adverse[key] = stamp, row
        history[(fid,hid)] = history.get((fid,hid), 0) + 1

    def cell(f, h):
        fid,hid = f["id"],h["id"]
        admitted_host = trusted(h, verified)
        applicability = h["applicability"].get(fid, "UNKNOWN") if admitted_host else "UNKNOWN"
        statuses = {}
        for stage in sorted(STAGES):
            record = selected.get((fid,hid,stage))
            if record is None:
                statuses[stage] = "NOT_ASSESSED"
                continue
            _, row = record
            if not admitted_host or not trusted(row, verified):
                result = "REPORTED_UNVERIFIED"
            elif row["source_sha"] != revisions.get(fid) or not context_matches(h,row):
                result = "STALE_CONTEXT"
            elif applicability != "APPLICABLE":
                result = "APPLICABILITY_UNVERIFIED"
            elif stage in {"NATIVE_TESTED","INSTALLED","LIVE_CERTIFIED"} and (h.get("native_adapter_verified") is not True or (f.get("requires_game", True) and h.get("game_capable") is not True)):
                result = "NATIVE_HOST_REQUIRED"
            elif stage == "LIVE_CERTIFIED" and not (row.get("original_runtime_observed") is True and row.get("feature_gate_passed") is True and row.get("independent_reviewed") is True and row.get("applicable_safety_passed") is True and unique_ids(row.get("function_ids")) and set(f["function_ids"]) <= set(row["function_ids"]) and (not f.get("requires_game", True) or (row.get("original_gameplay_observed") is True and row.get("player_save_safety_passed") is True and row.get("rollback_verified") is True))):
                result = "LIVE_GATE_UNPROVEN"
            else:
                result = "VERIFIED"
            statuses[stage] = result
        live = selected.get((fid,hid,"LIVE_CERTIFIED"))
        for adverse in ("FAILED","BLOCKED"):
            other = admitted_adverse.get((fid,hid,adverse))
            if live and other and other[0] >= live[0] and statuses["LIVE_CERTIFIED"] == "VERIFIED":
                statuses["LIVE_CERTIFIED"] = "SUPERSEDED_BY_" + adverse
        return {"host_id":hid,"platform":h["platform"],"applicability":applicability,"stages":statuses,"history_rows":history.get((fid,hid),0)}

    rows = []
    for f in features:
        fid = f["id"]
        source = payload.get("source_records", {}).get(fid, {})
        src_verified = (trusted(source, verified) and source.get("candidate_sha") == revisions.get(fid) and source.get("state") in {"CANDIDATE","SOURCE_TESTED","MERGED_READBACK"}
                        and (source["state"] != "MERGED_READBACK" or (matches(SHA, source.get("merge_commit_sha")) and source.get("main_readback_verified") is True)))
        assessment = payload.get("source_assessments", {}).get(fid)
        qualification, admission = None, None
        if assessment is not None:
            candidate = assessment["candidate"]
            if candidate.get("sha") != revisions.get(fid) or set(candidate.get("function_ids", [])) != set(f["function_ids"]):
                raise ValueError("ASSESSMENT_SCOPE_MISMATCH")
            runtimes = assessment["eligible_runtime_ids"]
            if not unique_ids(runtimes):
                raise ValueError("INVALID_ELIGIBLE_RUNTIMES")
            receipts = assessment["receipts"]
            qualification = qualify_source(candidate, receipts, verified, set(runtimes))
            admission = classify_merge(candidate, receipts, assessment.get("provider", {}), verified, set(runtimes),
                                       trusted_main_policy=assessment.get("trusted_main_policy"))
        rows.append({"id":fid,"name":f["name"],"issue":f["issue"],"source_sha":revisions.get(fid),
                     "source_state":source["state"] if src_verified else "UNVERIFIED",
                     "source_qualification": qualification, "merge_admission": admission,
                     "hosts":[cell(f,h) for h in hosts]})
    coverage = []
    for h in hosts:
        cells = [c for f in rows for c in f["hosts"] if c["host_id"] == h["id"]]
        applicable = [c for c in cells if c["applicability"] == "APPLICABLE"]
        live = sum(c["stages"]["LIVE_CERTIFIED"] == "VERIFIED" for c in applicable)
        unknown = sum(c["applicability"] == "UNKNOWN" for c in cells)
        coverage.append({"host_id":h["id"],"applicable":len(applicable),"unknown":unknown,"not_applicable":len(cells)-len(applicable)-unknown,"live_certified":live,
                         "live_fraction":live/len(applicable) if applicable else None,"denominator_partial":bool(unknown or not registry.get("inventory_complete"))})
    return {"schema":"betterinstincts.feature-atlas.view/v1","version":VERSION,"inventory_complete":registry.get("inventory_complete") is True,
            "features":rows,"coverage":coverage,"proof_ceiling":"READ_ONLY_PROJECTION_REQUIRES_ORIGINAL_PROVIDER_AND_HOST_AUTHENTICATION"}


def audit_inventory(registry, tracked_paths):
    """Expose unmapped source and missing declared paths; no filesystem discovery."""
    tracked = {p for p in tracked_paths if p.startswith("betterinstincts/") and p.endswith(".py") and not p.endswith("/__init__.py")}
    declared = {p for row in registry["features"] for p in row.get("paths", [])}
    return {"tracked_product_modules": len(tracked), "mapped_product_modules": len(tracked & declared),
            "unmapped_product_modules": sorted(tracked - declared),
            "declared_paths_not_tracked": sorted(declared - set(tracked_paths)),
            "coverage_complete": bool(registry.get("inventory_complete") and not tracked - declared and not declared - set(tracked_paths))}
