"""Bounded, read-only proof and shutdown admission for Sims production certification.

Event receipts are LOCAL CLAIMS: validation never manufactures live Sims proof or
grants desktop/game control. The Windows close adapter must reobserve the game.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

SCHEMA = "betterinstincts.production-lifecycle-receipt/v1"
MAX_BYTES = 32768
MAX_EVENTS = 256
MAX_INTERVALS = 128
MAX_AGENT_MS = 3600 * 1000
MIN_FOCUS_MS = 1800 * 1000
RUN_ID = re.compile(r"^[A-Za-z0-9_-]{3,80}$")
REF = re.compile(r"^(?:native|capture|host):[A-Za-z0-9_.:-]{3,120}$")
KINDS = {
    "PRODUCTION_SAVE_OBSERVED", "AUTONOMOUS_GAMEPLAY_OBSERVED",
    "SAVE_AS_REQUESTED", "SAVE_AS_DISPATCHED",
    "SAVE_AS_VERIFIED_DISTINCT", "GRACEFUL_EXIT_REQUESTED",
    "GAME_PROCESS_EXIT_OBSERVED",
}


class LifecycleError(ValueError):
    pass


def read_receipt(path: Path) -> dict:
    """Read only the specific private path, never discover or touch Sims saves."""
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BYTES:
        raise LifecycleError("RECEIPT_MISSING_OR_UNSAFE")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError) as exc:
        raise LifecycleError("RECEIPT_INVALID_JSON") from exc
    if not isinstance(raw, dict):
        raise LifecycleError("RECEIPT_NOT_OBJECT")
    return raw


def _nonempty(value: object, *, max_len: int = 150) -> bool:
    return isinstance(value, str) and 0 < len(value.strip()) <= max_len and "\x00" not in value


def _ms(value: object) -> bool:
    return type(value) is int and 0 <= value <= 2**53


def assess(record: dict) -> dict:
    """Validate ordering, distinct Save As and claimed attention without live proof."""
    if record.get("schema") != SCHEMA:
        raise LifecycleError("RECEIPT_SCHEMA_UNVERIFIED")
    if not RUN_ID.fullmatch(str(record.get("run_id", ""))):
        raise LifecycleError("RUN_ID_INVALID")
    pid = record.get("game_process_pid")
    ticks = record.get("game_process_creation_ticks")
    if type(pid) is not int or pid <= 0 or not _nonempty(ticks):
        raise LifecycleError("PROCESS_IDENTITY_UNVERIFIED")
    run_start, run_end = record.get("agent_started_ms"), record.get("agent_ended_ms")
    if not (_ms(run_start) and _ms(run_end) and run_start <= run_end):
        raise LifecycleError("AGENT_CLOCK_INVALID")
    agent_ms = run_end - run_start
    if agent_ms > MAX_AGENT_MS:
        raise LifecycleError("AGENT_BUDGET_EXCEEDED")
    intervals = record.get("attention_intervals")
    if not isinstance(intervals, list) or len(intervals) > MAX_INTERVALS:
        raise LifecycleError("ATTENTION_INTERVALS_UNBOUNDED")
    focus_ms = 0
    prev_end = run_start
    for item in intervals:
        if not isinstance(item, dict):
            raise LifecycleError("ATTENTION_INTERVAL_INVALID")
        start, end = item.get("start_ms"), item.get("end_ms")
        if not (_ms(start) and _ms(end) and prev_end <= start < end <= run_end):
            raise LifecycleError("ATTENTION_INTERVAL_INVALID")
        if item.get("kind") == "SUBSTANTIVE":
            if not REF.fullmatch(str(item.get("evidence_ref", ""))):
                raise LifecycleError("ATTENTION_EVIDENCE_REQUIRED")
            focus_ms += end - start
        elif item.get("kind") != "OTHER":
            raise LifecycleError("ATTENTION_KIND_INVALID")
        prev_end = end

    events = record.get("events")
    if not isinstance(events, list) or len(events) > MAX_EVENTS:
        raise LifecycleError("EVENTS_UNBOUNDED")
    observed = []
    last_at = -1
    seen_refs = set()
    for event in events:
        if not isinstance(event, dict) or event.get("kind") not in KINDS:
            raise LifecycleError("EVENT_INVALID")
        at = event.get("at_ms")
        ref = event.get("evidence_ref")
        if not _ms(at) or at < last_at or not REF.fullmatch(str(ref)) or ref in seen_refs:
            raise LifecycleError("EVENT_PROVENANCE_INVALID")
        if (event.get("game_process_pid") != pid
                or event.get("game_process_creation_ticks") != ticks):
            raise LifecycleError("EVENT_PROCESS_CHANGED")
        seen_refs.add(ref)
        last_at = at
        observed.append(event)

    kinds = [event["kind"] for event in observed]
    save = next((e for e in observed if e["kind"] == "SAVE_AS_VERIFIED_DISTINCT"), None)
    verified = False
    if save is not None:
        before = save.get("source_save_id")
        after = save.get("new_save_id")
        verified = (_nonempty(before) and _nonempty(after)
                    and before != after
                    and REF.fullmatch(str(save.get("before_ref", ""))) is not None
                    and REF.fullmatch(str(save.get("after_ref", ""))) is not None
                    and len({save["evidence_ref"], save["before_ref"], save["after_ref"]}) == 3)
        if not verified:
            raise LifecycleError("SAVE_AS_DISTINCT_PROOF_INVALID")
    exit_events = [e for e in observed if e["kind"] == "GRACEFUL_EXIT_REQUESTED"]
    if len(exit_events) > 1:
        raise LifecycleError("REPEATED_EXIT_REQUEST")
    if exit_events and (not verified or observed.index(exit_events[0]) <= observed.index(save)):
        raise LifecycleError("EXIT_BEFORE_VERIFIED_NEW_SAVE")
    confirmed_exit = [e for e in observed if e["kind"] == "GAME_PROCESS_EXIT_OBSERVED"]
    if confirmed_exit and (not exit_events
                           or observed.index(confirmed_exit[-1]) <= observed.index(exit_events[0])):
        raise LifecycleError("UNVERIFIED_SHUTDOWN_ORDER")
    return {
        "state": ("EXIT_CLAIM_PRESENT_NEEDS_NATIVE_READBACK" if confirmed_exit
                  else "SAVE_VERIFIED_EXIT_READY" if verified and not exit_events
                  else "EXIT_DISPATCHED_NEEDS_PROCESS_READBACK" if exit_events
                  else "SAVE_AS_REQUIRED"),
        "agent_wall_seconds": round(agent_ms / 1000, 3),
        "meaningful_attention_seconds_claimed": round(focus_ms / 1000, 3),
        "attention_floor_met_by_recorded_intervals": focus_ms >= MIN_FOCUS_MS,
        "save_as_distinct_claim_recorded": bool(verified),
        "exit_requested_claim_recorded": bool(exit_events),
        "process_exited_claim_recorded": bool(confirmed_exit),
        "control_permit": None,
        "live_game_proof": False,
        "proof_ceiling": "PRIVATE_RECEIPT_STRUCTURE_ONLY_NEEDS_INDEPENDENT_HOST_PROOF",
    }


def exit_eligibility(record: dict, *, observed_pid: int, observed_creation_ticks: str) -> dict:
    """Eligibility for ONE graceful exit attempt, not permission to touch desktop."""
    result = assess(record)
    if (record["game_process_pid"] != observed_pid
            or record["game_process_creation_ticks"] != observed_creation_ticks):
        raise LifecycleError("FRESH_PROCESS_IDENTITY_MISMATCH")
    if not result["save_as_distinct_claim_recorded"]:
        raise LifecycleError("SAVE_AS_NOT_VERIFIED")
    if result["exit_requested_claim_recorded"]:
        raise LifecycleError("EXIT_ALREADY_REQUESTED_NO_BLIND_RETRY")
    return {"state": "ELIGIBLE_FOR_ONE_GRACEFUL_CLOSE_REQUEST",
            "control_permit": None,
            "proof_ceiling": "RECEIPT_PLUS_PROCESS_IDENTITY_NOT_GAME_EFFECT_ADMISSION"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        print(json.dumps(assess(read_receipt(args.receipt)), sort_keys=True))
        return 0
    except (LifecycleError, OSError, ValueError, TypeError) as exc:
        print(json.dumps({"state": "INVALID_RECEIPT", "reason": str(exc)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
