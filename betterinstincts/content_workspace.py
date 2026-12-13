"""Profile-isolated Sims custom-content staging with no writes to the game.

An explicit source is inspected and copied into a content-addressed, private
workspace. The installed Sims Tray/Mods/save directories are never modified.
Settings/profile identity is reused from installation_profiles, not forked.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import tempfile

from betterinstincts.installation_profiles import PROFILE_ID, view
from betterinstincts.lot_artifact_intake import inspect, LotArtifactError, MAX_INPUT

SCHEMA = "betterinstincts.content-workspace-index/v1"
REPO = Path(__file__).resolve().parents[1]
SHA = re.compile(r"^[0-9a-f]{64}$")
MAX_ENTRIES = 1000
MAX_INDEX_BYTES = 1024 * 1024


class ContentWorkspaceError(ValueError):
    pass


def workspace_root(*, platform: str | None = None, home: Path | None = None,
                   environment: dict[str, str] | None = None) -> Path:
    platform = sys.platform if platform is None else platform
    home = Path.home() if home is None else Path(home)
    env = os.environ if environment is None else environment
    if not home.is_absolute():
        raise ContentWorkspaceError("WORKSPACE_HOME_MUST_BE_ABSOLUTE")
    if platform == "win32":
        base = env.get("LOCALAPPDATA")
        if not base or not Path(base).is_absolute():
            raise ContentWorkspaceError("WORKSPACE_LOCALAPPDATA_REQUIRED")
        return Path(base) / "BetterInstincts" / "content"
    if platform.startswith("linux"):
        base = Path(env.get("XDG_DATA_HOME", str(home / ".local" / "share")))
        if not base.is_absolute():
            raise ContentWorkspaceError("WORKSPACE_XDG_DATA_HOME_REQUIRED")
        return base / "betterinstincts" / "content"
    if platform == "darwin":
        return home / "Library" / "Application Support" / "BetterInstincts" / "content"
    raise ContentWorkspaceError("WORKSPACE_UNSUPPORTED_PLATFORM")


def _validate_root(root: Path) -> Path:
    root = Path(root).expanduser()
    if not root.is_absolute():
        raise ContentWorkspaceError("WORKSPACE_ROOT_NOT_ABSOLUTE")
    if root.is_symlink():
        raise ContentWorkspaceError("WORKSPACE_SYMLINK_FORBIDDEN")
    resolved = root.resolve()
    if resolved == REPO or REPO in resolved.parents:
        raise ContentWorkspaceError("REPO_WORKTREE_NOT_CONTENT_STORAGE")
    parts = [x.casefold() for x in resolved.parts]
    if "electronic arts" in parts and "the sims 4" in parts:
        raise ContentWorkspaceError("EA_GAME_DATA_NOT_WORKSPACE")
    for part in (root, *root.parents):
        if part.is_symlink():
            raise ContentWorkspaceError("WORKSPACE_SYMLINK_PARENT_FORBIDDEN")
    return root


def profile_path(profile_id: str, *, settings_file: Path | None = None,
                 root: Path | None = None) -> Path:
    if not isinstance(profile_id, str) or not PROFILE_ID.fullmatch(profile_id):
        raise ContentWorkspaceError("WORKSPACE_PROFILE_ID_INVALID")
    # Reuse existing operator profile selection and settings authority.
    view(settings_file, profile_id=profile_id)
    top = _validate_root(workspace_root() if root is None else Path(root))
    return top / "profiles" / profile_id


def _empty(profile_id: str) -> dict:
    return {"schema": SCHEMA, "profile_id": profile_id, "revision": 0, "objects": []}


def _read_index(path: Path, profile_id: str) -> dict:
    if path.is_symlink():
        raise ContentWorkspaceError("WORKSPACE_INDEX_SYMLINK")
    if not path.exists():
        return _empty(profile_id)
    if not path.is_file() or path.stat().st_size > MAX_INDEX_BYTES:
        raise ContentWorkspaceError("WORKSPACE_INDEX_SIZE_OR_KIND")
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as exc:
        raise ContentWorkspaceError("WORKSPACE_INDEX_MALFORMED") from exc
    if (not isinstance(doc, dict) or set(doc) != {"schema", "profile_id", "revision", "objects"}
            or doc["schema"] != SCHEMA or doc["profile_id"] != profile_id
            or type(doc["revision"]) is not int or doc["revision"] < 0
            or not isinstance(doc["objects"], list) or len(doc["objects"]) > MAX_ENTRIES):
        raise ContentWorkspaceError("WORKSPACE_INDEX_SCHEMA_INVALID")
    digests = set()
    for item in doc["objects"]:
        if not isinstance(item, dict) or set(item) != {"sha256", "filename", "bytes", "bundle_status"}:
            raise ContentWorkspaceError("WORKSPACE_OBJECT_ENTRY_INVALID")
        digest = item["sha256"]
        if not isinstance(digest, str) or not SHA.fullmatch(digest) or digest in digests:
            raise ContentWorkspaceError("WORKSPACE_OBJECT_DIGEST_INVALID")
        digests.add(digest)
        if (not isinstance(item["filename"], str) or
                not re.fullmatch(r"[0-9a-f]{64}\.(?:zip|blueprint|trayitem|bpi|package|ts4script|room|rmi)", item["filename"])
                or not item["filename"].startswith(digest + ".") or
                type(item["bytes"]) is not int or not 0 < item["bytes"] <= MAX_INPUT or
                not isinstance(item["bundle_status"], str)):
            raise ContentWorkspaceError("WORKSPACE_OBJECT_ENTRY_INVALID")
    return doc


def view_workspace(profile_id: str, *, settings_file: Path | None = None,
                   root: Path | None = None) -> dict:
    home = profile_path(profile_id, settings_file=settings_file, root=root)
    document = _read_index(home / "index.v1.json", profile_id)
    return {**document, "state": "READ_ONLY_STAGED_PROFILE",
            "sims_folder_modified": False, "cloud_sync_state": "NOT_REQUESTED",
            "proof_ceiling": "PRIVATE_STAGING_NOT_SIM_INSTALL_OR_DRIVE_SYNC"}


def _copy_verify(source: Path, target: Path, expected: str, length: int) -> None:
    if source.is_symlink():
        raise ContentWorkspaceError("STAGE_SOURCE_SYMLINK")
    if target.is_symlink():
        raise ContentWorkspaceError("STAGE_DEST_SYMLINK")
    if target.exists():
        if not target.is_file() or target.stat().st_size != length:
            raise ContentWorkspaceError("STAGE_EXISTING_OBJECT_COLLISION")
        with target.open("rb") as f:
            h = hashlib.sha256()
            for block in iter(lambda: f.read(1024 * 1024), b""):
                h.update(block)
        if h.hexdigest() != expected:
            raise ContentWorkspaceError("STAGE_EXISTING_OBJECT_HASH_COLLISION")
        return
    tmp = target.parent / (".incoming-" + expected[:16] + "-" + str(os.getpid()))
    if tmp.exists() or tmp.is_symlink():
        raise ContentWorkspaceError("STAGE_TEMP_COLLISION")
    opened = False
    try:
        fd = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        opened = True
        with os.fdopen(fd, "wb") as dest, source.open("rb") as inp:
            h = hashlib.sha256()
            total = 0
            for block in iter(lambda: inp.read(1024 * 1024), b""):
                total += len(block)
                if total > MAX_INPUT:
                    raise ContentWorkspaceError("STAGE_SOURCE_GREW_BEYOND_BUDGET")
                h.update(block)
                dest.write(block)
            dest.flush()
            os.fsync(dest.fileno())
        if total != length or h.hexdigest() != expected:
            raise ContentWorkspaceError("STAGE_SOURCE_CHANGED_AFTER_INSPECTION")
        if target.exists() or target.is_symlink():
            raise ContentWorkspaceError("STAGE_DEST_COLLISION")
        os.replace(tmp, target)
    finally:
        if opened and tmp.exists():
            # Only unlink the uniquely created, still-temporary file on failure.
            tmp.unlink()


def stage_artifact(source: str | Path, *, profile_id: str,
                   settings_file: Path | None = None, root: Path | None = None,
                   apply: bool = False, expected_revision: int | None = None) -> dict:
    """Stage one explicit FILE into a profile; directories require a user ZIP first."""
    source = Path(source).expanduser()
    if source.is_dir():
        raise ContentWorkspaceError("STAGE_DIRECTORY_ZIP_FIRST")
    report = inspect(source)
    home = profile_path(profile_id, settings_file=settings_file, root=root)
    if not apply:
        return {"state": "DRY_RUN", "profile_id": profile_id,
                "source_sha256": report["source_sha256"],
                "bundle_status": report["bundle_status"],
                "will_write_to": "PROFILE_CONTENT_ADD_ONLY",
                "sims_modified": False, "drive_modified": False}
    if source.is_symlink():
        raise ContentWorkspaceError("STAGE_SOURCE_SYMLINK")
    top = _validate_root(workspace_root() if root is None else Path(root))
    # Validate each component BEFORE creation: mkdir(exist_ok=True) follows an
    # existing profile symlink and must not become an out-of-worktree write.
    objects = home / "objects"
    for child in (top, home.parent, home, objects):
        if child.is_symlink():
            raise ContentWorkspaceError("WORKSPACE_SYMLINK_PARENT_FORBIDDEN")
    home.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if home.parent.is_symlink():
        raise ContentWorkspaceError("WORKSPACE_SYMLINK_PARENT_FORBIDDEN")
    home.mkdir(parents=True, exist_ok=True, mode=0o700)
    if home.is_symlink():
        raise ContentWorkspaceError("WORKSPACE_SYMLINK_PARENT_FORBIDDEN")
    objects.mkdir(parents=True, exist_ok=True, mode=0o700)
    _validate_root(top)
    for child in (home.parent, home, objects):
        if child.is_symlink():
            raise ContentWorkspaceError("WORKSPACE_SYMLINK_PARENT_FORBIDDEN")
    lock = home / ".index.lock"
    if lock.is_symlink():
        raise ContentWorkspaceError("WORKSPACE_LOCK_SYMLINK")
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:
        raise ContentWorkspaceError("WORKSPACE_WRITER_BUSY") from exc
    try:
        os.close(fd)
        path = home / "index.v1.json"
        current = _read_index(path, profile_id)
        if expected_revision is not None and current["revision"] != expected_revision:
            raise ContentWorkspaceError("WORKSPACE_EXPECTED_REVISION_CONFLICT")
        digest = report["source_sha256"]
        suffix = source.suffix.lower().lstrip(".")
        filename = digest + "." + suffix
        already = next((x for x in current["objects"] if x["sha256"] == digest), None)
        if already is not None and already["filename"] != filename:
            raise ContentWorkspaceError("WORKSPACE_CONTENT_ID_COLLISION")
        _copy_verify(source, objects / filename, digest, source.stat().st_size)
        if already is None:
            if len(current["objects"]) >= MAX_ENTRIES:
                raise ContentWorkspaceError("WORKSPACE_PROFILE_ENTRY_LIMIT")
            current["objects"].append({"sha256": digest, "filename": filename,
                                       "bytes": source.stat().st_size,
                                       "bundle_status": report["bundle_status"]})
            current["revision"] += 1
            data = (json.dumps(current, sort_keys=True, indent=2) + "\n").encode("utf-8")
            if len(data) > MAX_INDEX_BYTES:
                raise ContentWorkspaceError("WORKSPACE_INDEX_BUDGET")
            fd, name = tempfile.mkstemp(prefix=".index-", suffix=".tmp", dir=home)
            try:
                with os.fdopen(fd, "wb") as out:
                    if os.name != "nt":
                        os.chmod(name, stat.S_IRUSR | stat.S_IWUSR)
                    out.write(data)
                    out.flush()
                    os.fsync(out.fileno())
                os.replace(name, path)
            finally:
                if os.path.exists(name):
                    os.unlink(name)
        return {"state": "STAGED_VERIFIED_LOCAL_ONLY", "profile_id": profile_id,
                "source_sha256": digest, "manifest_revision": current["revision"],
                "filename": filename, "sims_modified": False,
                "drive_modified": False, "cloud_sync_state": "NOT_REQUESTED"}
    finally:
        lock.unlink(missing_ok=True)
