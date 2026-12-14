"""BIMM Mod Health: bounded, read-only evidence over the canonical Mod Lab.

No game, save, system, network, remediation, or external-provider mutation.
Third-party user-imported advice is always separate from local observations.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date
import json
import os
from pathlib import Path, PurePosixPath
import re
from urllib.parse import urlsplit

from betterinstincts.bimm import BIMM, BIMMError
from betterinstincts.modlab import MAX_FILES, inspect_mods_root
from betterinstincts.mod_manager import fingerprint_inventory

SCHEMA = "betterinstincts.bimm.health/v1"
EXTERNAL_SCHEMA = "betterinstincts.bimm.external-health/v1"
MAX_EXTRA_FILES = 10_000
MAX_RESOURCES = 200_000
MAX_EXTERNAL_BYTES = 1024 * 1024
MAX_EXTERNAL_ENTRIES = 1000
MAX_NOTICES = 500
ARCHIVES = {".zip", ".7z", ".rar"}
ALLOWED_EXTERNAL = {
    "outdated", "broken", "obsolete", "incompatible", "duplicate",
    "missing_requirement", "up_to_date", "unknown", "not_tracked"
}
VERSION = re.compile(r"[0-9]+(?:\.[0-9]+){3}\Z")


class ModHealthError(ValueError):
    pass


def _linked(path: Path) -> bool:
    return path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction())


def _finding(code, severity, scope, path=None, *, evidence="LOCAL_OBSERVATION", detail="", action="Review manually"):
    return {"code": code, "severity": severity, "scope": scope,
            "path": path, "evidence": evidence,
            "detail": detail, "suggested_action": action,
            "changes_authorized": False}


def _relative_path(value) -> str:
    if not isinstance(value, str) or len(value) > 400 or not value or "\\" in value or ":" in value:
        raise ModHealthError("INVALID_EXTERNAL_RELATIVE_PATH")
    parts = PurePosixPath(value)
    if not parts.parts or parts.is_absolute() or str(parts) != value or any(p in {"..", ".", ""} for p in parts.parts):
        raise ModHealthError("INVALID_EXTERNAL_RELATIVE_PATH")
    return str(parts)


def import_external_health_report(path: str | Path, *, today: date | None = None) -> dict:
    """Explicitly selected normalized JSON; no network or provider identity claim.

    This is NOT a parser for PlumbBuddy or Mod Hound native export formats.
    """
    selected = Path(path)
    if _linked(selected) or not selected.is_file() or selected.stat().st_size > MAX_EXTERNAL_BYTES:
        raise ModHealthError("UNSAFE_OR_OVERSIZE_EXTERNAL_REPORT")
    with selected.open("rb") as stream:
        blob = stream.read(MAX_EXTERNAL_BYTES + 1)
    if len(blob) > MAX_EXTERNAL_BYTES:
        raise ModHealthError("EXTERNAL_REPORT_BUDGET_EXCEEDED")
    try:
        data = json.loads(blob)
    except (ValueError, UnicodeError) as exc:
        raise ModHealthError("INVALID_EXTERNAL_JSON") from exc
    if not isinstance(data, dict) or data.get("schema") != EXTERNAL_SCHEMA:
        raise ModHealthError("EXTERNAL_ADAPTER_SCHEMA_MISMATCH")
    source = data.get("source_name")
    if not isinstance(source, str) or not 1 <= len(source) <= 80:
        raise ModHealthError("INVALID_EXTERNAL_SOURCE_NAME")
    observed = data.get("observed_on")
    try:
        parsed_date = date.fromisoformat(observed)
    except (TypeError, ValueError) as exc:
        raise ModHealthError("INVALID_EXTERNAL_OBSERVATION_DATE") from exc
    now = date.today() if today is None else today
    if parsed_date > now:
        raise ModHealthError("FUTURE_EXTERNAL_OBSERVATION")
    entries = data.get("entries")
    if not isinstance(entries, list) or len(entries) > MAX_EXTERNAL_ENTRIES:
        raise ModHealthError("INVALID_EXTERNAL_ENTRY_COUNT")
    sanitized = []
    for row in entries:
        if not isinstance(row, dict) or row.get("status") not in ALLOWED_EXTERNAL:
            raise ModHealthError("INVALID_EXTERNAL_STATUS")
        mod_id = row.get("mod_id")
        if mod_id is not None and (not isinstance(mod_id, str) or not 1 <= len(mod_id) <= 100):
            raise ModHealthError("INVALID_EXTERNAL_MOD_ID")
        path_name = row.get("path")
        if path_name is not None:
            path_name = _relative_path(path_name)
        url = row.get("source_url")
        if url is not None:
            if not isinstance(url, str) or len(url) > 500:
                raise ModHealthError("INVALID_EXTERNAL_SOURCE_URL")
            parts = urlsplit(url)
            if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
                raise ModHealthError("INVALID_EXTERNAL_SOURCE_URL")
        build = row.get("game_build")
        if build is not None and (not isinstance(build, str) or not VERSION.fullmatch(build)):
            raise ModHealthError("INVALID_EXTERNAL_GAME_BUILD")
        note = row.get("note", "")
        if not isinstance(note, str) or len(note) > 500:
            raise ModHealthError("INVALID_EXTERNAL_NOTE")
        sanitized.append({
            "mod_id": mod_id, "path": path_name, "status": row["status"],
            "game_build": build, "note": note, "source_url": url,
            "evidence": "UNVERIFIED_USER_SUPPLIED_EXTERNAL_CLAIM",
            "changes_authorized": False,
        })
    return {
        "status": "UNVERIFIED_EXTERNAL_ADVICE",
        "source_name": source,
        "observed_on": observed,
        "age_days": (now - parsed_date).days,
        "stale": (now - parsed_date).days > 30,
        "entries": sanitized,
        "automated_remediation_authorized": False,
    }


def _extra_file_findings(mods: Path) -> tuple[list[dict], bool, int]:
    """Second bounded pass only for unsupported archives ignored by Mod Lab."""
    findings = []
    examined = 0
    incomplete = False

    def onerror(_exc):
        nonlocal incomplete
        incomplete = True

    for parent, dirs, files in os.walk(mods, topdown=True, followlinks=False, onerror=onerror):
        root = Path(parent)
        for folder in dirs[:]:
            if _linked(root / folder):
                dirs.remove(folder)
                incomplete = True
        dirs.sort(key=str.casefold)
        for name in sorted(files, key=str.casefold):
            examined += 1
            if examined > MAX_EXTRA_FILES:
                return findings, True, examined
            path = root / name
            if _linked(path):
                incomplete = True
                continue
            if path.suffix.casefold() in ARCHIVES:
                findings.append(_finding(
                    "ARCHIVE_IN_MODS", "warning", "file", path.relative_to(mods).as_posix(),
                    detail="Compressed archive present; this is not a playable .package/.ts4script.",
                    action="Inspect the publisher instructions; extract/install manually outside BIMM only if appropriate."))
    return findings, incomplete, examined


def inspect_health(app: BIMM, *, external_report: str | Path | None = None,
                   better_exceptions_report: str | Path | None = None,
                   max_files: int = MAX_FILES, today: date | None = None) -> dict:
    """Audit existing Mods inventory plus narrowly scoped archive check.

    No files are created, edited, renamed, removed or sent to a provider.
    """
    if not isinstance(app, BIMM):
        raise ModHealthError("BIMM_CONTEXT_REQUIRED")
    if not isinstance(max_files, int) or isinstance(max_files, bool) or not 1 <= max_files <= MAX_FILES:
        raise ModHealthError("INVALID_FILE_BUDGET")
    inventory = fingerprint_inventory(
        app.mods, inspect_mods_root(app.mods, max_files=max_files))
    findings = []
    incomplete = bool(inventory.get("findings"))
    seen = defaultdict(list)
    resources = defaultdict(set)
    resource_count = 0
    hash_qualified = 0

    for item in inventory["items"]:
        path = item["path"]
        if not isinstance(path, str):
            raise ModHealthError("CORRUPT_MODLAB_INVENTORY")
        digest = item.get("sha256")
        if digest:
            hash_qualified += 1
            seen[digest].append(path)
        else:
            incomplete = True
            findings.append(_finding(
                "FILE_HASH_UNAVAILABLE", "warning", "file", path,
                detail="Cannot establish stable file identity within bounded read-only scan.",
                action="Re-scan after checking unreadable files or file-size limits."))
        for code in sorted(set(item.get("issues", []))):
            severity = "error" if code in {"INVALID_PACKAGE_MAGIC", "INVALID_SCRIPT_ARCHIVE",
                                           "INVALID_PACKAGE_INDEX"} else "warning"
            findings.append(_finding(
                "MODLAB_" + str(code), severity, "file", path,
                detail="Canonical Mod Lab parser or script-placement finding.",
                action="Inspect this file and its original publisher installation instructions."))
            if code in {"INVALID_PACKAGE_MAGIC", "INVALID_SCRIPT_ARCHIVE", "ZIP_ENTRY_BUDGET_EXCEEDED",
                        "SCRIPT_ARCHIVE_SIZE_BUDGET_EXCEEDED", "MODULE_BUDGET_EXCEEDED",
                        "FILE_UNREADABLE"}:
                incomplete = True
        if item["kind"] == "script" and len(PurePosixPath(path).parts) > 2:
            # Mod Lab may already flag this; typed finding adds a specific action.
            findings.append(_finding(
                "SCRIPT_NESTED_TOO_DEEP", "warning", "file", path,
                detail="Scripts are conventionally placed in Mods or one subfolder.",
                action="Check the creator's prescribed script installation depth."))
        if item["kind"] == "package" and len(PurePosixPath(path).parts) > 6:
            findings.append(_finding(
                "PACKAGE_NESTED_TOO_DEEP_CANDIDATE", "warning", "file", path,
                evidence="CONVENTION_DEPENDS_ON_RESOURCE_CFG",
                detail="Default package resource depth may not include this folder.",
                action="Check your actual Resource.cfg paths and the author's installation guide."))
        index = item.get("package_index") or {}
        if index.get("truncated") or index.get("issues"):
            incomplete = True
            findings.append(_finding(
                "PACKAGE_INDEX_INCOMPLETE", "warning", "file", path,
                detail="DBPF index was partial, truncated, or contained parsing findings.",
                action="Do not draw a clean conflict conclusion until the index is complete."))
        for resource in index.get("resources", []):
            resource_count += 1
            if resource_count > MAX_RESOURCES:
                incomplete = True
                break
            try:
                key = (resource["type"], resource["group"], resource["instance"])
            except (KeyError, TypeError):
                incomplete = True
                continue
            resources[key].add(path)
        if resource_count > MAX_RESOURCES:
            break

    if resource_count > MAX_RESOURCES:
        findings.append(_finding(
            "RESOURCE_INDEX_BUDGET_EXCEEDED", "warning", "inventory",
            detail="Resource conflict collection stopped at a bounded maximum.",
            action="Review a smaller, explicit Mods subset; do not infer no conflicts."))
    for digest, paths in sorted(seen.items()):
        if len(paths) > 1:
            findings.append(_finding(
                "DUPLICATE_FILE_CONTENT", "warning", "file-set",
                detail="SHA-256-identical installed mod files: " + ", ".join(sorted(paths)[:8]),
                evidence="CONTENT_HASH_MATCH_NOT_GAME_CONFLICT_PROOF",
                action="Review duplicates and their publisher provenance; BIMM will not delete anything."))
    for key, paths in resources.items():
        if len(paths) > 1:
            findings.append(_finding(
                "RESOURCE_TGI_OVERLAP_CANDIDATE", "warning", "resource-set",
                detail="One DBPF resource TGI is indexed in " + ", ".join(sorted(paths)[:8]),
                evidence="STATIC_INDEX_OVERLAP_NOT_TUNING_CONFLICT_PROOF",
                action="Inspect the tuning/resource types and exact patch before deciding."))
    for row in inventory.get("module_overlap_candidates", []):
        findings.append(_finding(
            "SCRIPT_MODULE_OVERLAP_CANDIDATE", "warning", "module-set",
            detail=str(row.get("module", "unknown")) + ": " +
                   ", ".join(sorted(row.get("providers", []))[:8]),
            evidence="ARCHIVE_FILENAME_OVERLAP_NOT_IMPORT_CONFLICT_PROOF",
            action="Review module ownership and actual loaded script behavior."))

    extra, extra_incomplete, extras_seen = _extra_file_findings(app.mods)
    incomplete = incomplete or extra_incomplete
    findings.extend(extra)
    for row in inventory.get("findings", []):
        incomplete = True
        findings.append(_finding(
            "INVENTORY_" + str(row.get("code", "UNKNOWN")), "warning", "file",
            row.get("path"), detail="A linked, unreadable, or nonstandard item was excluded.",
            action="Review the excluded item before making a compatibility claim."))

    try:
        state = app._state()
    except (BIMMError, OSError, ValueError):
        incomplete = True
        findings.append(_finding(
            "BIMM_STATE_UNVERIFIABLE", "error", "managed",
            detail="Current BIMM state is unavailable, inconsistent, or has a pending transaction.",
            action="Do not install/switch; resolve the exact state or recover an interrupted transaction."))
    else:
        installed = {k: v.get("version") for k, v in state.get("installed", {}).items()
                     if isinstance(v, dict)}
        if len(installed) != len(state.get("installed", {})):
            incomplete = True
            findings.append(_finding(
                "BIMM_STATE_FORMAT_INVALID", "error", "managed",
                detail="Installed version record does not match the expected schema.",
                action="Do not mutate this profile until it is independently recovered."))
        try:
            app._verify_managed(installed)
        except (BIMMError, OSError, ValueError):
            incomplete = True
            findings.append(_finding(
                "BIMM_MANAGED_HASH_OR_OWNERSHIP_DRIFT", "error", "managed",
                detail="Managed install does not match its locally recorded exact file identity.",
                action="Do not overwrite; use BIMM recovery/owner-approved reconciliation only."))
        for mod_id, version in sorted(installed.items()):
            try:
                release = app._release(mod_id, version)
            except (BIMMError, OSError, ValueError, TypeError):
                incomplete = True
                findings.append(_finding(
                    "BIMM_RELEASE_UNVERIFIED", "error", "managed",
                    detail="Stored release cannot be independently matched for " + str(mod_id),
                    action="Hold version changes; inspect the immutable library and journal."))
                continue
            if release["builds"] and app.build not in release["builds"]:
                findings.append(_finding(
                    "EXACT_GAME_BUILD_INCOMPATIBLE", "error", "managed",
                    detail=mod_id + " " + version + " does not list the selected game build.",
                    action="Select a release whose publisher-verified build includes this patch."))
            elif app.build not in release["builds"]:
                findings.append(_finding(
                    "EXACT_GAME_BUILD_UNVERIFIED", "warning", "managed",
                    detail=mod_id + " " + version + " has no exact-build evidence.",
                    action="Obtain creator confirmation and run controlled game trials."))
            for missing_pack in sorted(set(release.get("packs", [])) - set(app.packs)):
                findings.append(_finding(
                    "REQUIRED_PACK_MISSING", "warning", "managed",
                    detail=mod_id + " requires " + missing_pack + " in selected pack context.",
                    action="Verify actual enabled packs before selecting this mod."))
            for dependency in release.get("requires", []):
                if installed.get(dependency["mod_id"]) not in dependency["versions"]:
                    findings.append(_finding(
                        "REQUIRED_MOD_VERSION_MISSING", "warning", "managed",
                        detail=mod_id + " requires " + dependency["mod_id"] +
                               " in " + ", ".join(dependency["versions"][:8]),
                        action="Use a dependency-coherent manual cohort preview."))

    if incomplete:
        findings.append(_finding(
            "SCAN_COVERAGE_INCOMPLETE", "warning", "inventory",
            detail="Some paths, hashes, indexes, or BIMM state could not be confirmed.",
            action="Resolve partial coverage before evaluating whole-mod-set safety."))
    if len(findings) > MAX_NOTICES:
        dropped = len(findings) - MAX_NOTICES
        findings = findings[:MAX_NOTICES]
        findings.append(_finding(
            "FINDING_BUDGET_TRUNCATED", "warning", "inventory",
            detail=str(dropped) + " additional findings not listed.",
            action="Review a smaller explicit Mods set to investigate full results."))
        incomplete = True

    external = (
        import_external_health_report(external_report, today=today)
        if external_report is not None else
        {"status": "NOT_PROVIDED", "entries": [], "automated_remediation_authorized": False})
    local_count = len(findings)
    from betterinstincts.bimm_better_exceptions import evaluate_better_exceptions
    better_exceptions = evaluate_better_exceptions(
        inventory, report_path=better_exceptions_report, selected_game_build=app.build)
    return {
        "schema": SCHEMA,
        "context": {"game_build": app.build, "platform": app.platform, "packs": list(app.packs)},
        "local": {
            "status": "REVIEW_REQUIRED" if findings else "NO_STATIC_FINDINGS_NOT_GAME_CERTIFIED",
            "inventory_complete": not incomplete,
            "files_indexed": len(inventory["items"]),
            "files_hashed": hash_qualified,
            "other_files_examined": extras_seen,
            "counts": {severity: sum(f["severity"] == severity for f in findings)
                       for severity in ("error", "warning", "info")},
            "findings": findings,
            "findings_total": local_count,
        },
        "external": external,
        "better_exceptions": better_exceptions,
        "proof_ceiling": "BOUNDED_READ_ONLY_LOCAL_CANDIDATES_AND_UNVERIFIED_EXTERNAL_ADVICE",
        "scan_atomic": False,
        "gameplay_certified": False, "mutation_authorized": False,
    }
