"""Synthetic, adversarial metadata-only Bot Fodder tests. Never use real videos."""
from __future__ import annotations

import contextlib
import copy
from io import StringIO
import json
import os
from unittest import TestCase, main, mock

from betterinstincts.recording_folder_intake import (
    FodderFolderHold, RecordingFolderPort, SCHEMA, WORKSPACE_NAME,
    FOLDER_NAME, FOLDER_MIME, probe_folder, terminal_folder_gate,
)
from scripts.chatgpt_recording_bridge import main as bridge_cli

ROOT = "workspace1234567890"
FOLDER = "botfodder9876543210"
VIDEO = "recording9876543210"


def item(**changes):
    data = {"id": VIDEO, "name": "example.mp4", "mimeType": "video/mp4",
            "size": "1024", "parents": [FOLDER], "shared": False}
    data.update(changes)
    return data


class ProviderPort:
    def __init__(self, files=()):
        self.files = [copy.deepcopy(f) for f in files]
        self.workspace = {"id": ROOT, "name": WORKSPACE_NAME,
                          "mimeType": FOLDER_MIME, "shared": False, "trashed": False}
        self.folder = {"id": FOLDER, "name": FOLDER_NAME, "mimeType": FOLDER_MIME,
                       "shared": False, "parents": [ROOT], "trashed": False}

    def metadata(self, file_id):
        return copy.deepcopy({ROOT: self.workspace, FOLDER: self.folder}.get(file_id))

    def list_recording_metadata(self, folder_id):
        return copy.deepcopy(self.files)


