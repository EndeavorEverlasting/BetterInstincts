"""Source-only production lifecycle regressions; never stand in for game proof."""

from copy import deepcopy
from pathlib import Path
import json
import tempfile
import unittest

from scripts.production_lifecycle import (
    LifecycleError, assess, exit_eligibility, read_receipt, SCHEMA,
)


def sample(*, save: bool = True, focus_ms: int = 2000000) -> dict:
    events = [{
        "kind": "PRODUCTION_SAVE_OBSERVED",
        "at_ms": 1000,
        "evidence_ref": "native:initial-save",
        "game_process_pid": 123,
        "game_process_creation_ticks": "638987600000000000",
    }]
    if save:
        events.append({
            "kind": "SAVE_AS_VERIFIED_DISTINCT",
            "at_ms": 1500,
            "evidence_ref": "native:save-as-confirm",
            "before_ref": "capture:source-before",
            "after_ref": "capture:new-save-after",
            "source_save_id": "source-slot",
            "new_save_id": "new-slot",
            "game_process_pid": 123,
            "game_process_creation_ticks": "638987600000000000",
        })
    return {
        "schema": SCHEMA,
        "run_id": "prod-hour-001",
        "game_process_pid": 123,
        "game_process_creation_ticks": "638987600000000000",
        "agent_started_ms": 0,
        "agent_ended_ms": 2000000,
        "attention_intervals": [
            {"start_ms": 0, "end_ms": focus_ms,
             "kind": "SUBSTANTIVE", "evidence_ref": "host:verified-work"}
        ],
        "events": events,
    }


class ProductionLifecycleTests(unittest.TestCase):
    def test_distinct_new_save_admits_only_one_graceful_exit_candidate(self):
        record = sample()
        status = assess(record)
        self.assertEqual(status["state"], "SAVE_VERIFIED_EXIT_READY")
        self.assertTrue(status["attention_floor_met_by_recorded_intervals"])
        self.assertFalse(status["live_game_proof"])
        self.assertEqual(
            exit_eligibility(record, observed_pid=123,
                             observed_creation_ticks="638987600000000000")["state"],
            "ELIGIBLE_FOR_ONE_GRACEFUL_CLOSE_REQUEST")

    def test_no_save_never_allows_game_shutdown(self):
        record = sample(save=False)
        self.assertEqual(assess(record)["state"], "SAVE_AS_REQUIRED")
        with self.assertRaisesRegex(LifecycleError, "SAVE_AS_NOT_VERIFIED"):
            exit_eligibility(record, observed_pid=123,
                             observed_creation_ticks="638987600000000000")

    def test_same_slot_is_not_a_new_save(self):
        record = sample()
        record["events"][-1]["new_save_id"] = "source-slot"
        with self.assertRaisesRegex(LifecycleError, "SAVE_AS_DISTINCT_PROOF_INVALID"):
            assess(record)

    def test_changed_process_stops_graceful_exit(self):
        record = sample()
        with self.assertRaisesRegex(LifecycleError, "FRESH_PROCESS_IDENTITY_MISMATCH"):
            exit_eligibility(record, observed_pid=999,
                             observed_creation_ticks="638987600000000000")

    def test_exit_before_save_rejected(self):
        record = sample(save=False)
        record["events"].append({
            "kind": "GRACEFUL_EXIT_REQUESTED",
            "at_ms": 1600, "evidence_ref": "host:request-close",
            "game_process_pid": 123,
            "game_process_creation_ticks": "638987600000000000",
        })
        with self.assertRaisesRegex(LifecycleError, "EXIT_BEFORE_VERIFIED_NEW_SAVE"):
            assess(record)

    def test_repeated_close_is_not_allowed(self):
        record = sample()
        for n in (2, 3):
            record["events"].append({
                "kind": "GRACEFUL_EXIT_REQUESTED", "at_ms": n * 1000,
                "evidence_ref": "host:close-" + str(n),
                "game_process_pid": 123,
                "game_process_creation_ticks": "638987600000000000",
            })
        with self.assertRaisesRegex(LifecycleError, "REPEATED_EXIT_REQUEST"):
            assess(record)

    def test_agent_one_hour_budget_exceeded(self):
        record = sample()
        record["agent_ended_ms"] = 3600001
        with self.assertRaisesRegex(LifecycleError, "AGENT_BUDGET_EXCEEDED"):
            assess(record)

    def test_thirty_minutes_is_not_faked_by_presence(self):
        record = sample(focus_ms=1799000)
        state = assess(record)
        self.assertFalse(state["attention_floor_met_by_recorded_intervals"])
        self.assertLess(state["meaningful_attention_seconds_claimed"], 1800)

    def test_overlap_and_duplicated_evidence_denied(self):
        record = sample()
        record["attention_intervals"].append(
            {"start_ms": 1, "end_ms": 40,
             "kind": "SUBSTANTIVE", "evidence_ref": "host:second"})
        with self.assertRaisesRegex(LifecycleError, "ATTENTION_INTERVAL_INVALID"):
            assess(record)
        record = sample()
        record["events"][-1]["evidence_ref"] = record["events"][0]["evidence_ref"]
        with self.assertRaisesRegex(LifecycleError, "EVENT_PROVENANCE_INVALID"):
            assess(record)

    def test_request_only_does_not_count_as_process_exit(self):
        record = sample()
        record["events"].append({
            "kind": "GRACEFUL_EXIT_REQUESTED", "at_ms": 2000,
            "evidence_ref": "host:close-sent", "game_process_pid": 123,
            "game_process_creation_ticks": "638987600000000000",
        })
        state = assess(record)
        self.assertTrue(state["exit_requested_claim_recorded"])
        self.assertFalse(state["process_exited_claim_recorded"])
        with self.assertRaisesRegex(LifecycleError, "EXIT_ALREADY_REQUESTED_NO_BLIND_RETRY"):
            exit_eligibility(record, observed_pid=123,
                             observed_creation_ticks="638987600000000000")

    def test_only_exact_private_receipt_read(self):
        with tempfile.TemporaryDirectory() as directory:
            filename = Path(directory) / "run.json"
            filename.write_text(json.dumps(sample()), encoding="utf-8")
            self.assertEqual(read_receipt(filename)["run_id"], "prod-hour-001")
            with self.assertRaisesRegex(LifecycleError, "RECEIPT_MISSING_OR_UNSAFE"):
                read_receipt(filename.parent / "not-present.json")


if __name__ == "__main__":
    unittest.main()
