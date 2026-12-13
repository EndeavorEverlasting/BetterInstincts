"""Drive lifecycle tests use a fake provider, never a real account or network."""
from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
from urllib.parse import urlsplit
import tempfile
import unittest

from betterinstincts.content_workspace import stage_artifact, view_workspace, profile_path
from betterinstincts.lot_drive_sync import (
    DrivePort, LotDriveSyncError, plan_sync, sync_upload_profile,
)

FOLDER = "1DfDj2xA6LqMVOk_1Z4TCf-rG_pwGMtgf"


class FakeHTTP:
    def __init__(self):
        self.folder_shared = False
        self.files = {}
        self.number = 0
        self.calls = 0

    def __call__(self, req, *, timeout):
        self.calls += 1
        url = urlsplit(req.full_url)
        method = req.get_method()
        if method == "GET" and url.path.endswith("/" + FOLDER):
            return io.BytesIO(json.dumps({"id": FOLDER,
                "mimeType": "application/vnd.google-apps.folder",
                "shared": self.folder_shared}).encode())
        if method == "GET" and url.path.endswith("/files"):
            return io.BytesIO(json.dumps({"files": [v["meta"] for v in self.files.values()]}).encode())
        if method == "POST" and url.path.endswith("/files"):
            sections = req.data.split(b"\r\n\r\n")
            metadata = json.loads(sections[1].split(b"\r\n--", 1)[0])
            content = sections[2].rsplit(b"\r\n--", 1)[0]
            self.number += 1
            identity = "file_" + str(self.number).zfill(12)
            meta = {"id": identity, "name": metadata["name"], "size": str(len(content)),
                    "md5Checksum": hashlib.md5(content).hexdigest(),
                    "appProperties": metadata["appProperties"], "parents": [FOLDER]}
            self.files[identity] = {"meta": meta, "content": content}
            return io.BytesIO(json.dumps(meta).encode())
        identity = url.path.rsplit("/", 1)[-1]
        if identity in self.files and method == "GET":
            if "alt=media" in (url.query or ""):
                return io.BytesIO(self.files[identity]["content"])
            return io.BytesIO(json.dumps(self.files[identity]["meta"]).encode())
        raise RuntimeError("UNEXPECTED_FAKE_PROVIDER_ROUTE")


class DriveSyncTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.settings = self.home / "cfg" / "settings.v1.json"
        self.root = self.home / "private"
        self.source = self.home / "original.blueprint"
        self.source.write_bytes(b"explicit-synthetic-lot-data")
        self.staged = stage_artifact(self.source, profile_id="default",
            settings_file=self.settings, root=self.root, apply=True)
        self.local = view_workspace("default", settings_file=self.settings, root=self.root)
        self.http = FakeHTTP()
        self.port = DrivePort("x" * 64, opener=self.http)

    def test_offline_plan_never_calls_network(self):
        calls = self.http.calls
        plan = plan_sync(self.local, [])
        self.assertEqual(plan["actions"][0]["action"], "CREATE_ONLY_UPLOAD_CANDIDATE")
        self.assertEqual(self.http.calls, calls)
        self.assertFalse(plan["drive_modified"])

    def test_plan_already_present_from_same_hash(self):
        obj = self.local["objects"][0]
        cloud = {"name": obj["filename"], "id": "file_000000000012",
                 "size": str(obj["bytes"]),
                 "appProperties": {"bi_sha256": obj["sha256"]}}
        plan = plan_sync(self.local, [cloud])
        self.assertEqual(plan["actions"][0]["action"], "ALREADY_PRESENT_UNVERIFIED_MEDIA")

    def test_plan_conflict_holds_different_remote_checksum(self):
        obj = self.local["objects"][0]
        cloud = {"name": obj["filename"], "id": "file_000000000012",
                 "size": str(obj["bytes"]),
                 "appProperties": {"bi_sha256": "b" * 64}}
        plan = plan_sync(self.local, [cloud])
        self.assertEqual(plan["actions"][0]["action"], "CONFLICT_HOLD_NO_OVERWRITE")

    def test_duplicate_remote_name_rejected(self):
        obj = self.local["objects"][0]
        cloud = {"name": obj["filename"], "id": "file_000000000012"}
        with self.assertRaisesRegex(LotDriveSyncError, "REMOTE_NAME_DUPLICATED"):
            plan_sync(self.local, [cloud, dict(cloud)])

    def test_upload_without_approval_is_rejected_before_provider(self):
        with self.assertRaisesRegex(LotDriveSyncError, "UPLOAD_OPERATOR_APPROVAL_REQUIRED"):
            sync_upload_profile(profile_id="default", settings_file=self.settings,
                                root=self.root, folder_id=FOLDER, token="x" * 64,
                                port=self.port, approved=False)
        self.assertEqual(self.http.calls, 0)

    def test_create_only_upload_reads_back_server_md5_and_parent(self):
        report = sync_upload_profile(profile_id="default", settings_file=self.settings,
                     root=self.root, folder_id=FOLDER, token="x" * 64,
                     port=self.port, approved=True)
        self.assertEqual(report["uploads"][0]["state"], "UPLOAD_REMOTE_READBACK_VERIFIED")
        self.assertEqual(len(self.http.files), 1)
        self.assertFalse(report["game_modified"])
        self.assertEqual(self.source.read_bytes(), b"explicit-synthetic-lot-data")

    def test_repeat_upload_is_idempotent_and_does_not_overwrite(self):
        opts = dict(profile_id="default", settings_file=self.settings,
                    root=self.root, folder_id=FOLDER, token="x" * 64,
                    port=self.port, approved=True)
        first = sync_upload_profile(**opts)
        second = sync_upload_profile(**opts)
        self.assertEqual(len(self.http.files), 1)
        self.assertEqual(second["already_remote"], 1)
        self.assertEqual(second["uploads"], [])

    def test_shared_remote_folder_cannot_receive_private_content(self):
        self.http.folder_shared = True
        with self.assertRaisesRegex(LotDriveSyncError, "PRIVATE_FOLDER_NOT_VERIFIED"):
            sync_upload_profile(profile_id="default", settings_file=self.settings,
                                root=self.root, folder_id=FOLDER,
                                token="x" * 64, port=self.port, approved=True)
        self.assertEqual(len(self.http.files), 0)

    def test_cloud_download_stays_in_private_quarantine_not_sims(self):
        self.port.upload_one(FOLDER,
             profile_path("default", settings_file=self.settings, root=self.root) /
             "objects" / self.staged["filename"], self.local["objects"][0])
        identity = next(iter(self.http.files))
        result = self.port.download_to_quarantine(
            FOLDER, identity, filename=self.staged["filename"],
            expected_sha256=self.staged["source_sha256"],
            profile_id="default", settings_file=self.settings, root=self.root,
            approved=True)
        self.assertEqual(result["state"], "DOWNLOADED_TO_PRIVATE_QUARANTINE_NOT_INSTALLED")
        self.assertFalse(result["game_modified"])
        self.assertTrue((profile_path("default", settings_file=self.settings, root=self.root) /
                         "inbox" / self.staged["filename"]).is_file())

    def test_tampered_download_rejected_by_sha256(self):
        self.port.upload_one(FOLDER,
             profile_path("default", settings_file=self.settings, root=self.root) /
             "objects" / self.staged["filename"], self.local["objects"][0])
        identity = next(iter(self.http.files))
        self.http.files[identity]["content"] = b"x" * len(self.source.read_bytes())
        with self.assertRaisesRegex(LotDriveSyncError, "DOWNLOAD_BYTES_HASH_MISMATCH"):
            self.port.download_to_quarantine(
                FOLDER, identity, filename=self.staged["filename"],
                expected_sha256=self.staged["source_sha256"],
                profile_id="default", settings_file=self.settings, root=self.root,
                approved=True)

    def test_remote_provider_error_does_not_expose_token(self):
        token = "MY_PRIVATE_TOKEN" * 5
        def broken(req, *, timeout):
            raise RuntimeError("Authorization: Bearer " + token)
        port = DrivePort(token, opener=broken)
        with self.assertRaisesRegex(LotDriveSyncError, "^DRIVE_TRANSPORT_FAILED$") as ctx:
            port.metadata(FOLDER)
        self.assertNotIn(token, str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
