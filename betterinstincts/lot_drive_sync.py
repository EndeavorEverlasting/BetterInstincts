"""Explicit, credential-injected Google Drive provider for private lot artifacts.

Remote synchronization is OFF until an operator invokes it. This is a
create-only, readback-verified transport: no remote overwrite/delete, no
Google token persistence, no EA game/Tray writes, no background worker.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen

from betterinstincts.content_workspace import (
    ContentWorkspaceError, profile_path, view_workspace, _validate_root,
)
from betterinstincts.lot_artifact_intake import MAX_INPUT

DRIVE_ID = re.compile(r"^[A-Za-z0-9_-]{10,128}$")
SHA = re.compile(r"^[0-9a-f]{64}$")
FILENAME = re.compile(r"^[0-9a-f]{64}\.(?:zip|blueprint|trayitem|bpi|package|ts4script|room|rmi)$")
API = "https://www.googleapis.com/drive/v3/files"
UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"


class LotDriveSyncError(ValueError):
    pass


def _check_remote(item: dict) -> None:
    if not isinstance(item, dict) or not isinstance(item.get("name"), str):
        raise LotDriveSyncError("REMOTE_ENTRY_INVALID")
    if not FILENAME.fullmatch(item["name"]):
        raise LotDriveSyncError("REMOTE_FILENAME_UNEXPECTED")
    if not isinstance(item.get("id"), str) or not DRIVE_ID.fullmatch(item["id"]):
        raise LotDriveSyncError("REMOTE_ID_INVALID")


def plan_sync(local_index: dict, remote_entries: list[dict]) -> dict:
    """Pure conflict-aware plan, no remote IO, no account or game access."""
    if (not isinstance(local_index, dict)
            or local_index.get("schema") != "betterinstincts.content-workspace-index/v1"
            or not isinstance(local_index.get("objects"), list)
            or not isinstance(remote_entries, list) or len(remote_entries) > 2000):
        raise LotDriveSyncError("SYNC_PLAN_INPUT_INVALID")
    remote: dict[str, dict] = {}
    for item in remote_entries:
        _check_remote(item)
        if item["name"] in remote:
            raise LotDriveSyncError("REMOTE_NAME_DUPLICATED")
        remote[item["name"]] = item
    actions = []
    for obj in local_index["objects"]:
        filename, digest = obj.get("filename"), obj.get("sha256")
        if not isinstance(filename, str) or not FILENAME.fullmatch(filename) or not isinstance(digest, str) or not SHA.fullmatch(digest):
            raise LotDriveSyncError("SYNC_LOCAL_ENTRY_UNSAFE")
        cloud = remote.get(filename)
        if cloud is None:
            action = "CREATE_ONLY_UPLOAD_CANDIDATE"
        elif (cloud.get("appProperties", {}).get("bi_sha256") == digest
              and str(cloud.get("size")) == str(obj["bytes"])):
            action = "ALREADY_PRESENT_UNVERIFIED_MEDIA"
        else:
            action = "CONFLICT_HOLD_NO_OVERWRITE"
        actions.append({"filename": filename, "sha256": digest, "action": action})
    return {"schema": "betterinstincts.content-sync-plan/v1",
            "profile_id": local_index.get("profile_id"), "actions": actions,
            "network_effects": False, "drive_modified": False, "game_modified": False,
            "remote_delete": False, "proof_ceiling": "DRY_RUN_MANIFEST_COMPARISON_ONLY"}


class DrivePort:
    """Bearer token supplied by a platform credential broker, never persisted."""

    def __init__(self, bearer_token: str, *, opener=None):
        if not isinstance(bearer_token, str) or not 20 <= len(bearer_token) <= 8192:
            raise LotDriveSyncError("DRIVE_TOKEN_NOT_SUPPLIED")
        self._bearer_token = bearer_token
        self._opener = urlopen if opener is None else opener

    def _request(self, url: str, *, method: str = "GET", data: bytes | None = None,
                 content_type: str | None = None, max_response: int = 1_048_576) -> bytes:
        if not (url.startswith(API) or url.startswith(UPLOAD)):
            raise LotDriveSyncError("DRIVE_URL_OUTSIDE_PROVIDER")
        headers = {"Authorization": "Bearer " + self._bearer_token}
        if content_type:
            headers["Content-Type"] = content_type
        request = Request(url, data=data, method=method, headers=headers)
        try:
            response = self._opener(request, timeout=35)
            with response:
                body = response.read(max_response + 1)
        except Exception as exc:
            # Never propagate the request, token, query, file body or provider error text.
            raise LotDriveSyncError("DRIVE_TRANSPORT_FAILED") from None
        if len(body) > max_response:
            raise LotDriveSyncError("DRIVE_RESPONSE_BUDGET_EXCEEDED")
        return body

    def _json(self, url: str, *, method: str = "GET",
              data: bytes | None = None, content_type: str | None = None) -> dict:
        try:
            value = json.loads(self._request(url, method=method, data=data, content_type=content_type))
        except LotDriveSyncError:
            raise
        except (ValueError, UnicodeError) as exc:
            raise LotDriveSyncError("DRIVE_JSON_RESPONSE_INVALID") from exc
        if not isinstance(value, dict):
            raise LotDriveSyncError("DRIVE_RESPONSE_NOT_OBJECT")
        return value

    def metadata(self, file_id: str) -> dict:
        if not isinstance(file_id, str) or not DRIVE_ID.fullmatch(file_id):
            raise LotDriveSyncError("DRIVE_REMOTE_ID_INVALID")
        url = API + "/" + quote(file_id) + "?" + urlencode({
            "fields": "id,name,mimeType,size,md5Checksum,appProperties,parents,shared",
        })
        return self._json(url)

    def assert_private_folder(self, folder_id: str) -> None:
        metadata = self.metadata(folder_id)
        if (metadata.get("id") != folder_id
                or metadata.get("mimeType") != "application/vnd.google-apps.folder"
                or metadata.get("shared") is not False):
            raise LotDriveSyncError("DRIVE_PRIVATE_FOLDER_NOT_VERIFIED")

    def list_folder(self, folder_id: str) -> list[dict]:
        self.assert_private_folder(folder_id)
        found: list[dict] = []
        page = None
        for _ in range(25):
            query = {
                "q": "'" + folder_id + "' in parents and trashed = false",
                "fields": "nextPageToken,files(id,name,size,md5Checksum,appProperties,parents)",
                "pageSize": 100,
            }
            if page:
                query["pageToken"] = page
            result = self._json(API + "?" + urlencode(query))
            files = result.get("files")
            if not isinstance(files, list):
                raise LotDriveSyncError("DRIVE_LIST_UNEXPECTED")
            for item in files:
                _check_remote(item)
                found.append(item)
                if len(found) > 2000:
                    raise LotDriveSyncError("DRIVE_LIST_LIMIT")
            page = result.get("nextPageToken")
            if not page:
                return found
            if not isinstance(page, str):
                raise LotDriveSyncError("DRIVE_PAGE_TOKEN_INVALID")
        raise LotDriveSyncError("DRIVE_PAGINATION_LIMIT")

    def upload_one(self, folder_id: str, source: Path, record: dict) -> dict:
        self.assert_private_folder(folder_id)
        filename = record["filename"]
        if not FILENAME.fullmatch(filename) or not SHA.fullmatch(record["sha256"]):
            raise LotDriveSyncError("UPLOAD_LOCAL_ENTRY_UNSAFE")
        if source.is_symlink() or not source.is_file():
            raise LotDriveSyncError("UPLOAD_OBJECT_MISSING_OR_SYMLINK")
        data = source.read_bytes()
        if len(data) != record["bytes"] or len(data) > 67_108_864:
            raise LotDriveSyncError("UPLOAD_MULTIPART_SIZE_LIMIT")
        digest = hashlib.sha256(data).hexdigest()
        if digest != record["sha256"]:
            raise LotDriveSyncError("UPLOAD_OBJECT_DIGEST_CHANGED")
        # Recheck remote names, never overwrite existing provider files.
        others = [e for e in self.list_folder(folder_id) if e["name"] == filename]
        if others:
            raise LotDriveSyncError("UPLOAD_REMOTE_NAME_ALREADY_EXISTS")
        boundary = "betterinstincts" + digest[:24]
        meta = {"name": filename, "parents": [folder_id],
                "appProperties": {"bi_sha256": digest}}
        begin = ("--" + boundary + "\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n"
                 + json.dumps(meta, separators=(",", ":"))
                 + "\r\n--" + boundary + "\r\nContent-Type: application/octet-stream\r\n\r\n").encode("utf-8")
        body = begin + data + ("\r\n--" + boundary + "--\r\n").encode("ascii")
        url = UPLOAD + "?" + urlencode({
            "uploadType": "multipart", "fields": "id,name,size,md5Checksum,appProperties,parents"
        })
        created = self._json(url, method="POST", data=body,
                             content_type="multipart/related; boundary=" + boundary)
        remote_id = created.get("id")
        if not isinstance(remote_id, str) or not DRIVE_ID.fullmatch(remote_id):
            raise LotDriveSyncError("UPLOAD_NO_PROVIDER_ID")
        readback = self.metadata(remote_id)
        local_md5 = hashlib.md5(data, usedforsecurity=False).hexdigest()
        if (readback.get("id") != remote_id or readback.get("name") != filename
                or str(readback.get("size")) != str(len(data))
                or readback.get("md5Checksum") != local_md5
                or readback.get("appProperties", {}).get("bi_sha256") != digest
                or folder_id not in readback.get("parents", [])):
            raise LotDriveSyncError("UPLOAD_PROVIDER_READBACK_MISMATCH")
        if sum(e["name"] == filename for e in self.list_folder(folder_id)) != 1:
            raise LotDriveSyncError("UPLOAD_DUPLICATE_RACE_REQUIRES_RECONCILIATION")
        return {"state": "UPLOAD_REMOTE_READBACK_VERIFIED", "sha256": digest,
                "remote_id": remote_id, "filename": filename,
                "bytes": len(data), "game_modified": False}

    def download_to_quarantine(self, folder_id: str, remote_id: str, *,
                               expected_sha256: str, filename: str,
                               profile_id: str, settings_file: Path | None = None,
                               root: Path | None = None, approved: bool = False) -> dict:
        if not approved:
            raise LotDriveSyncError("DOWNLOAD_OPERATOR_APPROVAL_REQUIRED")
        if not SHA.fullmatch(expected_sha256) or not FILENAME.fullmatch(filename):
            raise LotDriveSyncError("DOWNLOAD_METADATA_INVALID")
        self.assert_private_folder(folder_id)
        record = self.metadata(remote_id)
        if (record.get("name") != filename or folder_id not in record.get("parents", [])
                or record.get("appProperties", {}).get("bi_sha256") != expected_sha256
                or not str(record.get("size", "")).isdigit()
                or not 0 < int(record["size"]) <= MAX_INPUT):
            raise LotDriveSyncError("DOWNLOAD_REMOTE_MANIFEST_MISMATCH")
        data = self._request(API + "/" + quote(remote_id) + "?alt=media",
                             max_response=int(record["size"]))
        if len(data) != int(record["size"]) or hashlib.sha256(data).hexdigest() != expected_sha256:
            raise LotDriveSyncError("DOWNLOAD_BYTES_HASH_MISMATCH")
        home = profile_path(profile_id, settings_file=settings_file, root=root)
        inbox = home / "inbox"
        for child in (home.parent, home, inbox):
            if child.is_symlink():
                raise LotDriveSyncError("DOWNLOAD_INBOX_SYMLINK")
        inbox.mkdir(parents=True, exist_ok=True, mode=0o700)
        _validate_root(home)
        if any(child.is_symlink() for child in (home.parent, home, inbox)):
            raise LotDriveSyncError("DOWNLOAD_INBOX_SYMLINK")
        destination = inbox / filename
        if destination.is_symlink():
            raise LotDriveSyncError("DOWNLOAD_EXISTING_SYMLINK")
        if destination.exists():
            if not destination.is_file() or hashlib.sha256(destination.read_bytes()).hexdigest() != expected_sha256:
                raise LotDriveSyncError("DOWNLOAD_LOCAL_COLLISION")
        else:
            fd = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(fd, "wb") as output:
                output.write(data)
                output.flush()
                os.fsync(output.fileno())
        return {"state": "DOWNLOADED_TO_PRIVATE_QUARANTINE_NOT_INSTALLED",
                "sha256": expected_sha256, "filename": filename,
                "game_modified": False, "cloud_modified": False}


def sync_upload_profile(*, profile_id: str, folder_id: str,
                        token: str, settings_file: Path | None = None,
                        root: Path | None = None, approved: bool = False,
                        port: DrivePort | None = None) -> dict:
    if not approved:
        raise LotDriveSyncError("UPLOAD_OPERATOR_APPROVAL_REQUIRED")
    if not isinstance(folder_id, str) or not DRIVE_ID.fullmatch(folder_id):
        raise LotDriveSyncError("DRIVE_REMOTE_FOLDER_INVALID")
    home = profile_path(profile_id, settings_file=settings_file, root=root)
    manifest = view_workspace(profile_id, settings_file=settings_file, root=root)
    connector = port if port is not None else DrivePort(token)
    listing = connector.list_folder(folder_id)
    plan = plan_sync(manifest, listing)
    if any(entry["action"] == "CONFLICT_HOLD_NO_OVERWRITE" for entry in plan["actions"]):
        raise LotDriveSyncError("SYNC_CONFLICT_HOLD")
    receipts = []
    for entry in plan["actions"]:
        if entry["action"] == "CREATE_ONLY_UPLOAD_CANDIDATE":
            record = next(item for item in manifest["objects"] if item["sha256"] == entry["sha256"])
            receipts.append(connector.upload_one(folder_id, home / "objects" / record["filename"], record))
    return {"state": "UPLOAD_REQUEST_COMPLETE_WITH_PROVIDER_READBACK",
            "profile_id": profile_id, "uploads": receipts,
            "already_remote": sum(x["action"].startswith("ALREADY_PRESENT") for x in plan["actions"]),
            "remote_delete": False, "game_modified": False,
            "proof_ceiling": "DRIVE_ARTIFACTS_NOT_SIM_GAMEPLAY"}
