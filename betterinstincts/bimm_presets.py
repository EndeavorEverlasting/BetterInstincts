"""Named BIMM mod-cohort presets: immutable local snapshots, guarded restore.

Only writes player-requested JSON under the explicit BIMM library. Restores
delegate to the existing rollback-safe BIMM.apply_profile implementation.
No game, save, foreign Mods, network or background effects.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from betterinstincts.bimm import (
    BIMM, BIMMError, MOD_ID, RELEASE_ID, _json_read, _linked,
    _safe_path, _validate_id
)
from betterinstincts.bimm_planner import MAX_MODS, dependency_graph, _current

SCHEMA = "betterinstincts.bimm.preset/v1"
MAX_PROFILES = 100


def _name(name):
    return _validate_id(name, MOD_ID, "INVALID_PRESET_NAME")


def _identity(record):
    return hashlib.sha256(json.dumps(record, sort_keys=True,
                                     separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()


def _root(manager: BIMM):
    path = _safe_path(manager.library / "profiles")
    if path.exists() and (_linked(path) or not path.is_dir()):
        raise BIMMError("UNSAFE_PRESET_DIRECTORY")
    return path


def _path(manager, name):
    return _root(manager) / (_name(name) + ".json")


def _scope(manager):
    return hashlib.sha256(str(manager.mods).encode("utf-8")).hexdigest()


def _validate(manager, name):
    path = _path(manager, name)
    if not path.exists() or _linked(path):
        raise BIMMError("PRESET_NOT_FOUND_OR_LINKED")
    data = _json_read(path)
    if (set(data) != {"schema", "name", "mods_root_digest", "game_build",
                      "platform", "packs", "releases"}
            or data["schema"] != SCHEMA or data["name"] != name
            or data["mods_root_digest"] != _scope(manager)
            or data["platform"] not in {"windows", "mac"}
            or not isinstance(data["packs"], list)
            or not isinstance(data["releases"], dict)
            or len(data["releases"]) > MAX_MODS):
        raise BIMMError("INVALID_PRESET_SCHEMA_OR_SCOPE")
    selected = {}
    for mod_id, info in data["releases"].items():
        _validate_id(mod_id, MOD_ID, "INVALID_PRESET_MOD_ID")
        if not isinstance(info, dict) or set(info) != {"version", "manifest_sha256"}:
            raise BIMMError("INVALID_PRESET_RELEASE_RECORD")
        version = _validate_id(info["version"], RELEASE_ID, "INVALID_PRESET_RELEASE")
        record = manager._release(mod_id, version)
        if _identity(record) != info["manifest_sha256"]:
            raise BIMMError("PRESET_RELEASE_IDENTITY_DRIFT")
        selected[mod_id] = version
    return data, selected


def create_preset(manager: BIMM, name: str):
    """One immutable, user-requested local file. Exclusive create, no overwrite."""
    name = _name(name)
    before = _current(manager)  # Current installed SHA readback and journal hold.
    if len(before) > MAX_MODS:
        raise BIMMError("PRESET_MOD_BUDGET_EXCEEDED")
    root = _root(manager)
    path = root / (name + ".json")
    if path.exists() or _linked(path):
        raise BIMMError("PRESET_ALREADY_EXISTS_NO_OVERWRITE")
    releases = {}
    for mod_id, version in sorted(before.items()):
        releases[mod_id] = {"version": version,
                            "manifest_sha256": _identity(manager._release(mod_id, version))}
    data = {"schema": SCHEMA, "name": name, "mods_root_digest": _scope(manager),
            "game_build": manager.build, "platform": manager.platform,
            "packs": sorted(manager.packs), "releases": releases}
    manager._init_store()
    root.mkdir(exist_ok=True)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError as exc:
        raise BIMMError("PRESET_ALREADY_EXISTS_NO_OVERWRITE") from exc
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(data, stream, sort_keys=True, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    return {"status": "PRESET_SAVED_LOCAL_ONLY", "name": name,
            "mods": len(releases), "game_build": manager.build,
            "restore_authorized": False, "gameplay_certified": False}


def list_presets(manager: BIMM):
    root = _root(manager)
    if not root.exists():
        return []
    files = sorted(root.iterdir())
    if len(files) > MAX_PROFILES:
        raise BIMMError("PRESET_INVENTORY_BUDGET_EXCEEDED")
    entries = []
    for path in files:
        if (_linked(path) or not path.is_file() or path.suffix != ".json"):
            raise BIMMError("UNSAFE_OR_FOREIGN_PRESET_ENTRY")
        data, versions = _validate(manager, path.stem)
        entries.append({"name": data["name"], "game_build": data["game_build"],
                        "platform": data["platform"], "packs": data["packs"],
                        "mod_count": len(versions), "snapshot_status":
                        "LOCAL_RELEASE_MANIFESTS_VERIFIED_NOT_GAME_CERTIFIED"})
    return entries


def preview_preset(manager: BIMM, name: str):
    """Validate entire saved set before suggesting any further user action."""
    data, desired = _validate(manager, _name(name))
    if data["game_build"] != manager.build or data["platform"] != manager.platform:
        raise BIMMError("PRESET_EXACT_BUILD_OR_PLATFORM_CHANGED")
    if sorted(data["packs"]) != sorted(manager.packs):
        raise BIMMError("PRESET_PACK_CONTEXT_CHANGED")
    before = _current(manager)
    changes = {mod_id: release for mod_id, release in desired.items()
               if before.get(mod_id) != release}
    changes.update({mod_id: None for mod_id in before if mod_id not in desired})
    graph = dependency_graph(manager, selections=changes)
    if graph["blockers"] or graph["warnings"]:
        raise BIMMError("PRESET_GRAPH_NOT_SAFE_TO_RESTORE")
    manager._admit(desired, automatic=False, allow_unknown=False)
    return {"status": "PLAYER_PREVIEW_REQUIRED", "name": name,
            "before": before, "desired": desired, "changes": changes,
            "graph": graph, "game_stopped": "NOT_OBSERVED",
            "mutation_authorized": False, "gameplay_certified": False}


def restore_preset(manager: BIMM, name: str, *, game_stopped=False):
    """Only after explicit player attestation, use the established transaction."""
    if game_stopped is not True:
        raise BIMMError("GAME_STOPPED_ACK_REQUIRED")
    plan = preview_preset(manager, name)
    if not plan["changes"]:
        return {"status": "NO_CHANGE", "name": plan["name"],
                "installed": plan["desired"], "gameplay_certified": False}
    result = manager.apply_profile(plan["changes"], game_stopped=True)
    return {"status": result["status"], "name": plan["name"],
            "transaction": result.get("transaction"), "installed": result["installed"],
            "gameplay_certified": False}
