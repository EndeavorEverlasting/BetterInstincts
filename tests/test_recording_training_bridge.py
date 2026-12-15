"""Synthetic, offline-only regression suite for #427.

No personal videos, network providers, ChatGPT internals, desktop clicks, EA files
or local game runtime are accessed by these tests.
"""
from __future__ import annotations

import contextlib
from copy import deepcopy
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

from betterinstincts.recording_training_bridge import (
    RecordingBridgeError, generated_code_sha256, inspect_recording,
    load_annotations, render_advisory_policy, terminal_gate, training_packet,
)
from scripts.chatgpt_recording_bridge import main as cli_main


class RecordingTrainingBridgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.video = self.root / "explicit-screen.mp4"
        self.video.write_bytes(b"\x00\x00\x00\x18ftypisom" + b"synthetic-video-only")
        self.inspected = inspect_recording(self.video, consent_ref="consent-1", origin_ref="upload-1")

    def sidecar(self, count=10):
        return {
            "schema": "betterinstincts.recording-annotations/v1",
            "recording_sha256": self.inspected["recording_sha256"],
            "episodes": [{
                "id": f"episode-{i}", "start_ms": i * 1000, "end_ms": i * 1000 + 500,
                "before_ref": f"frame-before-{i}", "after_ref": f"frame-after-{i}",
                "scene": "LIVE", "event": "OBSERVE_SKILLS_PANEL",
                "outcome": "PANEL_OPEN", "reviewed": True,
                "review_ref": f"review-{i}", "player_interrupted": False,
            } for i in range(count)],
        }

    def packet(self, sidecar=None):
        return training_packet(
            self.inspected, sidecar if sidecar is not None else self.sidecar(),
            platform="chatgpt-python", exact_game_build="PATCH-EXACT-TEST",
        )

    def test_read_only_bounded_video_digest_without_export(self):
        self.assertEqual(self.inspected["recording_sha256"], sha256(self.video.read_bytes()).hexdigest())
        self.assertFalse(self.inspected["raw_content_exported"])
        self.assertFalse(self.inspected["video_frames_decoded"])
        self.assertNotIn(str(self.video), json.dumps(self.inspected))
        self.assertFalse(any(p.suffix == ".json" for p in self.root.iterdir()))

    def test_requires_explicit_consent_and_source(self):
        with self.assertRaisesRegex(RecordingBridgeError, "CONSENT"):
            inspect_recording(self.video, consent_ref="", origin_ref="upload-1")
        with self.assertRaisesRegex(RecordingBridgeError, "SOURCE"):
            inspect_recording(self.video, consent_ref="consent-1", origin_ref="upload-1", source="AUTO_SCAN")

    def test_rejects_fake_or_oversize_video(self):
        self.video.write_bytes(b"not-a-video")
        with self.assertRaisesRegex(RecordingBridgeError, "MAGIC"):
            inspect_recording(self.video, consent_ref="consent-1", origin_ref="upload-1")
        with self.assertRaisesRegex(RecordingBridgeError, "FILE_SIZE"):
            inspect_recording(self.video, consent_ref="consent-1", origin_ref="upload-1", max_bytes=5)

    def test_symlink_is_denied(self):
        link = self.root / "linked.mp4"
        try:
            link.symlink_to(self.video)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks not supported")
        with self.assertRaisesRegex(RecordingBridgeError, "SYMLINK"):
            inspect_recording(link, consent_ref="consent-1", origin_ref="upload-1")

    def test_load_annotations_bounded_json_only(self):
        file = self.root / "review.json"
        content = self.sidecar()
        file.write_text(json.dumps(content), encoding="utf-8")
        self.assertEqual(load_annotations(file), content)
        file.write_text("{", encoding="utf-8")
        with self.assertRaisesRegex(RecordingBridgeError, "JSON"):
            load_annotations(file)

    def test_exact_source_and_build_mandatory(self):
        annotation = self.sidecar()
        annotation["recording_sha256"] = "a" * 64
        with self.assertRaisesRegex(RecordingBridgeError, "SOURCE_MISMATCH"):
            self.packet(annotation)
        with self.assertRaisesRegex(RecordingBridgeError, "EXACT_GAME_BUILD"):
            training_packet(self.inspected, self.sidecar(), platform="chatgpt-python", exact_game_build="UNKNOWN")
        with self.assertRaisesRegex(RecordingBridgeError, "UNKNOWN_PLATFORM"):
            training_packet(self.inspected, self.sidecar(), platform="uninstalled-sim-host", exact_game_build="PATCH")

    def test_determinism_and_disjoint_train_holdout(self):
        one, two = self.packet(), self.packet()
        self.assertEqual(one, two)
        self.assertEqual(render_advisory_policy(one), render_advisory_policy(two))
        self.assertEqual(generated_code_sha256(one), generated_code_sha256(two))
        train = {row["id"] for row in one["train"]}
        holdout = {row["id"] for row in one["holdout"]}
        self.assertFalse(train & holdout)
        self.assertEqual(len(train) + len(holdout), 10)
        self.assertFalse(one["execute_allowed"])
        self.assertIsNone(one["control_permit"])

    def test_unreviewed_and_interrupted_never_train(self):
        annotation = self.sidecar()
        annotation["episodes"][0]["reviewed"] = False
        annotation["episodes"][1]["player_interrupted"] = True
        packet = self.packet(annotation)
        accepted_ids = {x["id"] for x in packet["train"] + packet["holdout"]}
        self.assertNotIn("episode-0", accepted_ids)
        self.assertNotIn("episode-1", accepted_ids)
        self.assertEqual(len(packet["excluded"]), 2)
        for row in annotation["episodes"]:
            row["reviewed"] = False
        with self.assertRaisesRegex(RecordingBridgeError, "NO_REVIEWED"):
            self.packet(annotation)

    def test_chronology_and_evidence_reuse_fail_closed(self):
        bad = self.sidecar()
        bad["episodes"][1]["start_ms"] = 50
        with self.assertRaisesRegex(RecordingBridgeError, "CHRONOLOGY"):
            self.packet(bad)
        bad = self.sidecar()
        bad["episodes"][0]["start_ms"] = -1
        with self.assertRaisesRegex(RecordingBridgeError, "CHRONOLOGY"):
            self.packet(bad)
        bad = self.sidecar()
        bad["episodes"][0]["after_ref"] = bad["episodes"][0]["before_ref"]
        with self.assertRaisesRegex(RecordingBridgeError, "SAME_BEFORE_AFTER"):
            self.packet(bad)
        bad = self.sidecar()
        bad["episodes"][1]["before_ref"] = bad["episodes"][0]["after_ref"]
        with self.assertRaisesRegex(RecordingBridgeError, "EVIDENCE_REUSED"):
            self.packet(bad)

    def test_duplicate_episode_rejected(self):
        bad = self.sidecar()
        bad["episodes"][1]["id"] = bad["episodes"][0]["id"]
        with self.assertRaisesRegex(RecordingBridgeError, "DUPLICATE"):
            self.packet(bad)

    def test_generated_code_is_pure_advisory_and_only_train(self):
        packet = self.packet()
        source = render_advisory_policy(packet)
        self.assertNotIn("SendInput", source)
        self.assertNotIn("pyautogui", source)
        namespace = {}
        exec(compile(source, "<generated-advisory>", "exec"), namespace)
        if packet["train"]:
            self.assertEqual(namespace["propose"]("LIVE", "OBSERVE_SKILLS_PANEL"), "PANEL_OPEN")
        else:
            self.assertIsNone(namespace["propose"]("LIVE", "OBSERVE_SKILLS_PANEL"))
        self.assertIsNone(namespace["propose"]("UNKNOWN", "UNKNOWN"))

    def test_packet_tampering_blocked(self):
        packet = self.packet()
        packet["train"].append({"scene": "LIVE", "event": "INJECTED", "outcome": "PASS"})
        with self.assertRaisesRegex(RecordingBridgeError, "TAMPERED"):
            render_advisory_policy(packet)

    def test_provider_terminal_requires_out_of_band_readback(self):
        packet = self.packet()
        sha = "a" * 40
        claimed = {
            "receipt_id": "provider-work-1", "platform": "chatgpt-python",
            "recording_sha256": packet["recording_sha256"],
            "packet_sha256": packet["packet_sha256"],
            "generated_code_sha256": generated_code_sha256(packet),
            "exact_game_build": packet["exact_game_build"],
            "source_commit": sha, "effect_class": "READ_ONLY",
            "observed_status": "REVIEWED_EVIDENCE_STAGED",
        }
        self.assertEqual(terminal_gate(packet, claimed, None, source_commit=sha)["state"], "HOLD")
        forged = deepcopy(claimed)
        forged["packet_sha256"] = "a" * 64
        self.assertEqual(terminal_gate(packet, forged, lambda _id: claimed, source_commit=sha)["state"], "HOLD")
        mismatched = dict(claimed, provider_receipt_id="tx-1",
                          readback_method="AUTHENTICATED_PROVIDER_LOOKUP",
                          recording_sha256="b" * 64)
        self.assertEqual(terminal_gate(packet, claimed, lambda _id: mismatched, source_commit=sha)["state"], "HOLD")
        unauthenticated = dict(claimed, provider_receipt_id="tx-1", readback_method="LOCAL_FILE_CLAIM")
        self.assertEqual(terminal_gate(packet, claimed, lambda _id: unauthenticated, source_commit=sha)["state"], "HOLD")
        # Simulated adapter proves the checker, NEVER provider or Sims live status.
        simulated_readback = dict(claimed, provider_receipt_id="tx-1",
                                  readback_method="AUTHENTICATED_PROVIDER_LOOKUP")
        terminal = terminal_gate(packet, claimed, lambda _id: simulated_readback, source_commit=sha)
        self.assertEqual(terminal["state"], "PASS_PROVIDER_RECORDING_PIPELINE_ONLY")
        self.assertFalse(terminal["gameplay_certified"])
        self.assertIsNone(terminal["control_permit"])

    def test_cli_prepare_is_explicit_and_no_write(self):
        review = self.root / "sidecar.json"
        review.write_text(json.dumps(self.sidecar()), encoding="utf-8")
        out = StringIO()
        with contextlib.redirect_stdout(out):
            code = cli_main([
                "prepare", "--recording", str(self.video), "--sidecar", str(review),
                "--consent-ref", "consent-1", "--origin-ref", "upload-1",
                "--platform", "chatgpt-python", "--exact-game-build", "PATCH-EXACT-TEST",
            ])
        self.assertEqual(code, 0)
        payload = json.loads(out.getvalue())
        self.assertEqual(payload["state"], "OFFLINE_ADVISORY_TRAINING_CANDIDATE")
        self.assertEqual(payload["terminal"], "HOLD_UNTIL_INDEPENDENT_PLATFORM_PROVIDER_READBACK")
        self.assertEqual({p.name for p in self.root.iterdir()}, {"explicit-screen.mp4", "sidecar.json"})


if __name__ == "__main__":
    unittest.main()
