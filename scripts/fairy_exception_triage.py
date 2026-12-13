"""Read-only, redacting triage of an explicitly supplied Sims exception report.

No Sims process, save, Mods folder, network, screen or OS settings are accessed.
Raw reports and private identifiers are never emitted or written by this tool.
This is not a native-game repair and never permits a game action.
"""
from __future__ import annotations

import argparse
from html import unescape
from html.parser import HTMLParser
import json
from pathlib import Path, PurePosixPath
import re
import stat
from zipfile import BadZipFile, ZipFile

MAX_INPUT_BYTES = 4 * 1024 * 1024
MAX_REPORT_BYTES = 512 * 1024
MAX_ZIP_ENTRIES = 128
VERSION_RE = re.compile(r"(?<![0-9])1\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{4}(?![0-9])")
DOCUMENTED_WING_PATCH = (1, 124, 54, 1030)


class FairyTriageError(ValueError):
    """Refuse malformed, ambiguous or unsafe input without inspecting Sims."""


class _VisibleText(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._blocked = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in {"style", "script", "template"}:
            self._blocked += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"style", "script", "template"} and self._blocked:
            self._blocked -= 1

    def handle_data(self, value: str) -> None:
        if not self._blocked:
            self.parts.append(value)


def _read_selected_file(path: Path) -> bytes:
    """Read only one explicit report; never extract a ZIP or discover folders."""
    if path.is_symlink() or not path.is_file():
        raise FairyTriageError("EXPLICIT_REGULAR_REPORT_REQUIRED")
    try:
        size = path.stat().st_size
        if size <= 0 or size > MAX_INPUT_BYTES:
            raise FairyTriageError("INPUT_SIZE_OUT_OF_BOUNDS")
        if path.suffix.lower() == ".zip":
            with ZipFile(path) as zf:
                rows = zf.infolist()
                if not 1 <= len(rows) <= MAX_ZIP_ENTRIES:
                    raise FairyTriageError("ZIP_ENTRY_COUNT_INVALID")
                roots = []
                for item in rows:
                    name = item.filename.replace("\\", "/")
                    segments = PurePosixPath(name).parts
                    if (name.startswith("/") or not segments or
                            any(part in {"..", "."} for part in segments) or
                            stat.S_ISLNK(item.external_attr >> 16) or
                            (item.flag_bits & 1)):
                        raise FairyTriageError("UNSAFE_ZIP_ENTRY")
                    if not item.is_dir() and len(segments) == 1 and name.lower().endswith((".html", ".htm")):
                        roots.append(item)
                if len(roots) != 1:
                    raise FairyTriageError("SINGLE_ROOT_HTML_REPORT_REQUIRED")
                report = roots[0]
                if report.file_size <= 0 or report.file_size > MAX_REPORT_BYTES:
                    raise FairyTriageError("REPORT_SIZE_OUT_OF_BOUNDS")
                with zf.open(report) as source:
                    raw = source.read(MAX_REPORT_BYTES + 1)
                if len(raw) != report.file_size:
                    raise FairyTriageError("REPORT_SIZE_MISMATCH")
                return raw
        if path.suffix.lower() not in {".html", ".htm", ".txt", ".xml"}:
            raise FairyTriageError("REPORT_TYPE_UNSUPPORTED")
        if size > MAX_REPORT_BYTES:
            raise FairyTriageError("REPORT_SIZE_OUT_OF_BOUNDS")
        with path.open("rb") as stream:
            raw = stream.read(MAX_REPORT_BYTES + 1)
        if len(raw) != size:
            raise FairyTriageError("REPORT_SIZE_MISMATCH")
        return raw
    except (BadZipFile, EOFError, OSError, RuntimeError) as exc:
        raise FairyTriageError("REPORT_READ_FAILED") from exc


