"""Portable tests for the BIB build-observation source seam."""
import json
import tempfile
import unittest
from pathlib import Path

from betterinstincts.build_demonstrations import (
    EVENT, BuildDemonstrationError, new_state, ingest, record_event, recommend_reuse,
)


def sample(seq=1, kind="CHOOSE", **override):
    return {**dict(schema=EVENT, game_patch="1.121.361.1020", session_ref="session_demo",
                   seq=seq, kind=kind, origin="PLAYER", sensor="GAME_NATIVE",
                   operation_ref="operation_one", object_ref="computer_class",
                   story_ref="floor_one", before_ref="capture_before_one",
                   after_ref="capture_after_one", verified=True, consent=True), **override}


class BIBBuildDemonstrationTests(unittest.TestCase):
    def test_review_candidate_never_grants_control(self):
        state, first = ingest(new_state("1.121.361.1020", "session_demo"), sample())
        self.assertFalse(first["eligible_for_review"])
        state, outcome = ingest(state, sample(2, "OUTCOME", before_ref="capture_after_one",
                                             after_ref="capture_outcome_two"))
        self.assertTrue(outcome["eligible_for_review"])
        self.assertFalse(outcome["execute_allowed"])
        self.assertIsNone(outcome["control_permit"])

    def test_idempotent_replay_and_contradiction(self):
        state, _ = ingest(new_state("1.121.361.1020", "session_demo"), sample())
        again, receipt = ingest(state, sample())
        self.assertFalse(receipt["recorded"])
        self.assertEqual(len(again["events"]), 1)
        with self.assertRaisesRegex(BuildDemonstrationError, "CONTRADICTORY"):
            ingest(state, sample(kind="UNDO"))

    def test_only_native_proven_player_outcome_can_qualify(self):
        for origin, sensor in (("AGENT", "GAME_NATIVE"), ("UNKNOWN", "GAME_NATIVE"),
                               ("NATIVE", "GAME_NATIVE"), ("PLAYER", "CALIBRATED_HOST")):
            state, _ = ingest(new_state("1.121.361.1020", "session_demo"),
                              sample(origin=origin, sensor=sensor))
            _, receipt = ingest(state, sample(2, "OUTCOME", origin=origin, sensor=sensor,
                                              before_ref="capture_after_one",
                                              after_ref="capture_outcome_two"))
            self.assertFalse(receipt["eligible_for_review"])

    def test_invalid_consent_patch_and_proof_are_rejected(self):
        for change in ({"consent": False}, {"game_patch": "unknown"},
                       {"verified": "true"}, {"kind": "OUTCOME",
                        "before_ref": "capture_after_one", "after_ref": "capture_after_one"}):
            with self.assertRaises(BuildDemonstrationError):
                ingest(new_state("1.121.361.1020", "session_demo"), sample(**change))

    def test_atomic_store_dedup_and_symlink_denial(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "events.json"
            self.assertTrue(record_event(path, sample())["recorded"])
            self.assertFalse(record_event(path, sample())["recorded"])
            self.assertEqual(len(json.loads(path.read_text())["events"]), 1)
            link = Path(root) / "alias.json"
            link.symlink_to(path)
            with self.assertRaisesRegex(BuildDemonstrationError, "SYMLINK"):
                record_event(link, sample(2))

    def test_actual_serialized_budget_keeps_journal_replayable(self):
        from betterinstincts.build_demonstrations import MAX_BYTES
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "long-references.json"
            long_ref = "a" * 96
            latest = None
            failed = False
            for sequence in range(1, 129):
                event = sample(seq=sequence, operation_ref=long_ref,
                               object_ref=long_ref, story_ref=long_ref,
                               before_ref=long_ref, after_ref=long_ref)
                try:
                    record_event(path, event)
                    latest = event
                    self.assertLessEqual(path.stat().st_size, MAX_BYTES)
                except BuildDemonstrationError as exc:
                    self.assertIn("STORE_SIZE_EXCEEDED", str(exc))
                    failed = True
                    break
            self.assertTrue(failed, "Long valid events must hit byte budget")
            self.assertLessEqual(path.stat().st_size, MAX_BYTES)
            self.assertIsNotNone(latest)
            self.assertFalse(record_event(path, latest)["recorded"])
            self.assertLessEqual(path.stat().st_size, MAX_BYTES)

    def test_verified_existing_venue_preferred(self):
        venue = dict(lot_ref="willow_gym", editable=True, usable_as_business=True,
                     gym=True, pool=False, gaming_space=False, verified=True)
        decision = recommend_reuse([venue, {**venue, "lot_ref": "unknown_lot", "verified": False}])
        self.assertEqual(decision["decision"], "REUSE_CANDIDATE")
        self.assertEqual([r["lot_ref"] for r in decision["ranked"]], ["willow_gym"])
        self.assertFalse(decision["execute_allowed"])


class BIBListenerPortIntegrationTests(unittest.TestCase):
    def test_active_listener_accepts_explicitly_opted_in_semantic_event(self):
        from unittest.mock import patch
        from betterinstincts import host_listener
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with patch.multiple(host_listener, ROOT=root, OUTPUT=root / "dist" / "host-listener"):
                host_listener.activate("session_demo")
                try:
                    with self.assertRaisesRegex(host_listener.HostListenerError, "OPT_IN_REQUIRED"):
                        host_listener.observe_build_demonstration("session_demo", sample())
                    receipt = host_listener.observe_build_demonstration(
                        "session_demo", sample(), explicit_opt_in=True)
                    self.assertTrue(receipt["store"]["recorded"])
                    self.assertFalse(receipt["execute_clicks"])
                    self.assertIsNone(receipt["control_permit"])
                    replay = host_listener.observe_build_demonstration(
                        "session_demo", sample(), explicit_opt_in=True)
                    self.assertFalse(replay["store"]["recorded"])
                finally:
                    host_listener.deactivate("session_demo")
                with self.assertRaisesRegex(host_listener.HostListenerError, "NOT_ACTIVE"):
                    host_listener.observe_build_demonstration(
                        "session_demo", sample(2), explicit_opt_in=True)


if __name__ == "__main__":
    unittest.main()
