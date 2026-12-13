"""Read-only Fairy wing carry-proxy exception triage, never a game hook.

A screenshot or LastException signature does not identify the offending
mod/EA module. No native interaction is retried, replaced or intercepted.
The installed game adapter must verify exact patch/source before any effect.
"""
from __future__ import annotations

import html
import re

SCHEMA = "betterinstincts.fairy-wing-exception/v1"
MAX_TEXT_BYTES = 1_048_576
EXACT_BUILD = re.compile(r"^[0-9]+(?:\.[0-9]+){3}$")
SOURCES = frozenset({"SCREENSHOT_TRANSCRIPTION", "LAST_EXCEPTION_FILE"})
# Match one tightly bounded native error sentence, not unrelated terms
# anywhere in a multi-error log. Runtime addresses are never surfaced.
SIGNATURE = re.compile(
    r"\bsi_SatisfyConstraint_Fairy\b"
    r".{0,240}\bobject_CarryWingProxy\b"
    r".{0,256}\bError\s+instantiating\s+affordance\s*:"
    r".{0,384}\bAttributeError\s*:\s*['\"]NoneType['\"]"
    r"\s+object\s+has\s+no\s+attribute\s+['\"]attach_interaction['\"]",
    re.IGNORECASE,
)
FAIRY_SI = re.compile(r"\bsi_SatisfyConstraint_Fairy\b", re.IGNORECASE)
WING_PROXY = re.compile(r"\bobject_CarryWingProxy\b", re.IGNORECASE)


class FairyWingExceptionError(ValueError):
    """Invalid explicit diagnostic input; no game effect has occurred."""


def classify_fairy_wing_exception(
    text: str, *, source: str, game_build: str | None = None,
) -> dict:
    """Return sanitized evidence + scoped next steps; never logs raw input.

    `game_build` is an unverified operator-/adapter-provided label,
    not an installed-game attestation or proof of patch compatibility.
    """
    if not isinstance(text, str) or len(text.encode("utf-8")) > MAX_TEXT_BYTES:
        raise FairyWingExceptionError("REPORT_MISSING_OR_OVERSIZED")
    if source not in SOURCES:
        raise FairyWingExceptionError("REPORT_SOURCE_INVALID")
    if game_build is not None and (
        not isinstance(game_build, str) or not EXACT_BUILD.fullmatch(game_build)
    ):
        raise FairyWingExceptionError("GAME_BUILD_FORMAT_INVALID")
    # Include XML/HTML escaped exception text from user-provided EA logs.
    normalized = re.sub(r"\s+", " ", html.unescape(text)).strip()
    hit = SIGNATURE.search(normalized) is not None
    partial = FAIRY_SI.search(normalized) is not None or WING_PROXY.search(normalized) is not None
    state = ("FAIRY_WING_PROXY_EXCEPTION_MATCH" if hit else
             "INCOMPLETE_WING_EXCEPTION_EVIDENCE" if partial else
             "NO_MATCHING_FAIRY_WING_EXCEPTION")
    return {
        "schema": SCHEMA,
        "state": state,
        "source": source,
        "source_attribution": "UNRESOLVED",
        "game_build": game_build,
        "game_build_evidence": (
            "UNVERIFIED_LABEL_NEEDS_HOST_READBACK" if game_build is not None
            else "UNKNOWN_INSTALLED_GAME_BUILD"
        ),
        "native_interaction": "si_SatisfyConstraint_Fairy" if hit else None,
        "object_class": "object_CarryWingProxy" if hit else None,
        "error_class": "AttributeError_NoneType_attach_interaction" if hit else None,
        "scoped_replay_hold_advisory": "FAIRY_WING_PROXY_ONLY" if hit else None,
        "effect_authorized": False,
        "mccc_attributed": False,
        "betterinstincts_attributed": False,
        "runtime_fix_applied": False,
        "next_gate": (
            "READ_ONLY_LOCAL_EA_SOURCE_AND_FULL_TRACE"
            if hit or partial else "NO_EXACT_NATIVE_EXCEPTION_EVIDENCE"
        ),
        "required_native_evidence": [
            "EXACT_INSTALLED_BUILD_AND_PACKS",
            "CURRENT_FULL_LASTEXCEPTION_STACK_WITH_MODULE_PROVENANCE",
            "EA_MAY_12_2026_WING_PROXY_CARRY_PATCH_SOURCE_COMPARISON",
            "INSTALLED_MOD_OVERRIDES_AND_PATCH_COMPATIBILITY",
            "DISPOSABLE_GAME_VANILLA_MODDED_ROLLBACK_AB_WITH_PLAYER_QUEUE_PROOF",
        ] if hit else [],
        "proof_ceiling": "SOURCE_SIGNATURE_ONLY_NOT_ROOT_CAUSE_OR_PLAYABLE_MOD_FIX",
    }
