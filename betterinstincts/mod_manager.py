"""Read-only release and coexistence assessment over the existing Mod Lab."""
from __future__ import annotations

from collections import defaultdict
from datetime import date
import hashlib
from pathlib import Path, PurePosixPath
import re
from urllib.parse import urlsplit

SCHEMA = "betterinstincts.mod-manager.catalog/v1"
MAX_HASH_BYTES = 2 * 1024**3
MAX_FILE_BYTES = 64 * 1024**2
MAX_RELEASES = 10_000
SHA = re.compile(r"[a-f0-9]{64}\Z")
BUILD = re.compile(r"[0-9]+(?:\.[0-9]+){3}\Z")


def _digest(value):
    return isinstance(value, str) and SHA.fullmatch(value) is not None


def _source(row, today):
    url = urlsplit(row["source_url"])
    observed = date.fromisoformat(row["observed_on"])
    if url.scheme != "https" or not url.hostname or url.username or url.password or observed > today:
        raise ValueError("INVALID_SOURCE_EVIDENCE")
    return (today - observed).days


def _catalog(catalog, today):
    if catalog.get("schema") != SCHEMA or not isinstance(catalog.get("releases"), list) or len(catalog["releases"]) > MAX_RELEASES:
        raise ValueError("INVALID_CATALOG")
    releases = {}
    latest = {}
    for row in catalog["releases"]:
        key = (row["mod_id"], row["version"])
        hashes = row["sha256"]
        if (not all(isinstance(x, str) and x.strip() for x in key)
                or key in releases or not isinstance(hashes, list) or not hashes
                or not all(_digest(x) for x in hashes) or len(set(hashes)) != len(hashes)):
            raise ValueError("INVALID_RELEASE_IDENTITY")
        _source(row, today)
        for dep in row.get("requires", []):
            if not isinstance(dep["mod_id"], str) or not dep["mod_id"] or not isinstance(dep["versions"], list) or not dep["versions"] or not all(isinstance(x, str) and x for x in dep["versions"]):
                raise ValueError("INVALID_DEPENDENCY")
        for claim in row.get("game_claims", []):
            if not BUILD.fullmatch(claim["build"]) or claim["platform"] not in {"windows", "mac"} or claim["status"] not in {"compatible", "incompatible"} or not isinstance(claim["packs"], list) or not all(isinstance(x, str) and x for x in claim["packs"]):
                raise ValueError("INVALID_GAME_CLAIM")
            _source(claim, today)
        if row.get("latest_observed") is True:
            if key[0] in latest:
                raise ValueError("AMBIGUOUS_LATEST_RELEASE")
            latest[key[0]] = key
        releases[key] = row
    combinations = []
    claims = catalog.get("coexistence_claims", [])
    if not isinstance(claims, list) or len(claims) > MAX_RELEASES:
        raise ValueError("INVALID_COEXISTENCE_CLAIMS")
    for claim in claims:
        scope = claim["scope"]
        members = claim["members"]
        if scope not in {"pair", "configuration"} or not isinstance(members, list) or len(members) < 2 or (scope == "pair" and len(members) != 2):
            raise ValueError("INVALID_COEXISTENCE_SCOPE")
        identities = set()
        for member in members:
            key = (member["mod_id"], member["version"])
            if key not in releases or key in identities or set(member["sha256"]) != set(releases[key]["sha256"]):
                raise ValueError("INVALID_COEXISTENCE_IDENTITY")
            identities.add(key)
        if len({m for m, _ in identities}) != len(identities):
            raise ValueError("AMBIGUOUS_COEXISTENCE_MEMBERS")
        if not BUILD.fullmatch(claim["build"]) or claim["platform"] not in {"windows", "mac"} or claim["status"] not in {"compatible", "incompatible"} or not isinstance(claim["packs"], list) or not all(isinstance(x, str) and x for x in claim["packs"]):
            raise ValueError("INVALID_COEXISTENCE_CONTEXT")
        _source(claim, today)
        combinations.append((frozenset(identities), claim))
    return releases, latest, combinations


