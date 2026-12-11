"""BIMM local, explicit-root, reversible mod lifecycle. Never touches Sims saves.

Offline/std-lib only. Publisher claims and static analysis are NOT Sims certification.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import uuid
import zipfile

from betterinstincts.compatibility import VERSION_RE

STATE_SCHEMA = "betterinstincts.bimm.state/v1"
RELEASE_SCHEMA = "betterinstincts.bimm.release/v1"
MAX_INPUT_BYTES = 64 * 1024 * 1024
MAX_FILES = 32
MAX_JSON_BYTES = 1024 * 1024
MOD_ID = re.compile(r"[a-z0-9][a-z0-9_-]{1,63}\Z")
RELEASE_ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._+-]{0,63}\Z")
FILE_NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.+() -]{0,149}\.(?:package|ts4script)\Z", re.I)
DIGEST = re.compile(r"[0-9a-f]{64}\Z")
MANAGED_NAME = "BIMM"


class BIMMError(ValueError):
    """Fail-closed mutation refusal; contains no user-private file contents."""


def _linked(path: Path) -> bool:
    return path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction())


def _safe_path(path: str | Path) -> Path:
    raw = Path(path)
    if not raw.is_absolute():
        raise BIMMError("ABSOLUTE_PATH_REQUIRED")
    path = raw.absolute()
    if any(_linked(parent) for parent in (path, *path.parents) if parent.exists()):
        raise BIMMError("LINKED_PATH_DENIED")
    return path


def _validate_id(value: str, pattern: re.Pattern, code: str) -> str:
    if not isinstance(value, str) or not pattern.fullmatch(value) or value.upper().split(".")[0] in {
        "CON", "PRN", "AUX", "NUL", "COM1", "LPT1"
    }:
        raise BIMMError(code)
    return value


def _hash(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _json_read(path: Path) -> dict:
    if _linked(path) or not path.is_file() or path.stat().st_size > MAX_JSON_BYTES:
        raise BIMMError("UNSAFE_OR_OVERSIZE_MANIFEST")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeError, ValueError, OSError) as exc:
        raise BIMMError("INVALID_JSON") from exc
    if not isinstance(data, dict):
        raise BIMMError("INVALID_JSON_OBJECT")
    return data


def _json_write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if _linked(path) or _linked(path.parent):
        raise BIMMError("UNSAFE_WRITE_PATH")
    fd, name = tempfile.mkstemp(prefix=".bimm-json-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if Path(name).exists():
            Path(name).unlink()


def publisher_sources() -> list[dict]:
    """Auditable discover-only defaults, never implicit available downloads."""
    path = Path(__file__).resolve().parent.parent / "catalog" / "bimm-sources.v1.json"
    catalog = _json_read(path)
    if catalog.get("schema") != "betterinstincts.bimm.sources/v1":
        raise BIMMError("INVALID_SOURCE_CATALOG")
    return list(catalog["sources"])


class BIMM:
    """All writing requires selected roots, explicit stopped-game acknowledgment."""

    def __init__(self, mods_root: str | Path, library_root: str | Path,
                 game_build: str, platform: str = "windows", packs=()):
        self.mods = _safe_path(mods_root)
        self.library = _safe_path(library_root)
        if not self.mods.is_dir() or self.mods.name.casefold() != "mods":
            raise BIMMError("EXPLICIT_MODS_DIRECTORY_REQUIRED")
        if self.library == self.mods or self.library in self.mods.parents or self.mods in self.library.parents:
            raise BIMMError("LIBRARY_MUST_BE_SEPARATE_FROM_MODS")
        if not isinstance(game_build, str) or not VERSION_RE.fullmatch(game_build):
            raise BIMMError("EXACT_FOUR_FIELD_GAME_BUILD_REQUIRED")
        if platform not in {"windows", "mac"}:
            raise BIMMError("UNSUPPORTED_PLATFORM")
        self.build = game_build
        self.platform = platform
        self.packs = tuple(sorted(set(packs)))
        self.managed = self.mods / MANAGED_NAME

    def _init_store(self):
        _safe_path(self.library)
        self.library.mkdir(parents=True, exist_ok=True)
        for name in ("releases", "history"):
            d = self.library / name
            if _linked(d):
                raise BIMMError("LINKED_LIBRARY_NODE")
            d.mkdir(exist_ok=True)
        if self.library.stat().st_dev != self.mods.stat().st_dev:
            raise BIMMError("ATOMIC_INSTALL_REQUIRES_SAME_FILESYSTEM")

    def _default(self):
        return {"schema": STATE_SCHEMA, "mods_root": str(self.mods),
                "installed": {}, "auto_enabled": False, "pins": {}}

    def _state(self, *, permit_journal: bool = False) -> dict:
        if not permit_journal and (self.library / "active-transaction.json").exists():
            raise BIMMError("UNFINISHED_TRANSACTION_RECOVERY_REQUIRED")
        file = self.library / "state.json"
        state = _json_read(file) if file.exists() else self._default()
        if (state.get("schema") != STATE_SCHEMA
                or state.get("mods_root") != str(self.mods)
                or not isinstance(state.get("installed"), dict)
                or not isinstance(state.get("pins"), dict)
                or type(state.get("auto_enabled")) is not bool):
            raise BIMMError("STATE_IDENTITY_OR_SCHEMA_MISMATCH")
        return state

    def _release_dir(self, mod_id, version):
        _validate_id(mod_id, MOD_ID, "INVALID_MOD_ID")
        _validate_id(version, RELEASE_ID, "INVALID_RELEASE_VERSION")
        path = self.library / "releases" / mod_id / version
        if any(_linked(x) for x in (path, path.parent, path.parent.parent) if x.exists()):
            raise BIMMError("LINKED_RELEASE_PATH")
        return path

    def _release(self, mod_id, version, *, verify=True):
        root = self._release_dir(mod_id, version)
        row = _json_read(root / "manifest.json")
        if (row.get("schema") != RELEASE_SCHEMA or row.get("mod_id") != mod_id
                or row.get("version") != version or not isinstance(row.get("files"), list)
                or not (1 <= len(row["files"]) <= MAX_FILES)):
            raise BIMMError("INVALID_RELEASE_MANIFEST")
        names = set()
        for entry in row["files"]:
            name, digest = entry.get("name"), entry.get("sha256")
            _validate_id(name, FILE_NAME, "UNSAFE_RELEASE_FILE_NAME")
            if name.casefold() in names or not isinstance(digest, str) or not DIGEST.fullmatch(digest):
                raise BIMMError("DUPLICATE_OR_UNVERIFIED_FILE")
            names.add(name.casefold())
            path = root / "files" / name
            if _linked(path) or not path.is_file() or path.stat().st_size > MAX_INPUT_BYTES:
                raise BIMMError("RELEASE_FILE_MISSING_OR_UNSAFE")
            if verify and _hash(path) != digest:
                raise BIMMError("RELEASE_HASH_CHANGED")
        if not isinstance(row.get("builds"), list) or not all(
                isinstance(b, str) and VERSION_RE.fullmatch(b) for b in row["builds"]):
            raise BIMMError("INVALID_RELEASE_BUILD_SET")
        if not isinstance(row.get("packs", []), list):
            raise BIMMError("INVALID_RELEASE_PACKS")
        if not isinstance(row.get("requires", []), list):
            raise BIMMError("INVALID_RELEASE_DEPENDENCIES")
        return row

    def import_release(self, mod_id: str, version: str, file_paths,
                       *, builds=(), packs=(), requires=()) -> dict:
        """User-provided local files only. No network, Git execution or game writes."""
        root = self._release_dir(mod_id, version)
        paths = [Path(p).absolute() for p in file_paths]
        if not 1 <= len(paths) <= MAX_FILES:
            raise BIMMError("INVALID_RELEASE_FILE_COUNT")
        if not isinstance(builds, (list, tuple)) or any(not VERSION_RE.fullmatch(b) for b in builds):
            raise BIMMError("INVALID_DECLARED_BUILDS")
        for dep in requires:
            if not isinstance(dep, dict) or "mod_id" not in dep or "versions" not in dep:
                raise BIMMError("INVALID_DEPENDENCY")
            _validate_id(dep["mod_id"], MOD_ID, "INVALID_DEPENDENCY_MOD")
            if not isinstance(dep["versions"], list) or not dep["versions"]:
                raise BIMMError("INVALID_DEPENDENCY_VERSIONS")
            for v in dep["versions"]:
                _validate_id(v, RELEASE_ID, "INVALID_DEPENDENCY_VERSION")
        self._init_store()
        root.parent.mkdir(parents=True, exist_ok=True)
        if root.exists() or _linked(root):
            raise BIMMError("RELEASE_ALREADY_EXISTS_NO_OVERWRITE")
        tmp = Path(tempfile.mkdtemp(prefix=".bimm-import-", dir=root.parent))
        try:
            dest = tmp / "files"
            dest.mkdir()
            seen = set()
            entries = []
            for source in paths:
                _safe_path(source)
                _validate_id(source.name, FILE_NAME, "INVALID_SOURCE_FILE_NAME")
                if source.name.casefold() in seen or not source.is_file():
                    raise BIMMError("DUPLICATE_OR_NONFILE_SOURCE")
                seen.add(source.name.casefold())
                if source.stat().st_size > MAX_INPUT_BYTES:
                    raise BIMMError("SOURCE_FILE_TOO_LARGE")
                if source.suffix.casefold() == ".package":
                    with source.open("rb") as stream:
                        if stream.read(4) != b"DBPF":
                            raise BIMMError("NOT_A_DBPF_PACKAGE")
                else:
                    if not zipfile.is_zipfile(source):
                        raise BIMMError("NOT_A_TS4SCRIPT_ARCHIVE")
                    with zipfile.ZipFile(source) as archive:
                        if len(archive.infolist()) > 2000:
                            raise BIMMError("SCRIPT_ARCHIVE_ENTRY_BUDGET")
                        if any(".." in Path(n.filename.replace("\\", "/")).parts
                               or n.filename.startswith(("/", "\\")) for n in archive.infolist()):
                            raise BIMMError("SCRIPT_ARCHIVE_PATH_UNSAFE")
                target = dest / source.name
                shutil.copyfile(source, target)
                if _hash(target) != _hash(source):
                    raise BIMMError("COPY_VERIFICATION_FAILED")
                entries.append({"name": source.name, "sha256": _hash(target),
                                "bytes": target.stat().st_size})
            data = {"schema": RELEASE_SCHEMA, "mod_id": mod_id, "version": version,
                    "builds": sorted(set(builds)), "packs": sorted(set(packs)),
                    "requires": list(requires), "files": entries,
                    "source": "USER_IMPORTED_LOCAL_FILES_NOT_PUBLISHER_VERIFIED"}
            _json_write(tmp / "manifest.json", data)
            os.rename(tmp, root)
            return data
        finally:
            if tmp.exists():
                shutil.rmtree(tmp)

    def list_releases(self) -> list[dict]:
        root = self.library / "releases"
        if not root.exists():
            return []
        results = []
        for mod_root in sorted(root.iterdir()):
            if _linked(mod_root) or not mod_root.is_dir():
                raise BIMMError("UNSAFE_RELEASE_TREE")
            for release_root in sorted(mod_root.iterdir()):
                if _linked(release_root) or not release_root.is_dir():
                    raise BIMMError("UNSAFE_RELEASE_TREE")
                results.append(self._release(mod_root.name, release_root.name))
        return results

    @staticmethod
    def _target(mod_id: str, name: str) -> str:
        _validate_id(mod_id, MOD_ID, "INVALID_MOD_ID")
        _validate_id(name, FILE_NAME, "UNSAFE_TARGET")
        return mod_id + "__" + name

    def _expected(self, installed: dict):
        files = {}
        for mod_id, version in installed.items():
            release = self._release(mod_id, version)
            for row in release["files"]:
                name = self._target(mod_id, row["name"])
                if name.casefold() in (n.casefold() for n in files):
                    raise BIMMError("TARGET_COLLISION")
                files[name] = row["sha256"]
        return files

    def _verify_managed(self, installed: dict):
        expected = self._expected(installed)
        if _linked(self.managed):
            raise BIMMError("LINKED_MANAGED_FOLDER")
        if not self.managed.exists():
            if expected:
                raise BIMMError("INSTALLED_FOLDER_MISSING")
            return
        if not self.managed.is_dir():
            raise BIMMError("MANAGED_FOLDER_NOT_DIRECTORY")
        actual = {}
        for path in self.managed.iterdir():
            if _linked(path) or not path.is_file():
                raise BIMMError("FOREIGN_OR_LINKED_MANAGED_CONTENT")
            actual[path.name] = _hash(path)
        if actual != expected:
            raise BIMMError("MANAGED_CONTENT_DRIFT_NO_OVERWRITE")

    def _admit(self, desired: dict, *, automatic: bool, allow_unknown: bool):
        for mod_id, version in desired.items():
            release = self._release(mod_id, version)
            if release["builds"] and self.build not in release["builds"]:
                raise BIMMError("RELEASE_INCOMPATIBLE_EXACT_GAME_BUILD")
            if self.build not in release["builds"] and (automatic or not allow_unknown):
                raise BIMMError("GAME_BUILD_CLAIM_UNKNOWN_ACK_REQUIRED")
            if not set(release.get("packs", [])).issubset(self.packs):
                raise BIMMError("REQUIRED_PACKS_MISSING")
            for dep in release.get("requires", []):
                if desired.get(dep["mod_id"]) not in dep["versions"]:
                    raise BIMMError("REQUIRED_DEPENDENCY_NOT_SATISFIED")
        self._expected(desired)

    def preview(self, mod_id: str, version: str | None, *, allow_unknown=False):
        state = self._state()
        desired = {k: v["version"] for k, v in state["installed"].items()}
        _validate_id(mod_id, MOD_ID, "INVALID_MOD_ID")
        if version is None:
            desired.pop(mod_id, None)
        else:
            _validate_id(version, RELEASE_ID, "INVALID_RELEASE_VERSION")
            desired[mod_id] = version
        self._admit(desired, automatic=False, allow_unknown=allow_unknown)
        return {"status": "PREVIEW_ONLY", "game_build": self.build,
                "current": {k: v["version"] for k, v in state["installed"].items()},
                "proposed": desired, "files": self._expected(desired),
                "game_stopped": "REQUIRED_USER_ATTESTATION_NOT_OBSERVED"}

    def _apply(self, desired: dict, *, game_stopped: bool, automatic=False, allow_unknown=False):
        if game_stopped is not True:
            raise BIMMError("GAME_STOPPED_ACK_REQUIRED")
        self._init_store()
        state = self._state()
        previous = {k: v["version"] for k, v in state["installed"].items()}
        self._admit(desired, automatic=automatic, allow_unknown=allow_unknown)
        self._verify_managed(previous)
        if desired == previous:
            return {"status": "NO_CHANGE", "installed": previous}
        tx = uuid.uuid4().hex
        snapshot = self.library / "history" / tx
        snapshot.mkdir()
        _json_write(snapshot / "previous-state.json", state)
        stage = self.library / (".bimm-stage-" + tx)
        stage.mkdir()
        for mod_id, version in sorted(desired.items()):
            root = self._release_dir(mod_id, version)
            release = self._release(mod_id, version)
            for member in release["files"]:
                name = self._target(mod_id, member["name"])
                shutil.copyfile(root / "files" / member["name"], stage / name)
                if _hash(stage / name) != member["sha256"]:
                    raise BIMMError("STAGE_HASH_MISMATCH")
        next_state = {**state, "installed": {k: {"version": v} for k, v in desired.items()}}
        # The archive remains outside Mods, on the same filesystem. No duplicate
        # enabled .package files are staged in the game's Mods directory.
        journal = self.library / "active-transaction.json"
        _json_write(journal, {"tx": tx, "previous_managed_exists": self.managed.exists()})
        try:
            if self.managed.exists():
                os.rename(self.managed, snapshot / "managed")
            os.rename(stage, self.managed)
            _json_write(self.library / "state.json", next_state)
            self._verify_managed(desired)
            journal.unlink()
        except Exception:
            # Preserve failed candidate, and restore the exact prior managed set.
            self.recover(game_stopped=True)
            raise
        return {"status": "APPLIED_WITH_RECOVERABLE_SNAPSHOT", "transaction": tx,
                "installed": desired, "gameplay_certified": False}

    def recover(self, *, game_stopped: bool):
        if game_stopped is not True:
            raise BIMMError("GAME_STOPPED_ACK_REQUIRED")
        journal = self.library / "active-transaction.json"
        if not journal.exists():
            return {"status": "NO_RECOVERY_NEEDED"}
        row = _json_read(journal)
        tx = row.get("tx")
        if not isinstance(tx, str) or not re.fullmatch(r"[0-9a-f]{32}", tx):
            raise BIMMError("INVALID_TRANSACTION_JOURNAL")
        snapshot = self.library / "history" / tx
        previous = _json_read(snapshot / "previous-state.json")
        prior = {k: v["version"] for k, v in previous["installed"].items()}
        archived = snapshot / "managed"
        if archived.exists():
            if self.managed.exists():
                os.rename(self.managed, snapshot / "aborted-candidate")
            os.rename(archived, self.managed)
        elif not row.get("previous_managed_exists") and self.managed.exists():
            os.rename(self.managed, snapshot / "aborted-candidate")
        self._verify_managed(prior)
        _json_write(self.library / "state.json", previous)
        journal.unlink()
        return {"status": "PREVIOUS_MANAGED_STATE_RESTORED", "installed": prior}

    def plan_profile(self, changes: dict, *, allow_unknown=False) -> dict:
        """Assess a multi-mod cohort before any install/uninstall operation."""
        if not isinstance(changes, dict) or not changes or len(changes) > 100:
            raise BIMMError("INVALID_PROFILE_CHANGESET")
        state = self._state()
        desired = {k: v["version"] for k, v in state["installed"].items()}
        for mod_id, version in changes.items():
            _validate_id(mod_id, MOD_ID, "INVALID_MOD_ID")
            if version is None:
                desired.pop(mod_id, None)
            else:
                _validate_id(version, RELEASE_ID, "INVALID_RELEASE_VERSION")
                desired[mod_id] = version
        self._admit(desired, automatic=False, allow_unknown=allow_unknown)
        return {"status": "COHORT_PREVIEW_ONLY", "game_build": self.build,
                "before": {k: v["version"] for k, v in state["installed"].items()},
                "after": desired, "files": self._expected(desired)}

    def apply_profile(self, changes: dict, *, game_stopped=False, allow_unknown=False):
        """Install a dependency-coherent set in one reversible directory swap."""
        plan = self.plan_profile(changes, allow_unknown=allow_unknown)
        return self._apply(plan["after"], game_stopped=game_stopped,
                           allow_unknown=allow_unknown)

    def install(self, mod_id, version, *, game_stopped=False, allow_unknown=False):
        _validate_id(mod_id, MOD_ID, "INVALID_MOD_ID")
        _validate_id(version, RELEASE_ID, "INVALID_RELEASE_VERSION")
        state = self._state()
        desired = {k: v["version"] for k, v in state["installed"].items()}
        desired[mod_id] = version
        return self._apply(desired, game_stopped=game_stopped, allow_unknown=allow_unknown)

    def uninstall(self, mod_id, *, game_stopped=False):
        _validate_id(mod_id, MOD_ID, "INVALID_MOD_ID")
        state = self._state()
        desired = {k: v["version"] for k, v in state["installed"].items()}
        desired.pop(mod_id, None)
        return self._apply(desired, game_stopped=game_stopped, allow_unknown=True)

    def set_auto(self, enabled: bool):
        if type(enabled) is not bool:
            raise BIMMError("AUTO_REQUIRES_EXPLICIT_BOOLEAN")
        self._init_store()
        state = self._state()
        state["auto_enabled"] = enabled
        _json_write(self.library / "state.json", state)
        return {"status": "AUTO_OPT_IN_CHANGED", "enabled": enabled}

    def pin(self, mod_id, version):
        """Exact game-build pin with immutable release identity. No auto grant."""
        release = self._release(mod_id, version)
        if self.build not in release["builds"]:
            raise BIMMError("CANNOT_PIN_UNKNOWN_GAME_BUILD")
        self._init_store()
        state = self._state()
        key = self.platform + ":" + self.build + ":" + mod_id
        identity = hashlib.sha256(json.dumps(release, sort_keys=True).encode()).hexdigest()
        state["pins"][key] = {"version": version, "identity": identity}
        _json_write(self.library / "state.json", state)
        return {"status": "PIN_RECORDED_NO_INSTALL", "key": key, "version": version}

    def reconcile(self, *, game_stopped=False):
        state = self._state()
        if state["auto_enabled"] is not True:
            raise BIMMError("AUTOMATION_NOT_OPTED_IN")
        desired = {k: v["version"] for k, v in state["installed"].items()}
        prefix = self.platform + ":" + self.build + ":"
        for key, pin in state["pins"].items():
            if not key.startswith(prefix):
                continue
            mod_id = key[len(prefix):]
            release = self._release(mod_id, pin["version"])
            identity = hashlib.sha256(json.dumps(release, sort_keys=True).encode()).hexdigest()
            if identity != pin["identity"]:
                raise BIMMError("PINNED_RELEASE_IDENTITY_CHANGED")
            desired[mod_id] = pin["version"]
        if not state["pins"] or not any(k.startswith(prefix) for k in state["pins"]):
            raise BIMMError("NO_APPROVED_EXACT_BUILD_PINS")
        return self._apply(desired, game_stopped=game_stopped, automatic=True)


def github_repository_releases(mod_id: str) -> dict:
    """Opt-in, bounded, read-only release metadata for curated GitHub repos.

    Never downloads archive assets or treats GitHub release tags as Sims builds.
    The player must independently verify a mod's actual compatible build.
    """
    from urllib.parse import urlsplit
    from urllib.request import Request, urlopen

    _validate_id(mod_id, MOD_ID, "INVALID_MOD_ID")
    seed = next((r for r in publisher_sources() if r["id"] == mod_id), None)
    if not seed or not seed.get("repo_url"):
        raise BIMMError("NO_REGISTERED_GITHUB_REPOSITORY")
    repo = urlsplit(seed["repo_url"])
    parts = repo.path.strip("/").split("/")
    if (repo.scheme != "https" or repo.netloc != "github.com"
            or repo.query or repo.fragment or len(parts) != 2
            or any(not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", part) for part in parts)):
        raise BIMMError("UNSAFE_REPOSITORY_REFERENCE")
    endpoint = "https://api.github.com/repos/" + "/".join(parts) + "/releases?per_page=15"
    request = Request(endpoint, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "BetterInstincts-BIMM-metadata-only/1.0"
    })
    try:
        with urlopen(request, timeout=8) as response:
            final = urlsplit(response.geturl())
            if final.scheme != "https" or final.netloc != "api.github.com":
                raise BIMMError("UNEXPECTED_REPOSITORY_METADATA_REDIRECT")
            raw = response.read(1024 * 1024 + 1)
        if len(raw) > 1024 * 1024:
            raise BIMMError("REPOSITORY_METADATA_TOO_LARGE")
        releases = json.loads(raw)
    except (OSError, ValueError, UnicodeError) as exc:
        raise BIMMError("REPOSITORY_METADATA_UNAVAILABLE") from exc
    if not isinstance(releases, list):
        raise BIMMError("UNEXPECTED_REPOSITORY_METADATA")
    result = []
    for item in releases[:15]:
        if not isinstance(item, dict) or not isinstance(item.get("tag_name"), str):
            continue
        assets = []
        incoming = item.get("assets", [])
        if not isinstance(incoming, list):
            continue
        for a in incoming[:50]:
            if not isinstance(a, dict):
                continue
            name = a.get("name")
            if not isinstance(name, str) or len(name) > 160:
                continue
            digest = a.get("digest")
            digest = digest if (isinstance(digest, str) and
                                re.fullmatch(r"sha256:[0-9a-f]{64}", digest)) else None
            assets.append({"name": name, "size": a.get("size"),
                           "digest": digest, "download_authorized": False})
        result.append({"tag": item["tag_name"][:128],
                       "published_at": item.get("published_at"),
                       "prerelease": bool(item.get("prerelease")),
                       "assets": assets,
                       "compatible_game_build": None})
    return {"mod_id": mod_id, "repository": seed["repo_url"], "releases": result,
            "status": "RELEASE_METADATA_ONLY_NOT_PATCH_OR_INSTALL_PROOF",
            "mutation_authorized": False}