def _normalize_report(raw: bytes) -> str:
    if not raw or len(raw) > MAX_REPORT_BYTES:
        raise FairyTriageError("REPORT_SIZE_OUT_OF_BOUNDS")
    # Browser-saved Better Exceptions reports can explicitly use Windows-1252.
    # Recognize only declared, bounded encodings rather than corrupting bytes.
    header = raw[:2048].lower()
    codec = "cp1252" if re.search(rb"charset\s*=\s*[\"']?windows-1252", header) else "utf-8-sig"
    try:
        body = raw.decode(codec)
    except UnicodeError as exc:
        raise FairyTriageError("REPORT_ENCODING_UNSUPPORTED") from exc
    parser = _VisibleText()
    try:
        parser.feed(body)
        parser.close()
    except (ValueError, AssertionError) as exc:
        raise FairyTriageError("REPORT_HTML_INVALID") from exc
    return unescape("\n".join(parser.parts))


def classify_report(raw: bytes) -> dict[str, object]:
    """Return only bounded vocabulary and parsed build, never raw report data."""
    body = _normalize_report(raw)
    required = (
        "si_SatisfyConstraint_Fairy",
        "object_CarryWingProxy",
        "'NoneType' object has no attribute 'attach_interaction'",
        "satisfy_constraint_interaction.py",
    )
    # Do not assemble a false match from unrelated errors elsewhere in a report.
    failure_window = re.compile(
        r"si_SatisfyConstraint_Fairy\s+on\s+object_CarryWingProxy"
        r".{0,1200}?Error instantiating affordance:\s*\(AttributeError:\s*"
        r"'NoneType' object has no attribute 'attach_interaction'\)",
        re.DOTALL,
    )
    confirmed = bool(failure_window.search(body)) and "satisfy_constraint_interaction.py" in body
    context = all(token in body for token in (
        "zone_spin_up_service.py", "restore_sim_si_state",
        "load_transitioning_interaction", "si_restore.py",
    ))
    partial = not confirmed and any(token in body for token in required)
    match = VERSION_RE.search(body)
    version = match.group(0) if match else None
    if version:
        numbers = tuple(int(item) for item in version.split("."))
        version_relation = (
            "PRECEDES_DOCUMENTED_WING_PATCH" if numbers < DOCUMENTED_WING_PATCH
            else "SAME_OR_NEWER_THAN_DOCUMENTED_WING_PATCH"
        )
    else:
        version_relation = "UNKNOWN"
    return {
        "schema": "betterinstincts.fairy-exception-triage/v1",
        "classification": (
            "FAIRY_CARRY_PROXY_ATTACH_FAILURE" if confirmed
            else "PARTIAL_SIGNATURE" if partial else "UNRELATED_OR_UNSUPPORTED"
        ),
        "zone_restore_stack": "PRESENT" if context and confirmed else "UNVERIFIED",
        "game_version": version,
        "related_ea_patch_comparison": version_relation,
        "specific_mod_attribution": "UNDETERMINED",
        "effect_authority": "NONE",
        "native_repair": "HOLD_FOR_EXACT_BUILD_SOURCE_AND_DISPOSABLE_LAB",
        "proof_ceiling": "USER_SUPPLIED_REPORT_STATIC_TRIAGE_ONLY",
        "next_gate": (
            "READ_ONLY_EA_SOURCE_AND_COMPATIBILITY_REVIEW" if confirmed
            else "OBTAIN_COMPLETE_CURRENT_REPORT" if partial else "NO_MATCH_REVIEW_MANUALLY"
        ),
    }


def triage_path(path: str | Path) -> dict[str, object]:
    return classify_report(_read_selected_file(Path(path)))


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", required=True, help="Explicit local .html, .txt, .xml or report .zip; never auto-discovered")
    args = p.parse_args()
    try:
        result = triage_path(args.input)
    except FairyTriageError as exc:
        print(json.dumps({"schema": "betterinstincts.fairy-exception-triage/v1",
                          "classification": "INPUT_REJECTED", "reason_code": str(exc),
                          "effect_authority": "NONE"}, sort_keys=True))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