def fingerprint_inventory(root, inventory):
    """Enrich the existing scan, not a second directory crawler; fail closed on drift."""
    supplied = Path(root)
    def linked(path):
        return path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction())
    if supplied.name.casefold() != "mods" or not supplied.is_dir() or linked(supplied):
        raise ValueError("INVALID_MODS_ROOT")
    base = supplied.resolve(strict=True)
    remaining = MAX_HASH_BYTES
    items = []
    for original in inventory["items"]:
        item = dict(original)
        item["sha256"] = None
        relative = PurePosixPath(item["path"])
        if relative.is_absolute() or ".." in relative.parts or "\\" in str(relative) or ":" in str(relative):
            raise ValueError("INVALID_INVENTORY_PATH")
        path = base.joinpath(*relative.parts)
        try:
            if any(linked(p) for p in (path, *path.parents) if p != base and p.is_relative_to(base)) or not path.is_file() or not path.resolve(strict=True).is_relative_to(base):
                raise ValueError("LINK_OR_NON_FILE")
            before = path.stat()
            if before.st_size != item["bytes"] or before.st_size > min(remaining, MAX_FILE_BYTES):
                raise ValueError("HASH_BUDGET_OR_SIZE_DRIFT")
            h = hashlib.sha256()
            with path.open("rb") as stream:
                left = before.st_size
                while left:
                    chunk = stream.read(min(left, 1024**2))
                    if not chunk:
                        raise ValueError("FILE_CHANGED")
                    h.update(chunk)
                    left -= len(chunk)
                    remaining -= len(chunk)
                if stream.read(1):
                    raise ValueError("FILE_CHANGED")
            after = path.stat()
            if (before.st_size, before.st_mtime_ns, before.st_ino) != (after.st_size, after.st_mtime_ns, after.st_ino):
                raise ValueError("FILE_CHANGED")
            item["sha256"] = h.hexdigest()
        except (OSError, ValueError):
            item["issues"] = [*item.get("issues", []), "FINGERPRINT_UNAVAILABLE"]
        items.append(item)
    return {**inventory, "items": items}


