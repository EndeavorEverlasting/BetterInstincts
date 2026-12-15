"""Explicit, private Drive folder intake for existing BI #427/#430 recordings.

This module extends the *existing* credential-broker DrivePort and reviewed
recording bridge. It only reads metadata; no video download, raw frame capture,
consent inference, account settings, game/save/input effects or background scan.
An injected port in tests is NOT authenticated original-provider proof.
"""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import PurePosixPath
from urllib.parse import quote, urlencode

from betterinstincts.lot_drive_sync import API, DRIVE_ID, DrivePort, LotDriveSyncError
from betterinstincts.recording_training_bridge import MAX_BYTES, VIDEO_EXTENSIONS

SCHEMA = "betterinstincts.bot-fodder-folder-probe/v1"
WORKSPACE_NAME = "BetterInstincts — Canonical Workspace"
FOLDER_NAME = "Bot Fodder"
FOLDER_MIME = "application/vnd.google-apps.folder"
MIME_BY_EXTENSION = {
    ".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/quicktime",
    ".webm": "video/webm", ".mkv": "video/x-matroska",
}
VIDEO_LIKE_EXTENSIONS = frozenset({
    ".avi", ".wmv", ".mpeg", ".mpg", ".flv", ".3gp", ".ts",
    ".mts", ".m2ts", ".vob", ".ogv",
})
MAX_ENTRIES = 1000
MAX_PAGES = 10


class FodderFolderHold(ValueError):
    """Privacy-preserving deterministic HOLD reason, without Drive IDs/names."""


def require(condition: bool, reason: str) -> None:
    if not condition:
        raise FodderFolderHold(reason)


def _id(value: object) -> bool:
    return isinstance(value, str) and DRIVE_ID.fullmatch(value) is not None


def _validate_folder(metadata: object, *, expected_id: str, name: str,
                     parent_id: str | None = None) -> None:
    require(isinstance(metadata, dict), "FOLDER_METADATA_INVALID")
    require(metadata.get("id") == expected_id, "FOLDER_ID_MISMATCH")
    require(metadata.get("name") == name and metadata.get("mimeType") == FOLDER_MIME,
            "FOLDER_IDENTITY_MISMATCH")
    require(metadata.get("shared") is False, "FOLDER_NOT_PROVED_PRIVATE")
    # A trashed folder may remain addressable while children disappear from
    # the default Drive list query: never certify that as an empty inbox.
    require(metadata.get("trashed") is False, "FOLDER_TRASH_STATE_UNVERIFIED")
    if parent_id is not None:
        parents = metadata.get("parents")
        require(isinstance(parents, list) and parents == [parent_id],
                "FOLDER_PARENT_MISMATCH")


def _video(entry: dict, folder_id: str) -> tuple[bool, str]:
    """Return eligibility without logging filename or raw provider identifier."""
    require(_id(entry.get("id")), "CHILD_ID_INVALID")
    require(entry.get("parents") == [folder_id], "CHILD_WRONG_PARENT")
    require(entry.get("shared") is False, "CHILD_PRIVACY_UNPROVED")
    name, mime = entry.get("name"), entry.get("mimeType")
    require(isinstance(name, str) and 0 < len(name) <= 255 and
            not any(c in name for c in ("\x00", "/", "\\")),
            "CHILD_NAME_INVALID")
    suffix = PurePosixPath(name).suffix.lower()
    if suffix not in VIDEO_EXTENSIONS or mime != MIME_BY_EXTENSION.get(suffix):
        if suffix in VIDEO_EXTENSIONS or suffix in VIDEO_LIKE_EXTENSIONS or (
                isinstance(mime, str) and mime.startswith("video/")):
            return False, "UNSUPPORTED_VIDEO"
        return False, "NONVIDEO_OR_UNSUPPORTED"
    size = entry.get("size")
    require(isinstance(size, (int, str)) and str(size).isdigit() and
            16 <= int(size) <= MAX_BYTES, "VIDEO_SIZE_INVALID")
    return True, str(int(size))


class RecordingFolderPort(DrivePort):
    """Read-only child listing via established Google credential-broker transport."""

    def metadata(self, file_id: str) -> dict:
        """Keep existing DrivePort; request explicit trash-state proof."""
        require(_id(file_id), "FOLDER_ID_INVALID")
        return self._json(API + "/" + quote(file_id) + "?" + urlencode({
            "fields": "id,name,mimeType,parents,shared,trashed",
        }))

    def list_recording_metadata(self, folder_id: str) -> list[dict]:
        require(_id(folder_id), "FOLDER_ID_INVALID")
        entries: list[dict] = []
        next_page = None
        seen_pages: set[str] = set()
        for _ in range(MAX_PAGES):
            query = {
                "q": "'" + folder_id + "' in parents and trashed = false",
                "fields": "nextPageToken,files(id,name,mimeType,size,parents,shared,sha256Checksum,md5Checksum)",
                "pageSize": 100,
            }
            if next_page is not None:
                query["pageToken"] = next_page
            result = self._json(API + "?" + urlencode(query))
            current = result.get("files")
            require(isinstance(current, list) and len(current) <= 100, "PROVIDER_LIST_INVALID")
            entries.extend(current)
            require(len(entries) <= MAX_ENTRIES, "PROVIDER_LIST_BOUND")
            next_page = result.get("nextPageToken")
            if next_page is None:
                return entries
            require(isinstance(next_page, str) and 0 < len(next_page) <= 1024 and
                    next_page not in seen_pages, "PROVIDER_PAGINATION_INVALID")
            seen_pages.add(next_page)
        raise FodderFolderHold("PROVIDER_PAGINATION_LIMIT")


