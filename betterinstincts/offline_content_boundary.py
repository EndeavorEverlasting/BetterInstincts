"""Offline-first Sims content boundary; never opens Gallery, Rune, EA, or Tray writers.

Source-only, no network, installation, game input, asset extraction or save reads.
The caller must independently verify any actual Windows/Sims host effects.
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import stat
import zipfile
from pathlib import Path, PurePosixPath
from typing import Mapping

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "contracts" / "offline-content-boundary.v1.json"
MAX_CONTRACT_BYTES = 16_000
SCHEMA = "betterinstincts.offline-content-boundary/v1"
REQUIRED_RED_SCENES = frozenset({
    "gallery_home", "gallery_detail", "marketplace_home", "rune_profile",
    "rune_tab", "ea_connect", "online_store",
})
REQUIRED_RED_CONTROLS = frozenset({
    "live.top_gallery", "gallery.online_tab", "gallery.community_tab",
    "gallery.rune_profile_tab", "rune.tab", "rune.profile", "marketplace.open",
    "ea.connect", "ea.online_login", "store.open", "gallery", "rune",
    "marketplace", "store", "ea gallery", "rune tab",
})
REQUIRED_LOCAL_CONTROLS = frozenset({
    "gallery.my_library_search_field", "gallery.my_library_search_clear",
})
REQUIRED_PREFIXES = frozenset({"online.", "rune.", "account.", "marketplace.", "ea."})
REQUIRED_RED_ROLES = frozenset({
    "open_gallery", "open_online_gallery", "open_gallery_community",
    "open_marketplace", "open_rune", "open_rune_tab", "open_rune_profile",
    "ea_connect", "connect", "connect_online", "online_login",
    "open_online_account", "open_store", "open_online_store", "open_ea_store",
})
SHA256 = re.compile(r"[0-9a-f]{64}\Z")


class OfflineContentError(ValueError):
    """Source or archive rejected before any effect is possible."""


def load_contract(path: Path = CONTRACT) -> dict:
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_CONTRACT_BYTES:
        raise OfflineContentError("OFFLINE_CONTRACT_UNSAFE")
    try:
        cfg = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeError, OSError, ValueError) as exc:
        raise OfflineContentError("OFFLINE_CONTRACT_UNREADABLE") from exc
    if not isinstance(cfg, dict) or cfg.get("schema") != SCHEMA:
        raise OfflineContentError("OFFLINE_CONTRACT_SCHEMA_INVALID")
    for key in ("deny_online_game_navigation", "deny_automatic_network",
                "deny_automatic_download", "deny_automatic_extraction",
                "deny_automatic_install", "never_copy_ea_assets", "never_mutate_saves"):
        if cfg.get(key) is not True:
            raise OfflineContentError("OFFLINE_SAFETY_FLAG_MISSING:" + key)
    for name, required in (
        ("red_zone_scenes", REQUIRED_RED_SCENES),
        ("red_zone_controls", REQUIRED_RED_CONTROLS),
        ("local_controls", REQUIRED_LOCAL_CONTROLS),
        ("red_zone_prefixes", REQUIRED_PREFIXES),
        ("red_zone_roles", REQUIRED_RED_ROLES),
    ):
        raw = cfg.get(name)
        if (not isinstance(raw, list) or not all(isinstance(x, str) for x in raw)
                or not required.issubset(set(raw))):
            raise OfflineContentError("OFFLINE_ROUTING_COVERAGE_LOST:" + name)
    local = {s.strip().casefold() for s in cfg["local_scenes"] + cfg["local_controls"]}
    red = {s.strip().casefold() for s in cfg["red_zone_scenes"] + cfg["red_zone_controls"]}
    prefixes = tuple(s.strip().casefold() for s in cfg["red_zone_prefixes"])
    if local & red or any(item.startswith(prefixes) for item in local):
        raise OfflineContentError("OFFLINE_RED_LOCAL_ALIAS_CONFLICT")
    limits = cfg.get("archive")
    if not isinstance(limits, dict):
        raise OfflineContentError("OFFLINE_ARCHIVE_POLICY_MISSING")
    for key, cap in (("max_file_bytes", 16_000_000),
                     ("max_members", 64),
                     ("max_uncompressed_bytes", 32_000_000),
                     ("max_single_member_bytes", 12_000_000)):
        if type(limits.get(key)) is not int or not 0 < limits[key] <= cap:
            raise OfflineContentError("OFFLINE_ARCHIVE_CAP_INVALID:" + key)
    required = {".trayitem", ".blueprint", ".bpi"}
    if not required.issubset(set(limits.get("required_lot_extensions") or [])):
        raise OfflineContentError("OFFLINE_LOT_REQUIRED_TYPES_WEAKENED")
    if set(limits.get("allowed_lot_extensions") or []) != required:
        raise OfflineContentError("OFFLINE_LOT_TYPES_UNTRUSTED")
    if not {".exe", ".dll", ".bat", ".cmd", ".ps1", ".ts4script", ".package"}.issubset(
        set(limits.get("blocked_extensions") or [])
    ):
        raise OfflineContentError("OFFLINE_EXECUTABLE_BLOCK_MISSING")
    if set(limits.get("allowed_metadata_extensions") or []) - {
        ".txt", ".md", ".png", ".jpg", ".jpeg"
    }:
        raise OfflineContentError("OFFLINE_METADATA_EXECUTION_RISK")
    return cfg


def is_online_red_zone(target_id: str, *, role: str = "",
                       cfg: Mapping | None = None) -> bool:
    """Deny online roles before local IDs; never interpret raw lot search text."""
    cfg = cfg if cfg is not None else load_contract()
    if not isinstance(target_id, str) or not target_id.strip():
        return True
    target = target_id.strip().casefold()
    action = role.strip().casefold() if isinstance(role, str) else ""
    # Caller-supplied role is evidence about the effect; it overrides a
    # misleading benign/local target ID. No online effect may use a local alias.
    if action in cfg["red_zone_roles"]:
        return True
    if (target in cfg["red_zone_scenes"] or target in cfg["red_zone_controls"]
            or any(target.startswith(prefix) for prefix in cfg["red_zone_prefixes"])):
        return True
    if target in cfg["local_controls"] or target in cfg["local_scenes"]:
        return False
    return False


def assess_navigation(target_id: str, *, local_library_verified: bool = False,
                      role: str = "", cfg: Mapping | None = None) -> dict:
    """No return value here grants game click, network or UI automation authority."""
    cfg = cfg if cfg is not None else load_contract()
    if is_online_red_zone(target_id, role=role, cfg=cfg):
        return {"state": "DENY_ONLINE_RED_ZONE", "blocked": True,
                "reason": "ONLINE_CONTENT_RED_ZONE", "execute_allowed": False,
                "network_allowed": False}
    normalized = target_id.strip().casefold()
    if normalized in set(cfg["local_scenes"]) | set(cfg["local_controls"]):
        return {"state": "LOCAL_LIBRARY_ADVISORY_ONLY" if local_library_verified
                else "LOCAL_LIBRARY_REQUIRES_FRESH_PROOF",
                "blocked": not local_library_verified, "execute_allowed": False,
                "network_allowed": False}
    return {"state": "NO_ONLINE_CLASSIFICATION_NOT_A_PERMIT",
            "blocked": False, "execute_allowed": False, "network_allowed": False}

def inspect_tray_archive(path: Path, *, cfg: Mapping | None = None) -> dict:
    """Read only a manually supplied archive; NEVER extract/write game directories."""
    cfg = cfg if cfg is not None else load_contract()
    bound = cfg["archive"]
    path = Path(path)
    if (path.is_symlink() or not path.is_file()
            or path.suffix.lower() != ".zip"
            or path.stat().st_size > bound["max_file_bytes"]):
        raise OfflineContentError("ARCHIVE_PATH_OR_SIZE_UNSAFE")
    # Inspect and hash one bounded immutable byte buffer so an archive replaced
    # mid-inspection cannot produce a receipt mixing two file revisions.
    raw = path.read_bytes()
    if len(raw) > bound["max_file_bytes"]:
        raise OfflineContentError("ARCHIVE_PATH_OR_SIZE_UNSAFE")
    artifacts = []
    seen = set()
    total = 0
    counts = {ext: 0 for ext in bound["required_lot_extensions"]}
    try:
        with zipfile.ZipFile(io.BytesIO(raw), "r") as archive:
            entries = archive.infolist()
            if not entries or len(entries) > bound["max_members"]:
                raise OfflineContentError("ARCHIVE_MEMBER_COUNT_INVALID")
            for entry in entries:
                raw_name = entry.filename
                name = PurePosixPath(raw_name)
                is_directory = entry.is_dir()
                # A ZIP may contain explicit harmless folder records (Lot/).
                # Validate them first, then skip their zero-byte payloads.
                components = raw_name.split("/")
                if is_directory and components[-1] == "":
                    components = components[:-1]
                if (not components or name.is_absolute() or "\\" in raw_name or
                        ":" in raw_name or not name.name or
                        any(piece in {"", ".", ".."} for piece in components)):
                    raise OfflineContentError("ARCHIVE_MEMBER_PATH_UNSAFE")
                mode = entry.external_attr >> 16
                if stat.S_IFMT(mode) == stat.S_IFLNK:
                    raise OfflineContentError("ARCHIVE_SYMLINK_DENIED")
                if is_directory:
                    if entry.file_size != 0 or entry.flag_bits & 1:
                        raise OfflineContentError("ARCHIVE_UNSAFE_DIRECTORY_RECORD")
                    continue
                extension = name.suffix.casefold()
                if extension not in (
                    set(bound["allowed_lot_extensions"]) |
                    set(bound["allowed_metadata_extensions"])
                ):
                    raise OfflineContentError("ARCHIVE_MEMBER_TYPE_DENIED:" + extension)
                # Different directories must not alias the same target Tray filename.
                if name.name.casefold() in seen:
                    raise OfflineContentError("ARCHIVE_DUPLICATE_BASENAME")
                seen.add(name.name.casefold())
                total += entry.file_size
                if (entry.flag_bits & 1 or entry.file_size <= 0 or
                        entry.file_size > bound["max_single_member_bytes"] or
                        total > bound["max_uncompressed_bytes"]):
                    raise OfflineContentError("ARCHIVE_UNSAFE_COMPRESSION_OR_BUDGET")
                # CRC and content hash both require consuming actual bytes.
                digest = hashlib.sha256()
                with archive.open(entry, "r") as stream:
                    while True:
                        chunk = stream.read(65536)
                        if not chunk:
                            break
                        digest.update(chunk)
                if extension in counts:
                    counts[extension] += 1
                artifacts.append({"file": name.name, "type": extension,
                                  "bytes": entry.file_size,
                                  "sha256": digest.hexdigest()})
    except (OSError, zipfile.BadZipFile, RuntimeError, EOFError) as exc:
        raise OfflineContentError("ARCHIVE_CORRUPT_OR_UNREADABLE") from exc
    if counts[".trayitem"] != 1 or counts[".blueprint"] != 1 or counts[".bpi"] < 1:
        raise OfflineContentError("ARCHIVE_NOT_SINGLE_COMPLETE_LOT")
    return {
        "state": "OFFLINE_TRAY_STRUCTURE_VERIFIED",
        "archive_sha256": hashlib.sha256(raw).hexdigest(),
        "contents": artifacts, "lot_component_counts": counts,
        "execute_allowed": False, "import_allowed": False,
        "network_allowed": False, "game_compatibility_proved": False,
        "creator_rights_proved": False,
        "proof_ceiling": cfg["proof_ceiling"],
    }


def assess_lot_source(source: Mapping, *, cfg: Mapping | None = None) -> dict:
    """Rank typed content sources without assuming remote access or EA pack rights."""
    cfg = cfg if cfg is not None else load_contract()
    if not isinstance(source, Mapping) or set(source) != {
        "kind", "source_ref", "verified", "exact_game_build",
        "pack_compatible", "creator_permission",
    }:
        raise OfflineContentError("SOURCE_PROVENANCE_FIELDS_REQUIRED")
    kind, verified = source["kind"], source["verified"]
    if type(verified) is not bool or any(type(source[k]) is not bool for k in
                                         ("pack_compatible", "creator_permission")):
        raise OfflineContentError("SOURCE_PROVENANCE_FLAGS_INVALID")
    if not isinstance(source["source_ref"], str) or not source["source_ref"].strip():
        raise OfflineContentError("SOURCE_REF_REQUIRED")
    if source["exact_game_build"] is not None and not re.fullmatch(
        r"[0-9]+(?:\.[0-9]+){3}", str(source["exact_game_build"])
    ):
        raise OfflineContentError("EXACT_BUILD_INVALID")
    base = {"execute_allowed": False, "network_allowed": False,
            "import_allowed": False, "game_compatibility_proved": False}
    if kind in {"GALLERY_LISTING_ONLY", "UNVERIFIED_EXTERNAL_URL"}:
        return {**base, "state": "NOT_A_LOCAL_ASSET",
                "next": "Require a separate creator-distributed offline Tray archive."}
    if kind == "NATIVE_INSTALLED_RESOURCE":
        return {**base, "state": "READ_ONLY_NATIVE_RESOURCE_INSPECTION"
                if verified and source["exact_game_build"] is not None
                else "NATIVE_SOURCE_UNVERIFIED",
                "priority": 1}
    if kind == "LOCAL_LIBRARY_VISIBLE":
        return {**base, "state": "LOCAL_LIBRARY_VISUALLY_OBSERVED_NOT_ASSET_VERIFIED"
                if verified else "LOCAL_LIBRARY_UNVERIFIED",
                "priority": 2}
    if kind == "LOCAL_TRAY":
        return {**base, "state": "LOCAL_LOT_CANDIDATE"
                if verified and source["pack_compatible"] and
                source["exact_game_build"] is not None else "LOCAL_LOT_UNVERIFIED",
                "priority": 2}
    if kind == "VERIFIED_CREATOR_TRAY":
        return {**base, "state": "STAGE_FOR_OPERATOR_REVIEW"
                if verified and source["pack_compatible"] and
                source["creator_permission"] and source["exact_game_build"] is not None
                else "EXTERNAL_TRAY_UNVERIFIED",
                "priority": 3}
    raise OfflineContentError("UNKNOWN_LOT_SOURCE_CLASS")