class FolderProbeTests(TestCase):
    def test_empty_folder_is_storage_only(self):
        result = probe_folder(ProviderPort(), workspace_id=ROOT, folder_id=FOLDER)
        self.assertEqual(result["status"], "PRIVATE_FOLDER_EMPTY")
        self.assertEqual(result["recordings_present"], 0)
        self.assertFalse(result["training_admitted"])
        self.assertFalse(result["gameplay_certified"])
        self.assertNotIn(ROOT, json.dumps(result))
        self.assertNotIn(FOLDER, json.dumps(result))

    def test_recording_needs_individual_review(self):
        result = probe_folder(ProviderPort([item()]), workspace_id=ROOT, folder_id=FOLDER)
        self.assertEqual(result["status"], "RECORDINGS_PRESENT_REQUIRE_EXPLICIT_REVIEW")
        self.assertEqual(result["recordings_present"], 1)
        self.assertFalse(result["raw_media_transferred"])
        self.assertFalse(result["training_admitted"])
        self.assertNotIn(VIDEO, json.dumps(result))

    def test_nonvideo_sidecar_does_not_learn(self):
        x = probe_folder(ProviderPort([item(name="annotation.json", mimeType="application/json")]),
                         workspace_id=ROOT, folder_id=FOLDER)
        self.assertEqual(x["status"], "NONVIDEO_ITEMS_ONLY")
        self.assertEqual(x["other_items"], 1)
        self.assertEqual(x["recordings_present"], 0)

    def test_wrong_workspace_hold(self):
        p = ProviderPort()
        p.workspace["name"] = "Other Product"
        with self.assertRaisesRegex(FodderFolderHold, "IDENTITY"):
            probe_folder(p, workspace_id=ROOT, folder_id=FOLDER)

    def test_shared_workspace_hold(self):
        p = ProviderPort()
        p.workspace["shared"] = True
        with self.assertRaisesRegex(FodderFolderHold, "PRIVATE"):
            probe_folder(p, workspace_id=ROOT, folder_id=FOLDER)

    def test_shared_folder_hold(self):
        p = ProviderPort()
        p.folder["shared"] = True
        with self.assertRaisesRegex(FodderFolderHold, "PRIVATE"):
            probe_folder(p, workspace_id=ROOT, folder_id=FOLDER)

    def test_trashed_workspace_hold(self):
        p = ProviderPort()
        p.workspace["trashed"] = True
        with self.assertRaisesRegex(FodderFolderHold, "TRASH_STATE"):
            probe_folder(p, workspace_id=ROOT, folder_id=FOLDER)

    def test_trashed_intake_folder_hold(self):
        p = ProviderPort()
        p.folder["trashed"] = True
        with self.assertRaisesRegex(FodderFolderHold, "TRASH_STATE"):
            probe_folder(p, workspace_id=ROOT, folder_id=FOLDER)

    def test_missing_trash_proof_hold(self):
        p = ProviderPort()
        p.folder.pop("trashed")
        with self.assertRaisesRegex(FodderFolderHold, "TRASH_STATE"):
            probe_folder(p, workspace_id=ROOT, folder_id=FOLDER)

    def test_wrong_parent_hold(self):
        p = ProviderPort()
        p.folder["parents"] = ["otherprivate123456"]
        with self.assertRaisesRegex(FodderFolderHold, "PARENT"):
            probe_folder(p, workspace_id=ROOT, folder_id=FOLDER)

    def test_wrong_folder_name_hold(self):
        p = ProviderPort()
        p.folder["name"] = "ServiceNow"
        with self.assertRaisesRegex(FodderFolderHold, "IDENTITY"):
            probe_folder(p, workspace_id=ROOT, folder_id=FOLDER)

    def test_no_derived_folder_identity(self):
        with self.assertRaisesRegex(FodderFolderHold, "EXACT"):
            probe_folder(ProviderPort(), workspace_id=ROOT, folder_id=ROOT)

    def test_shared_video_hold(self):
        with self.assertRaisesRegex(FodderFolderHold, "PRIVACY"):
            probe_folder(ProviderPort([item(shared=True)]), workspace_id=ROOT, folder_id=FOLDER)

    def test_wrong_video_parent_hold(self):
        with self.assertRaisesRegex(FodderFolderHold, "WRONG_PARENT"):
            probe_folder(ProviderPort([item(parents=[ROOT])]), workspace_id=ROOT, folder_id=FOLDER)

    def test_duplicate_source_id_hold(self):
        with self.assertRaisesRegex(FodderFolderHold, "DUPLICATED"):
            probe_folder(ProviderPort([item(), item()]), workspace_id=ROOT, folder_id=FOLDER)

    def test_oversize_video_hold(self):
        with self.assertRaisesRegex(FodderFolderHold, "SIZE"):
            probe_folder(ProviderPort([item(size=536870913)]), workspace_id=ROOT, folder_id=FOLDER)

    def test_mismatched_mime_is_not_a_video(self):
        result = probe_folder(ProviderPort([item(mimeType="video/webm")]),
                              workspace_id=ROOT, folder_id=FOLDER)
        self.assertEqual(result["recordings_present"], 0)
        self.assertEqual(result["unsupported_recordings"], 1)
        self.assertEqual(result["status"], "UNSUPPORTED_RECORDINGS_REQUIRE_REVIEW")

    def test_video_extension_with_opaque_mime_not_silently_discarded(self):
        result = probe_folder(ProviderPort([item(mimeType="application/octet-stream")]),
                              workspace_id=ROOT, folder_id=FOLDER)
        self.assertEqual(result["recordings_present"], 0)
        self.assertEqual(result["unsupported_recordings"], 1)
        self.assertFalse(result["training_admitted"])

    def test_avi_requires_review_instead_of_nonvideo_only(self):
        p = ProviderPort([item(name="capture.avi", mimeType="video/x-msvideo")])
        result = probe_folder(p, workspace_id=ROOT, folder_id=FOLDER)
        self.assertEqual(result["status"], "UNSUPPORTED_RECORDINGS_REQUIRE_REVIEW")
        self.assertEqual(result["unsupported_recordings"], 1)
        self.assertEqual(result["other_items"], 0)
        self.assertEqual(result["next_gate"], "UNSUPPORTED_VIDEO_REVIEW_REQUIRED")
        self.assertFalse(result["training_admitted"])

    def test_mixed_supported_and_unsupported_counts(self):
        p = ProviderPort([item(), item(id="recording00000000002",
                                      name="clip.avi", mimeType="video/x-msvideo")])
        result = probe_folder(p, workspace_id=ROOT, folder_id=FOLDER)
        self.assertEqual(result["status"], "RECORDINGS_PRESENT_REQUIRE_EXPLICIT_REVIEW")
        self.assertEqual(result["recordings_present"], 1)
        self.assertEqual(result["unsupported_recordings"], 1)

    def test_bad_file_name_hold(self):
        with self.assertRaisesRegex(FodderFolderHold, "CHILD_NAME"):
            probe_folder(ProviderPort([item(name="folder/secret.mp4")]),
                         workspace_id=ROOT, folder_id=FOLDER)

    def test_null_byte_name_hold(self):
        with self.assertRaisesRegex(FodderFolderHold, "CHILD_NAME"):
            probe_folder(ProviderPort([item(name="secret\x00.mp4")]),
                         workspace_id=ROOT, folder_id=FOLDER)

    def test_deterministic_order_independent_inventory(self):
        a = item()
        b = item(id="recording00000000002", name="second.mov", mimeType="video/quicktime")
        x = probe_folder(ProviderPort([a, b]), workspace_id=ROOT, folder_id=FOLDER)
        y = probe_folder(ProviderPort([b, a]), workspace_id=ROOT, folder_id=FOLDER)
        self.assertEqual(x["inventory_digest_sha256"], y["inventory_digest_sha256"])

    def test_provider_failure_generic_no_secret(self):
        class Broken(ProviderPort):
            def metadata(self, file_id):
                from betterinstincts.lot_drive_sync import LotDriveSyncError
                raise LotDriveSyncError("private-token-value")
        with self.assertRaisesRegex(FodderFolderHold, "^PROVIDER_READBACK_FAILED$"):
            probe_folder(Broken(), workspace_id=ROOT, folder_id=FOLDER)

    def test_folder_metadata_requests_trash_state(self):
        port = object.__new__(RecordingFolderPort)
        observed = []
        def fake_json(url):
            observed.append(url)
            return {"id": FOLDER, "name": FOLDER_NAME,
                    "mimeType": FOLDER_MIME, "shared": False,
                    "parents": [ROOT], "trashed": False}
        port._json = fake_json
        result = port.metadata(FOLDER)
        self.assertFalse(result["trashed"])
        self.assertEqual(len(observed), 1)
        self.assertIn("trashed", observed[0])
        self.assertIn(FOLDER, observed[0])

    def test_pagination_two_pages(self):
        port = object.__new__(RecordingFolderPort)
        calls = []
        def fake_json(uri):
            calls.append(uri)
            if len(calls) == 1:
                return {"files": [item()], "nextPageToken": "next_page"}
            return {"files": [item(id="recording00000000002")]}
        port._json = fake_json
        rows = port.list_recording_metadata(FOLDER)
        self.assertEqual(len(rows), 2)
        self.assertEqual(len(calls), 2)

    def test_pagination_cycle_hold(self):
        port = object.__new__(RecordingFolderPort)
        port._json = lambda uri: {"files": [], "nextPageToken": "replay"}
        with self.assertRaisesRegex(FodderFolderHold, "PAGINATION"):
            port.list_recording_metadata(FOLDER)

    def test_terminal_booleans_do_not_authorize_gameplay(self):
        report = probe_folder(ProviderPort([item()]), workspace_id=ROOT, folder_id=FOLDER)
        terminal = terminal_folder_gate(report, trusted_provider_readback=True)
        self.assertIn("HOLD", terminal["state"])
        self.assertFalse(terminal["video_learning_admitted"])
        self.assertFalse(terminal["native_gameplay_certified"])

    def test_cli_requires_explicit_broker_without_token_leak(self):
        output = StringIO()
        with mock.patch.dict(os.environ, {"BETTERINSTINCTS_DRIVE_ACCESS_TOKEN": ""}):
            with contextlib.redirect_stdout(output):
                code = bridge_cli(["folder-probe", "--workspace-id", ROOT,
                                   "--folder-id", FOLDER])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(output.getvalue())["reason"],
                         "EXISTING_DRIVE_BROKER_TOKEN_REQUIRED")

    def test_source_schema_strict(self):
        with self.assertRaisesRegex(FodderFolderHold, "SCHEMA"):
            terminal_folder_gate({"schema": "some-other-version"}, trusted_provider_readback=True)


if __name__ == "__main__":
    main()