def probe_folder(port: object, *, workspace_id: str, folder_id: str) -> dict:
    """Read exact source via injected provider; source tests cannot certify broker trust.

    Intentionally outputs no real Drive IDs, filenames, account details, links,
    raw frame content or observed gameplay. No recording is trained here.
    """
    require(_id(workspace_id) and _id(folder_id) and workspace_id != folder_id,
            "EXACT_WORKSPACE_AND_FOLDER_REQUIRED")
    require(callable(getattr(port, "metadata", None)) and
            callable(getattr(port, "list_recording_metadata", None)),
            "PROVIDER_PORT_REQUIRED")
    try:
        workspace = port.metadata(workspace_id)
        folder = port.metadata(folder_id)
        _validate_folder(workspace, expected_id=workspace_id, name=WORKSPACE_NAME)
        _validate_folder(folder, expected_id=folder_id, name=FOLDER_NAME,
                         parent_id=workspace_id)
        entries = port.list_recording_metadata(folder_id)
    except (LotDriveSyncError, OSError) as exc:
        raise FodderFolderHold("PROVIDER_READBACK_FAILED") from None
    require(isinstance(entries, list) and len(entries) <= MAX_ENTRIES,
            "PROVIDER_LIST_INVALID")
    ids: set[str] = set()
    safe_fingerprints: list[str] = []
    video_count = 0
    unsupported_count = 0
    excluded_count = 0
    for item in entries:
        require(isinstance(item, dict), "CHILD_ENTRY_INVALID")
        cid = item.get("id")
        require(_id(cid) and cid not in ids, "CHILD_DUPLICATED_OR_INVALID")
        ids.add(cid)
        admitted, size_or_reason = _video(item, folder_id)
        if admitted:
            video_count += 1
        elif size_or_reason == "UNSUPPORTED_VIDEO":
            unsupported_count += 1
        else:
            excluded_count += 1
        safe_fingerprints.append(str(cid) + ":" + size_or_reason)
    digest = sha256(json.dumps(sorted(safe_fingerprints), separators=(",", ":"))
                    .encode("utf-8")).hexdigest()
    return {
        "schema": SCHEMA,
        "status": "PRIVATE_FOLDER_EMPTY" if not entries else
                  ("RECORDINGS_PRESENT_REQUIRE_EXPLICIT_REVIEW" if video_count
                   else "UNSUPPORTED_RECORDINGS_REQUIRE_REVIEW" if unsupported_count
                   else "NONVIDEO_ITEMS_ONLY"),
        "provider_read_method": "INJECTED_DRIVE_BROKER_READBACK",
        "provider_independence": "NOT_AUTHENTICATED_BY_PURE_SOURCE",
        "read_only": True,
        "raw_media_transferred": False,
        "gameplay_certified": False,
        "training_admitted": False,
        "platform_live_certified": False,
        "recordings_present": video_count,
        "unsupported_recordings": unsupported_count,
        "other_items": excluded_count,
        "inventory_digest_sha256": digest,
        "next_gate": "OPERATOR_EXPLICIT_VIDEO_SELECTION_AND_CONSENT_REVIEW" if video_count
                     else "UNSUPPORTED_VIDEO_REVIEW_REQUIRED" if unsupported_count
                     else "WAIT_FOR_EXPLICIT_OPERATOR_UPLOAD",
        "proof_ceiling": "FOLDER_METADATA_ONLY_NOT_VIDEO_CONTENT_OR_HOST_EFFECT",
    }


def terminal_folder_gate(snapshot: dict, *, trusted_provider_readback: bool = False) -> dict:
    """A caller-supplied True cannot promote claims to live or training PASS."""
    require(isinstance(snapshot, dict) and snapshot.get("schema") == SCHEMA,
            "FOLDER_PROBE_SCHEMA_INVALID")
    return {
        "state": "HOLD_INDEPENDENT_PROVIDER_AUTHENTICATION_AND_MEDIA_REVIEW",
        "claimed_trusted_reader": trusted_provider_readback,
        "video_learning_admitted": False,
        "native_gameplay_certified": False,
        "live_platform_certified": False,
    }
