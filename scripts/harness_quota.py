"""Offline provider-quota evaluator for a cooperating BetterInstincts harness broker.

This module NEVER launches models, changes account settings, transfers secrets,
or rearms the automation stop latch. A proposal is NOT a dispatch permit.
MoonWake's trusted broker must authenticate actual providers and recheck STOP
before any effect. The input manifest is a host-private, untrusted observation.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path
import re

from scripts.activity_control import status as activity_status

SCHEMA = "betterinstincts.harness-quota/v1"
THRESHOLD_NUMERATOR = 3
THRESHOLD_DENOMINATOR = 5  # >=60% consumed: route elsewhere
TTL = timedelta(minutes=5)
SKEW = timedelta(seconds=5)
MAX_BYTES = 65536
MAX_POOLS = 64
MAX_CANDIDATES = 32
ID = re.compile(r"^[a-z][a-z0-9_.-]{1,63}$")
POOL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:/-]{2,127}$")
REFERENCE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:/#-]{7,159}$")
UNITS = frozenset({"tokens", "requests", "quota_units", "credits"})
COSTS = frozenset({"FREE", "INCLUDED"})


class QuotaError(ValueError):
    pass


def _result(state: str, reason: str, *, source=None, target=None, pools=None) -> dict:
    return {
        "schema": SCHEMA,
        "state": state,
        "reason": reason,
        "source_harness": source,
        "successor_candidate": target,
        "triggered_pools": sorted(pools or []),
        "dispatch_authorized": False,
        "provider_effect_observed": False,
        "rearm_authorized": False,
        "next_gate": "TRUSTED_BROKER_ADMISSION" if state == "TRANSFER_CANDIDATE"
                     else "NO_PROVIDER_DISPATCH",
    }


def _stamp(value: object, now: datetime) -> bool:
    if not isinstance(value, str) or not value.endswith("Z"):
        return False
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return -SKEW <= now - stamp <= TTL


def _pool(record: object, now: datetime) -> tuple[str, str, bool] | None:
    if not isinstance(record, dict) or set(record) != {
        "harness", "pool_id", "used", "limit", "unit", "observed_at",
        "evidence_class", "evidence_ref",
    }:
        return None
    harness, pool_id = record["harness"], record["pool_id"]
    used, limit = record["used"], record["limit"]
    if (not isinstance(harness, str) or not ID.fullmatch(harness)
            or not isinstance(pool_id, str) or not POOL.fullmatch(pool_id)
            or type(used) not in (int, float) or type(limit) not in (int, float)
            or not all(math.isfinite(float(v)) for v in (used, limit))
            or limit <= 0 or used < 0 or used > limit
            or not isinstance(record["unit"], str) or record["unit"] not in UNITS
            or record["evidence_class"] != "NATIVE_PROVIDER_READBACK"
            or not isinstance(record["evidence_ref"], str)
            or not REFERENCE.fullmatch(record["evidence_ref"])
            or not _stamp(record["observed_at"], now)):
        return None
    return harness, pool_id, used / limit >= THRESHOLD_NUMERATOR / THRESHOLD_DENOMINATOR


def evaluate(manifest: object, *, root: Path, now: datetime | None = None) -> dict:
    """Compute deterministic next-harness candidate, NEVER provider authority.

    Once active STOP is seen, no candidate is returned regardless of quota.
    Candidate snapshots must be independently attested by the trusted broker.
    """
    current_stop = activity_status(root)
    if current_stop["state"] != "RUN_PERMITTED":
        return _result("OFF", "OPERATOR_STOP_OR_UNTRUSTWORTHY_LATCH")
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        return _result("WAIT_EVIDENCE", "INVALID_CLOCK")
    now = now.astimezone(timezone.utc)
    if not isinstance(manifest, dict) or set(manifest) != {
        "schema", "parent_ref", "role", "current_harness", "pools", "candidates"
    } or manifest.get("schema") != SCHEMA:
        return _result("WAIT_EVIDENCE", "BAD_MANIFEST")
    current, role, parent = (manifest["current_harness"], manifest["role"],
                              manifest["parent_ref"])
    if (not isinstance(current, str) or not ID.fullmatch(current)
            or not isinstance(role, str) or not ID.fullmatch(role)
            or not isinstance(parent, str) or not REFERENCE.fullmatch(parent)):
        return _result("WAIT_EVIDENCE", "INVALID_WORK_IDENTITY")
    pools, candidates = manifest["pools"], manifest["candidates"]
    if (not isinstance(pools, list) or not 1 <= len(pools) <= MAX_POOLS
            or not isinstance(candidates, list)
            or len(candidates) > MAX_CANDIDATES):
        return _result("WAIT_EVIDENCE", "INVALID_INVENTORY", source=current)
    by_harness: dict[str, dict[str, bool]] = {}
    usage_by_pool: dict[str, tuple[float, float, str]] = {}
    for row in pools:
        parsed = _pool(row, now)
        if parsed is None:
            return _result("WAIT_EVIDENCE", "UNKNOWN_OR_STALE_NATIVE_USAGE", source=current)
        harness, pool_id, used_threshold = parsed
        measured = (float(row["used"]), float(row["limit"]), row["unit"])
        if pool_id in usage_by_pool and usage_by_pool[pool_id] != measured:
            return _result("WAIT_EVIDENCE", "CONTRADICTORY_SHARED_POOL", source=current)
        usage_by_pool[pool_id] = measured
        if pool_id in by_harness.setdefault(harness, {}):
            return _result("WAIT_EVIDENCE", "DUPLICATE_POOL", source=current)
        by_harness[harness][pool_id] = used_threshold
    origin = by_harness.get(current)
    if not origin:
        return _result("WAIT_EVIDENCE", "ORIGIN_USAGE_MISSING", source=current)
    triggered = {pool for pool, reached in origin.items() if reached}
    if not triggered:
        return _result("CONTINUE_CANDIDATE", "BELOW_60_PERCENT", source=current)
    eligible = []
    seen_harness = set()
    for candidate in candidates:
        if not isinstance(candidate, dict) or set(candidate) != {
            "harness", "roles", "pool_ids", "priority", "execution_location",
            "cost_mode", "identity_evidence_ref", "work_authorized"
        }:
            return _result("WAIT_EVIDENCE", "INVALID_CANDIDATE", source=current, pools=triggered)
        name = candidate["harness"]
        if not isinstance(name, str) or not ID.fullmatch(name) or name in seen_harness:
            return _result("WAIT_EVIDENCE", "DUPLICATE_OR_BAD_HARNESS", source=current, pools=triggered)
        seen_harness.add(name)
        roles, ids = candidate["roles"], candidate["pool_ids"]
        if (not isinstance(roles, list) or not roles or len(roles) > 32
                or any(not isinstance(x, str) or not ID.fullmatch(x) for x in roles)
                or not isinstance(ids, list) or not ids or len(ids) > 16
                or any(not isinstance(x, str) or not POOL.fullmatch(x) for x in ids)
                or len(ids) != len(set(ids))
                or type(candidate["priority"]) is not int
                or not 0 <= candidate["priority"] <= 1000
                or candidate["execution_location"] not in ("local-host", "provider-cloud")
                or not isinstance(candidate["cost_mode"], str)
                or candidate["cost_mode"] not in COSTS
                or type(candidate["work_authorized"]) is not bool
                or not isinstance(candidate["identity_evidence_ref"], str)
                or not REFERENCE.fullmatch(candidate["identity_evidence_ref"])):
            return _result("WAIT_EVIDENCE", "CANDIDATE_ATTRIBUTES_INVALID", source=current, pools=triggered)
        observed = by_harness.get(name)
        # This is candidate selection, NOT permission. The trusted broker
        # must independently verify work authorization, privacy and spend.
        if (name == current or role not in roles
                or not candidate["work_authorized"]
                or not observed or set(observed) != set(ids)
                or any(observed.values()) or set(ids) & set(origin)):
            continue
        # Cloud transition remains a separate MoonWake authorization gate:
        # this evaluator never promotes cloud candidate assertions to dispatch.
        if candidate["execution_location"] != "local-host":
            continue
        eligible.append((candidate["priority"], name))
    if not eligible:
        return _result("WAIT_CAPACITY", "NO_ELIGIBLE_DISTINCT_LOCAL_POOL",
                       source=current, pools=triggered)
    target = min(eligible)[1]
    # Recheck the durable STOP after evaluation; only a trusted broker may
    # perform final effect admission and it must itself recheck after this.
    if activity_status(root)["state"] != "RUN_PERMITTED":
        return _result("OFF", "STOP_DURING_EVALUATION")
    return _result("TRANSFER_CANDIDATE", "ORIGIN_60_PERCENT_CONSUMED",
                   source=current, target=target, pools=triggered)


def read_private_snapshot(path: Path, *, root: Path) -> dict:
    """Do not read arbitrary profile files; native usage stays inside dist."""
    checkout = Path(root).resolve()
    if (checkout.joinpath("dist").is_symlink() or
            checkout.joinpath("dist", "agent-control").is_symlink()):
        raise QuotaError("PRIVATE_SNAPSHOT_DIRECTORY_UNTRUSTWORTHY")
    base = (checkout / "dist" / "agent-control").resolve()
    path = Path(path)
    target = (Path(root) / path).resolve() if not path.is_absolute() else path.resolve()
    if (target.parent != base or path.is_symlink() or
            not target.is_file() or target.stat().st_size > MAX_BYTES):
        raise QuotaError("PRIVATE_SNAPSHOT_UNSAFE_OR_MISSING")
    try:
        parsed = json.loads(target.read_text(encoding="utf-8"))
    except (UnicodeError, ValueError, OSError) as exc:
        raise QuotaError("INVALID_SNAPSHOT") from exc
    if not isinstance(parsed, dict):
        raise QuotaError("INVALID_SNAPSHOT")
    return parsed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("status", "evaluate"))
    parser.add_argument("--checkout", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--snapshot", type=Path)
    args = parser.parse_args(argv)
    if args.action == "status":
        report = activity_status(args.checkout)
        print(json.dumps({"automation": report, "quota_threshold_used": 60,
                          "long_running_time_limit": None}, sort_keys=True))
        return 0 if report["state"] == "RUN_PERMITTED" else 2
    try:
        if args.snapshot is None:
            raise QuotaError("SNAPSHOT_REQUIRED")
        report = evaluate(read_private_snapshot(args.snapshot, root=args.checkout),
                          root=args.checkout)
    except (QuotaError, OSError, ValueError) as exc:
        report = _result("WAIT_EVIDENCE", str(exc))
    print(json.dumps(report, sort_keys=True))
    return 0 if report["state"] in {"CONTINUE_CANDIDATE", "TRANSFER_CANDIDATE"} else 2


if __name__ == "__main__":
    raise SystemExit(main())
