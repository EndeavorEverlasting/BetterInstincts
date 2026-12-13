"""BIMM pack capability decisions: read-only evidence, never an install permit.

Conversational defaults are not actual Sims DLC observations. This evaluator
is safe even when no pack probe exists or the probe fails. Native integration
may supply a bounded pack observation later; it must not claim entitlement or
game certification merely by calling this function.
"""
from __future__ import annotations

from collections.abc import Mapping
import re

SCHEMA = "betterinstincts.bimm.pack-capabilities/v1"
MAX_FEATURES = 128
MAX_PACKS = 200
FEATURE_ID = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,63}\Z")
PACK_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{1,15}\Z")
SOURCES = frozenset({"UNOBSERVED", "PLAYER_REPORTED", "NATIVE_ADAPTER_REPORTED"})


class PackCapabilityError(ValueError):
    """Invalid metadata, not a reason to stop the base game or core mod."""


def _pack_set(values) -> tuple[str, ...]:
    if isinstance(values, (str, bytes)) or not isinstance(values, (list, tuple, set, frozenset)):
        raise PackCapabilityError("INVALID_PACK_COLLECTION")
    if len(values) > MAX_PACKS:
        raise PackCapabilityError("PACK_COLLECTION_BUDGET_EXCEEDED")
    result: set[str] = set()
    for value in values:
        if not isinstance(value, str) or not PACK_ID.fullmatch(value):
            raise PackCapabilityError("INVALID_PACK_ID")
        normalized = value.upper()
        if normalized in result:
            raise PackCapabilityError("DUPLICATE_PACK_ID")
        result.add(normalized)
    return tuple(sorted(result))


def evaluate_capabilities(
    requirements: Mapping[str, object],
    enabled_packs=None,
    *,
    source: str = "UNOBSERVED",
) -> dict:
    """Evaluate independently gated optional modules; base runtime always survives.

    UNKNOWN is not an empty observed pack set. Only optional modules lose
    admission, never the base game, base module, or existing player files.
    Publisher compatibility and automated mod installs remain separate gates.
    """
    if not isinstance(requirements, Mapping) or not 1 <= len(requirements) <= MAX_FEATURES:
        raise PackCapabilityError("INVALID_FEATURE_MAP")
    if source not in SOURCES:
        raise PackCapabilityError("INVALID_PACK_EVIDENCE_SOURCE")
    if (enabled_packs is None) != (source == "UNOBSERVED"):
        raise PackCapabilityError("PACK_EVIDENCE_SOURCE_MISMATCH")
    installed = None if enabled_packs is None else _pack_set(enabled_packs)
    names: set[str] = set()
    outcomes = []
    for name, required in sorted(requirements.items()):
        if not isinstance(name, str) or not FEATURE_ID.fullmatch(name):
            raise PackCapabilityError("INVALID_FEATURE_ID")
        if name in names:
            raise PackCapabilityError("DUPLICATE_FEATURE")
        names.add(name)
        needed = _pack_set(required)
        if not needed:
            state, missing = "AVAILABLE_CORE", ()
        elif installed is None:
            state, missing = "DISABLED_PENDING_PACK_EVIDENCE", ()
        else:
            missing = tuple(sorted(set(needed) - set(installed)))
            state = ("DISABLED_MISSING_OPTIONAL_PACKS" if missing
                     else "AVAILABLE_WITH_PACK_EVIDENCE_NOT_GAME_CERTIFIED")
        outcomes.append({
            "id": name,
            "required_packs": list(needed),
            "missing_packs": list(missing),
            "state": state,
            "enabled": state in {"AVAILABLE_CORE", "AVAILABLE_WITH_PACK_EVIDENCE_NOT_GAME_CERTIFIED"},
        })
    return {
        "schema": SCHEMA,
        "pack_evidence": {
            "source": source,
            "state": "UNKNOWN" if installed is None else "REPORTED_NOT_INDEPENDENTLY_CERTIFIED",
            "enabled_packs": None if installed is None else list(installed),
        },
        "features": outcomes,
        "base_game_or_mod_blocked": False,
        "fallback": "KEEP_CORE_RUNNING_SKIP_UNAVAILABLE_OPTIONAL_FEATURES",
        "can_install_mods": False,
        "can_auto_reconcile": False,
        "gameplay_certified": False,
        "read_only": True,
    }


def evaluate_from_probe(requirements: Mapping[str, object], probe=None) -> dict:
    """Inject an already-authorized, game-specific read-only probe.

    No filesystem/EA-account scan is performed. Probe failure is UNKNOWN, not
    zero packs, and must not crash the core runtime or become a player question.
    """
    if probe is None:
        result = evaluate_capabilities(requirements)
        result["probe_status"] = "NO_ADAPTER_AVAILABLE"
        return result
    if not callable(probe):
        raise PackCapabilityError("PACK_PROBE_NOT_CALLABLE")
    try:
        observed = probe()
        result = (evaluate_capabilities(requirements) if observed is None
                  else evaluate_capabilities(
                      requirements, observed, source="NATIVE_ADAPTER_REPORTED"))
    except Exception:
        result = evaluate_capabilities(requirements)
        result["probe_status"] = "ADAPTER_FAILED_NO_PACK_ASSERTION"
        return result
    result["probe_status"] = (
        "NO_PACK_OBSERVATION" if observed is None else "NATIVE_ADAPTER_REPORTED_NOT_CERTIFIED"
    )
    return result
