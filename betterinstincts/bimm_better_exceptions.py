"""Read-only BIMM adapter for independent TwistedMexi Better Exceptions reports.

A BE report is external diagnostic evidence, never a native API or mod-blame
oracle. Reuse the canonical Mod Lab inventory; never import third-party scripts.
"""
from __future__ import annotations

from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
import re

SCHEMA = "betterinstincts.bimm.better-exceptions/v1"
KNOWN_SCRIPT_NAME = "tmex-betterexceptions.ts4script"
MAX_REPORT_BYTES = 2 * 1024 * 1024
MAX_TEXT_CHARS = 200_000
VERSION = re.compile(r"\bBetter\s+Exceptions\s+Full\s+Report\s+v?(\d{1,3}\.\d{1,3}(?:\.\d{1,3})?)\b", re.I)
GAME_VERSION = re.compile(r"\bGame\s+Version\s*:?\s*(\d{1,3}\.\d{1,3}\.\d{1,6}\.\d{1,6})\b", re.I)
EVENT_DATE = re.compile(r"\bException\s+Date\s*:?\s*(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\b", re.I)
CONFIDENCE = re.compile(r"\bConfidence\s*:?\s*(\d{1,3})\s*%", re.I)
PACKAGES = re.compile(r"\bMod\s+Count\s*:?\s*(\d{1,5})\s+packages?,\s*(\d{1,5})\s+scripts?\b", re.I)
FAIRY_TOKENS = ("si_satisfyconstraint_fairy", "object_carrywingproxy", "nonetype", "attach_interaction")
CATEGORY = "FAIRY_CARRY_WING_PROXY_EXCEPTION"


class BetterExceptionsError(ValueError):
    """Bounded, non-sensitive denial code only."""