def assess(inventory, catalog, *, build, platform, packs, as_of, max_age_days=30, focus_mod_id="betterinstincts"):
    """Publisher claims and structural overlap are advisory, never game proof."""
    today = date.fromisoformat(as_of)
    if not BUILD.fullmatch(build) or platform not in {"windows", "mac"} or not 1 <= max_age_days <= 365 or not isinstance(packs, (list, tuple)) or not all(isinstance(p, str) and p for p in packs):
        raise ValueError("INVALID_CONTEXT")
    releases, latest, combinations = _catalog(catalog, today)
    by_hash = defaultdict(list)
    keys = defaultdict(set)
    incomplete = bool(inventory.get("findings"))
    for item in inventory["items"]:
        if _digest(item.get("sha256")):
            by_hash[item["sha256"]].append(item["path"])
        else:
            incomplete = True
        index = item.get("package_index")
        if item.get("issues") or (item["kind"] == "package" and (not index or index.get("truncated") or index.get("issues"))):
            incomplete = True
        for resource in (index or {}).get("resources", []):
            keys[(resource["type"], resource["group"], resource["instance"])].add(item["path"])
    matched = {key: row for key, row in releases.items() if set(row["sha256"]).issubset(by_hash)}
    hash_owners = defaultdict(set)
    mod_versions = defaultdict(set)
    for key, row in matched.items():
        mod_versions[key[0]].add(key[1])
        for digest in row["sha256"]:
            hash_owners[digest].add(key)
    known = {key for key, row in matched.items() if len(mod_versions[key[0]]) == 1 and all(len(hash_owners[h]) == 1 and len(by_hash[h]) == 1 for h in row["sha256"])}
    rows = []
    for key in sorted(matched):
        row = matched[key]
        fresh = _source(row, today) <= max_age_days
        status = "IDENTIFIED" if key in known else "AMBIGUOUS"
        claims = [c for c in row.get("game_claims", []) if c["build"] == build and c["platform"] == platform and set(c["packs"]).issubset(packs) and _source(c, today) <= max_age_days]
        values = {c["status"] for c in claims}
        game = "CATALOG_CLAIM_" + next(iter(values)).upper() if status == "IDENTIFIED" and fresh and len(values) == 1 else "UNKNOWN"
        deps = []
        for dep in row.get("requires", []):
            present = sorted(v for m, v in known if m == dep["mod_id"])
            result = "SATISFIED" if len(present) == 1 and present[0] in dep["versions"] else "NOT_VERIFIED"
            deps.append({"mod_id": dep["mod_id"], "allowed_versions": dep["versions"], "observed_versions": present, "status": result})
        newest = latest.get(key[0])
        update = "UNKNOWN"
        if status == "IDENTIFIED" and fresh and newest and _source(releases[newest], today) <= max_age_days:
            update = "LATEST_OBSERVED" if newest == key else "DIFFERENT_RELEASE_AVAILABLE"
        rows.append({"mod_id": key[0], "installed_version": key[1], "identity": status, "catalog_evidence_age_days": _source(row, today), "source_url": row["source_url"], "game_claim": game, "dependencies": deps, "update": update, "latest_observed_version": newest[1] if newest else None, "files": sorted(p for h in row["sha256"] for p in by_hash[h])})
    unknown = sorted(item["path"] for item in inventory["items"] if item.get("sha256") not in hash_owners or not any(k in known for k in hash_owners[item["sha256"]]))
    partial = sorted([{"mod_id": k[0], "version": k[1]} for k, row in releases.items() if k not in matched and set(row["sha256"]).intersection(by_hash)], key=lambda x:(x["mod_id"],x["version"]))
    overlaps = [{"tgi": list(k), "providers": sorted(v)} for k,v in sorted(keys.items()) if len(v)>1]
    applicable = defaultdict(list)
    for members, claim in combinations:
        if (members.issubset(known) and claim["build"] == build and claim["platform"] == platform
                and set(claim["packs"]) == set(packs) and _source(claim, today) <= max_age_days
                and (claim["scope"] == "pair" or (members == known and not incomplete and not unknown and not partial))):
            applicable[(claim["scope"], members)].append(claim)
    def claim_status(claims):
        values = {c["status"] for c in claims}
        if len(values) > 1:
            return "CONTRADICTORY_CLAIMS"
        return "CATALOG_CLAIM_" + next(iter(values)).upper() if values else "UNKNOWN"
    focus = [k for k in known if k[0] == focus_mod_id]
    pairs = []
    if len(focus) == 1:
        for other in sorted(known - set(focus)):
            claims = applicable.get(("pair", frozenset([focus[0], other])), [])
            pairs.append({"mod_id": other[0], "version": other[1], "status": claim_status(claims), "sources": sorted({c["source_url"] for c in claims})})
    whole = applicable.get(("configuration", frozenset(known)), [])
    incompatible = any(claim_status(c) in {"CATALOG_CLAIM_INCOMPATIBLE", "CONTRADICTORY_CLAIMS"} for c in applicable.values())
    return {"schema": "betterinstincts.mod-manager.report/v1", "context": {"build": build,"platform": platform,"packs": sorted(set(packs)),"as_of": as_of}, "releases": rows, "unknown_files": unknown,"partial_releases": partial,"resource_overlap_candidates": overlaps,"module_overlap_candidates": inventory.get("module_overlap_candidates", []),"inventory_incomplete": incomplete,"focus_mod_id": focus_mod_id, "pair_assessments": pairs, "configuration_claim": claim_status(whole), "configuration_sources": sorted({c["source_url"] for c in whole}), "coexistence": "REVIEW_REQUIRED" if incompatible or incomplete or unknown or partial or overlaps or inventory.get("module_overlap_candidates") or any(r["game_claim"] != "CATALOG_CLAIM_COMPATIBLE" or any(d["status"] != "SATISFIED" for d in r["dependencies"]) for r in rows) else "NO_STATIC_BLOCKER_OBSERVED", "gameplay_certified": False,"mutation_authorized": False,"claim_provenance": "OPERATOR_SUPPLIED_CATALOG_NOT_INDEPENDENTLY_VERIFIED", "scan_atomic": False}


def compare_reports(previous, current):
    """Compare identity observations, not installation/removal actions."""
    for report in (previous, current):
        if report.get("schema") != "betterinstincts.mod-manager.report/v1":
            raise ValueError("INVALID_REPORT_SCHEMA")
    def identified(report):
        return {row["mod_id"]: row["installed_version"] for row in report["releases"] if row["identity"] == "IDENTIFIED"}
    old, new = identified(previous), identified(current)
    return [{"mod_id": k, "previously_identified": old.get(k), "currently_identified": new.get(k)}
            for k in sorted(old.keys() | new.keys()) if old.get(k) != new.get(k)]


def scan(root, catalog, **context):
    from betterinstincts.modlab import inspect_mods_root
    return assess(fingerprint_inventory(root, inspect_mods_root(root)), catalog, **context)
