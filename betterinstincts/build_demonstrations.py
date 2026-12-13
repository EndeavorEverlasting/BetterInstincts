"""BIB source-only Build/Buy demonstrations, attached to the existing listener.

Only typed, caller-supplied semantic events; no native binding, input, capture,
network, save reads, model-driven action, or auto-start. #371 / #375.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Mapping

SCHEMA = "betterinstincts.bib-build-demonstrations/v1"
EVENT = "betterinstincts.bib-build-event/v1"
PATCH = re.compile(r"^[0-9]+(?:\.[0-9]+){3}$")
TOKEN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9:_-]{2,95}$")
KINDS = frozenset({"CATALOG", "CHOOSE", "PLACE", "UNDO", "REDO", "OUTCOME"})
ORIGINS = frozenset({"PLAYER", "AGENT", "NATIVE", "UNKNOWN"})
SOURCES = frozenset({"GAME_NATIVE", "CALIBRATED_HOST", "UNKNOWN"})
MAX_EVENTS = 128
MAX_BYTES = 128_000
FIELDS = {"schema", "game_patch", "session_ref", "seq", "kind", "origin", "sensor",
          "operation_ref", "object_ref", "story_ref", "before_ref", "after_ref",
          "verified", "consent"}


class BuildDemonstrationError(ValueError):
    """Input rejected without changing the evidence store."""


def _ref(value: object, name: str) -> str:
    if not isinstance(value, str) or TOKEN.fullmatch(value) is None:
        raise BuildDemonstrationError("INVALID_" + name.upper())
    return value


def validate_event(event: Mapping) -> dict:
    if not isinstance(event, Mapping) or set(event) != FIELDS or event.get("schema") != EVENT:
        raise BuildDemonstrationError("INVALID_EVENT_SCHEMA_OR_FIELDS")
    e = dict(event)
    if not isinstance(e["game_patch"], str) or PATCH.fullmatch(e["game_patch"]) is None:
        raise BuildDemonstrationError("EXACT_PATCH_REQUIRED")
    for field in ("session_ref", "operation_ref", "object_ref", "story_ref",
                  "before_ref", "after_ref"):
        _ref(e[field], field)
    if type(e["seq"]) is not int or e["seq"] < 1:
        raise BuildDemonstrationError("INVALID_SEQUENCE")
    if e["kind"] not in KINDS or e["origin"] not in ORIGINS or e["sensor"] not in SOURCES:
        raise BuildDemonstrationError("INVALID_EVENT_CLASSIFICATION")
    if type(e["verified"]) is not bool or e["consent"] is not True:
        raise BuildDemonstrationError("EXPLICIT_CONSENT_AND_BOOLEAN_VERIFICATION_REQUIRED")
    if e["kind"] == "OUTCOME" and e["verified"] and e["before_ref"] == e["after_ref"]:
        raise BuildDemonstrationError("INDEPENDENT_OUTCOME_REQUIRED")
    if len(json.dumps(e).encode("utf-8")) > 2048:
        raise BuildDemonstrationError("EVENT_TOO_LARGE")
    return e


def new_state(game_patch: str, session_ref: str) -> dict:
    if not isinstance(game_patch, str) or PATCH.fullmatch(game_patch) is None:
        raise BuildDemonstrationError("EXACT_PATCH_REQUIRED")
    return {"schema": SCHEMA, "game_patch": game_patch,
            "session_ref": _ref(session_ref, "session_ref"), "events": []}


def _fingerprint(event: Mapping) -> str:
    return hashlib.sha256(json.dumps(event, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:24]


def ingest(state: Mapping, supplied_event: Mapping) -> tuple[dict, dict]:
    event = validate_event(supplied_event)
    if not isinstance(state, Mapping) or set(state) != {"schema", "game_patch", "session_ref", "events"}:
        raise BuildDemonstrationError("INVALID_STORE")
    if state["schema"] != SCHEMA or state["game_patch"] != event["game_patch"] or state["session_ref"] != event["session_ref"]:
        raise BuildDemonstrationError("SESSION_OR_PATCH_MISMATCH")
    events = state["events"]
    if not isinstance(events, list) or len(events) > MAX_EVENTS:
        raise BuildDemonstrationError("STORE_BUDGET_INVALID")
    identity = _fingerprint(event)
    if events and event["seq"] <= events[-1]["seq"]:
        for previous in events:
            if previous["seq"] == event["seq"] and previous["fingerprint"] == identity:
                return dict(state), {"state": "REPLAY_IGNORED", "recorded": False, "eligible_for_review": False,
                                     "execute_allowed": False}
        raise BuildDemonstrationError("STALE_OR_CONTRADICTORY_EVENT")
    if len(events) == MAX_EVENTS:
        raise BuildDemonstrationError("STORE_FULL_ARCHIVE_BEFORE_NEW_SESSION")
    eligible = False
    if event["kind"] == "OUTCOME" and event["verified"] and event["origin"] == "PLAYER" and event["sensor"] == "GAME_NATIVE":
        prior = [row["event"] for row in events if row["event"]["operation_ref"] == event["operation_ref"]
                 and row["event"]["kind"] in {"CHOOSE", "PLACE"}]
        eligible = bool(prior and any(row["origin"] == "PLAYER" and row["sensor"] == "GAME_NATIVE"
                                       and row["verified"] and row["after_ref"] == event["before_ref"]
                                       for row in prior))
    updated = {**state, "events": [*events, {"seq": event["seq"], "fingerprint": identity, "event": event}]}
    if len(json.dumps(updated).encode("utf-8")) > MAX_BYTES:
        raise BuildDemonstrationError("STORE_SIZE_EXCEEDED")
    return updated, {"state": "RECORDED", "recorded": True,
                     "eligible_for_review": eligible, "review_required": eligible,
                     "execute_allowed": False, "control_permit": None}


def record_event(path: Path, supplied_event: Mapping) -> dict:
    """Atomic one-writer projection; data owner supplies a scoped local path."""
    e = validate_event(supplied_event)
    path = Path(path)
    if path.is_symlink() or path.parent.is_symlink():
        raise BuildDemonstrationError("SYMLINK_PATH_DENIED")
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = path.with_suffix(".lock")
    if lock.is_symlink():
        raise BuildDemonstrationError("SYMLINK_LOCK_DENIED")
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(lock, flags, 0o600)
    except FileExistsError as exc:
        raise BuildDemonstrationError("WRITER_BUSY") from exc
    temporary = None
    try:
        os.close(fd)
        if path.exists():
            if not path.is_file() or path.stat().st_size > MAX_BYTES:
                raise BuildDemonstrationError("STORE_FILE_UNSAFE")
            try:
                state = json.loads(path.read_text(encoding="utf-8"))
            except (UnicodeError, OSError, ValueError) as exc:
                raise BuildDemonstrationError("STORE_READ_INVALID") from exc
        else:
            state = new_state(e["game_patch"], e["session_ref"])
        updated, receipt = ingest(state, e)
        if not receipt["recorded"]:
            return receipt
        raw = json.dumps(updated, indent=2, sort_keys=True) + "\n"
        if len(raw.encode("utf-8")) > MAX_BYTES:
            raise BuildDemonstrationError("STORE_SIZE_EXCEEDED")
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent,
                                         prefix=".bib-build-", suffix=".tmp", delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        temporary = None
        return {**receipt, "event_count": len(updated["events"])}
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        lock.unlink(missing_ok=True)


def recommend_reuse(candidates: list[Mapping]) -> dict:
    """Rank *supplied* editable venues; no world/save inspection or price claim."""
    if not isinstance(candidates, list) or len(candidates) > 64:
        raise BuildDemonstrationError("VENUE_CANDIDATES_INVALID")
    admitted = []
    for row in candidates:
        if not isinstance(row, Mapping) or set(row) != {"lot_ref", "editable", "usable_as_business", "gym", "pool", "gaming_space", "verified"}:
            raise BuildDemonstrationError("VENUE_FIELDS_INVALID")
        _ref(row["lot_ref"], "lot_ref")
        if any(type(row[k]) is not bool for k in ("editable", "usable_as_business", "gym", "pool", "gaming_space", "verified")):
            raise BuildDemonstrationError("VENUE_EVIDENCE_INVALID")
        if all(row[k] for k in ("editable", "usable_as_business", "verified")):
            score = 3 * row["gym"] + 2 * row["pool"] + row["gaming_space"]
            admitted.append({"lot_ref": row["lot_ref"], "score": score})
    admitted.sort(key=lambda row: (-row["score"], row["lot_ref"]))
    return {"decision": "REUSE_CANDIDATE" if admitted else "VERIFY_EXISTING_LOT_FIRST",
            "ranked": admitted, "execute_allowed": False,
            "proof_ceiling": "SUPPLIED_METADATA_NOT_GAME_OWNERSHIP_OR_LIVE_BUILD"}