class _VisibleText(HTMLParser):
    """Extract displayed text, excluding scripts/styles and markup attributes."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.hidden: list[str] = []
        self.length = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript", "template", "svg"}:
            self.hidden.append(tag)

    def handle_endtag(self, tag):
        if self.hidden and self.hidden[-1] == tag:
            self.hidden.pop()

    def handle_data(self, data):
        if not self.hidden:
            self.length += len(data)
            if self.length > MAX_TEXT_CHARS:
                raise BetterExceptionsError("REPORT_TEXT_BUDGET_EXCEEDED")
            self.parts.append(data)


def _linked(path: Path) -> bool:
    return path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction())


def _selected_report(path: str | Path) -> str:
    chosen = Path(path)
    if not chosen.is_absolute() or any(_linked(p) for p in (chosen, *chosen.parents) if p.exists()):
        raise BetterExceptionsError("UNSAFE_REPORT_PATH")
    if not chosen.is_file() or chosen.stat().st_size > MAX_REPORT_BYTES:
        raise BetterExceptionsError("REPORT_NOT_REGULAR_OR_TOO_LARGE")
    with chosen.open("rb") as stream:
        blob = stream.read(MAX_REPORT_BYTES + 1)
    if len(blob) > MAX_REPORT_BYTES:
        raise BetterExceptionsError("REPORT_BYTES_BUDGET_EXCEEDED")
    try:
        html = blob.decode("utf-8-sig")
    except UnicodeDecodeError:
        html = blob.decode("cp1252")
    parser = _VisibleText()
    try:
        parser.feed(html)
        parser.close()
    except (ValueError, AssertionError) as exc:
        raise BetterExceptionsError("UNREADABLE_REPORT_HTML") from exc
    return re.sub(r"\s+", " ", " ".join(parser.parts)).strip()


def _matching_incident(text: str) -> bool:
    """Require a coherent Reason/category window; isolated buzzwords abstain."""
    reason = re.search(r"\bReason\s*:?\s*", text, re.I)
    if not reason:
        return False
    window = text[reason.end():reason.end() + 1500].casefold()
    # Avoid harvesting tokens from later, independent exception sections.
    for boundary in (" mccc version", " wickedwhims version", " mod count", " broken mods", " missing packs"):
        pos = window.find(boundary)
        if pos != -1:
            window = window[:pos]
    return (all(token in window for token in FAIRY_TOKENS)
            and "satisfy_constraint_interaction" in text[max(0, reason.start()-1500):reason.end()].casefold())


def _report_summary(path: str | Path) -> dict:
    text = _selected_report(path)
    match = VERSION.search(text)
    if not match:
        raise BetterExceptionsError("NOT_A_RECOGNIZED_BETTER_EXCEPTIONS_REPORT")
    build = GAME_VERSION.search(text)
    event = EVENT_DATE.search(text)
    confidence = CONFIDENCE.search(text)
    counts = PACKAGES.search(text)
    matched = _matching_incident(text)
    category = CATEGORY if matched else "UNCLASSIFIED_OR_OTHER_EXCEPTION"
    event_date = event.group(1) if event else None
    game_version = build.group(1) if build else None
    # This signature uses only approved bounded fields, never raw HTML/names/paths.
    identifier = "|".join((event_date or "", game_version or "", category))
    digest = sha256(("bimm-be-incident-v1|" + identifier).encode("ascii")).hexdigest() if event_date and game_version else None
    probable = int(confidence.group(1)) if confidence else None
    return {
        "status": "SELECTED_REPORT_PARSED_NOT_AUTHENTICATED",
        "reported_version": match.group(1),
        "reported_game_build": game_version,
        "reported_exception_local_time": event_date,
        "reported_possible_cause_confidence_pct": probable if probable is not None and probable <= 100 else None,
        "reported_package_count": int(counts.group(1)) if counts else None,
        "reported_script_count": int(counts.group(2)) if counts else None,
        "incident_code": category,
        "related_existing_issue": 394 if matched else None,
        "incident_fingerprint": digest,
        "mod_attribution": "UNKNOWN",
        "report_origin": "UNVERIFIED_USER_SELECTED_HTML",
        "proof_ceiling": "SELF_REPORTED_BETTER_EXCEPTIONS_TEXT_NOT_AUTHENTICATED_GAME_OR_CAUSE",
    }


def evaluate_better_exceptions(inventory: dict, *, report_path: str | Path | None = None,
                               selected_game_build: str | None = None) -> dict:
    """Compose existing Mod Lab result with optional separately selected BE HTML.

    Caller owns inventory provenance; no new Mods walk and no filesystem write.
    Does not equate BE's presence with actually loaded Sims script.
    """
    if not isinstance(inventory, dict) or inventory.get("schema") != "betterinstincts.modlab.inventory.v1":
        raise BetterExceptionsError("CANONICAL_MODLAB_INVENTORY_REQUIRED")
    items = inventory.get("items")
    if not isinstance(items, list) or len(items) > 10_000:
        raise BetterExceptionsError("INVALID_INVENTORY_ITEMS")
    candidates = []
    for item in items:
        if not isinstance(item, dict):
            raise BetterExceptionsError("INVALID_INVENTORY_ITEM")
        name = item.get("path")
        if (item.get("kind") == "script" and isinstance(name, str)
                and len(name) <= 400 and name.replace("\\", "/").split("/")[-1].casefold() == KNOWN_SCRIPT_NAME):
            candidates.append({
                "archive_structure": "ISSUES_PRESENT" if item.get("issues") else "NO_INDEX_ISSUES_REPORTED",
                "script_depth_review": "SCRIPT_NESTING_REVIEW" in item.get("issues", []),
            })
    coverage = not inventory.get("findings")
    presence = ("CANDIDATE_NOT_SEEN" if not candidates else
                "ONE_FILE_CANDIDATE_NOT_RUNTIME_LOADED" if len(candidates) == 1 else
                "MULTIPLE_FILES_AMBIGUOUS")
    report = _report_summary(report_path) if report_path is not None else {
        "status": "NOT_SELECTED",
        "mod_attribution": "UNKNOWN",
        "incident_code": None,
        "related_existing_issue": None,
    }
    reported_build = report.get("reported_game_build")
    build_alignment = (
        "NO_COMPARABLE_BUILD_EVIDENCE" if not selected_game_build or not reported_build else
        "MATCHES_SELECTED_BUILD_NOT_CURRENT_GAME_PROOF" if selected_game_build == reported_build else
        "DIFFERENT_SELECTED_BUILD_REVIEW_REQUIRED"
    )
    return {
        "schema": SCHEMA,
        "mod": "TwistedMexi Better Exceptions",
        "publisher_identity": "KNOWN_NAME_UNAUTHENTICATED_LOCAL_CANDIDATE",
        "installed_archive": {
            "status": presence,
            "candidate_count": len(candidates),
            "candidate_metadata": candidates[:8],
            "inventory_coverage": "PARTIAL_OR_UNVERIFIED" if not coverage else "BOUNDED_INVENTORY_ONLY",
            "runtime_loaded": "UNKNOWN",
            "version": "UNKNOWN_UNTIL_PUBLISHER_VERIFIED",
        },
        "report": report,
        "build_alignment": build_alignment,
        "next_action": ("Ask operator for explicit original BE report and Mods root; compare #394 source evidence, "
                        "creator release, full stack and actual disposable game trial before attributing cause."),
        "third_party_mod_mutation_authorized": False,
        "gameplay_certified": False,
        "automatic_update_authorized": False,
        "proof_ceiling": "READ_ONLY_CANDIDATE_AND_EXTERNAL_REPORT_NOT_LIVE_SIMS_OR_MOD_CAUSE",
    }
