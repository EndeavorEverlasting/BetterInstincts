"""Synthetic provider usage, OFF, and handoff-selection regressions.

All fixtures are caller assertions, not authenticated provider API telemetry.
"""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import tempfile
import unittest

from scripts import harness_quota as budget
from scripts import activity_control


NOW = datetime(2026, 12, 8, 14, 30, tzinfo=timezone.utc)


def pool(harness="cursor", ident="cursor-models", used=59.99, limit=100,
         at=NOW, source="NATIVE_PROVIDER_READBACK", unit="quota_units"):
    return {
        "harness": harness, "pool_id": ident, "used": used, "limit": limit,
        "unit": unit, "observed_at": at.isoformat().replace("+00:00", "Z"),
        "evidence_class": source, "evidence_ref": "native:provider-usage-12345",
    }


def candidate(harness="opencode", pools=None, *, priority=1, where="local-host"):
    return {
        "harness": harness, "roles": ["repo-engineering"],
        "pool_ids": pools or ["opencode-pool"], "priority": priority,
        "execution_location": where, "cost_mode": "FREE",
        "identity_evidence_ref": "host:eligible-harness-12345",
        "work_authorized": True,
    }


def snapshot(used=60.0):
    return {
        "schema": budget.SCHEMA, "parent_ref": "issue:BetterInstincts#353",
        "role": "repo-engineering", "current_harness": "cursor",
        "pools": [
            pool(used=used),
            pool("opencode", "opencode-pool", used=3),
            pool("agy", "agy-pool", used=10),
        ],
        "candidates": [candidate("opencode", priority=4),
                       candidate("agy", ["agy-pool"], priority=0)],
    }


class HarnessBudgetTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)

    def decide(self, manifest):
        return budget.evaluate(manifest, root=self.root, now=NOW)

    def test_below_60_continues_without_month_long_time_limit(self):
        for used in (0, 12, 59.99):
            report = self.decide(snapshot(used))
            self.assertEqual(report["state"], "CONTINUE_CANDIDATE")
            self.assertFalse(report["dispatch_authorized"])
            self.assertIsNone(report["successor_candidate"])
        years_later = NOW + timedelta(days=400)
        data = snapshot(59)
        for item in data["pools"]:
            item["observed_at"] = years_later.isoformat().replace("+00:00", "Z")
        self.assertEqual(budget.evaluate(data, root=self.root, now=years_later)["state"],
                         "CONTINUE_CANDIDATE")

    def test_exact_60_rotates_to_highest_ranked_distinct_pool(self):
        report = self.decide(snapshot(60))
        self.assertEqual(report["state"], "TRANSFER_CANDIDATE")
        self.assertEqual(report["successor_candidate"], "agy")
        self.assertEqual(report["triggered_pools"], ["cursor-models"])
        self.assertEqual(report["next_gate"], "TRUSTED_BROKER_ADMISSION")
        self.assertFalse(report["dispatch_authorized"])
        self.assertFalse(report["provider_effect_observed"])

    def test_any_current_pool_at_threshold_rotates_not_sum_or_average(self):
        data = snapshot(15)
        data["pools"].append(pool("cursor", "cursor-other-models", used=61))
        result = self.decide(data)
        self.assertEqual(result["state"], "TRANSFER_CANDIDATE")
        self.assertEqual(result["triggered_pools"], ["cursor-other-models"])

    def test_ineligible_successors_wait_not_charge_another_account(self):
        for variation in ("shared", "high", "unknown", "cloud", "work"):
            with self.subTest(variation=variation):
                data = snapshot()
                data["candidates"] = [candidate()]
                if variation == "shared":
                    data["candidates"][0]["pool_ids"] = ["cursor-models"]
                    data["pools"].append(pool("opencode", "cursor-models", used=60))
                elif variation == "high":
                    data["pools"][1]["used"] = 65
                elif variation == "unknown":
                    data["pools"] = data["pools"][:1]
                elif variation == "cloud":
                    data["candidates"][0]["execution_location"] = "provider-cloud"
                elif variation == "work":
                    data["candidates"][0]["work_authorized"] = False
                result = self.decide(data)
                self.assertEqual(result["state"], "WAIT_CAPACITY")
                self.assertIsNone(result["successor_candidate"])

    def test_stale_or_unverified_origin_usage_fails_closed(self):
        for kind in ("old", "future", "screenshot", "zero", "too_much", "bool",
                     "wrong_units", "invalid_ref"):
            with self.subTest(kind=kind):
                data = snapshot()
                p = data["pools"][0]
                if kind == "old": p["observed_at"] = (NOW - timedelta(minutes=6)).isoformat().replace("+00:00", "Z")
                if kind == "future": p["observed_at"] = (NOW + timedelta(minutes=1)).isoformat().replace("+00:00", "Z")
                if kind == "screenshot": p["evidence_class"] = "SCREENSHOT_ONLY"
                if kind == "zero": p["limit"] = 0
                if kind == "too_much": p["used"] = 105
                if kind == "bool": p["used"] = True
                if kind == "wrong_units": p["unit"] = "usd"
                if kind == "invalid_ref": p["evidence_ref"] = "x"
                self.assertEqual(self.decide(data)["state"], "WAIT_EVIDENCE")

    def test_missing_origin_conflicts_and_bogus_provider_denied(self):
        data = snapshot()
        data["pools"] = data["pools"][1:]
        self.assertEqual(self.decide(data)["reason"], "ORIGIN_USAGE_MISSING")
        data = snapshot()
        data["pools"].append(data["pools"][0])
        self.assertEqual(self.decide(data)["reason"], "DUPLICATE_POOL")
        data = snapshot()
        data["candidates"].append(candidate("agy"))
        self.assertEqual(self.decide(data)["reason"], "DUPLICATE_OR_BAD_HARNESS")
        data = snapshot()
        data["candidates"][0]["cost_mode"] = "ON_DEMAND_PAID"
        self.assertEqual(self.decide(data)["reason"], "CANDIDATE_ATTRIBUTES_INVALID")

    def test_operator_off_dominates_all_quotas_and_stays_after_recheck(self):
        activity_control.request_stop(self.root, "OPERATOR_REQUEST")
        for used in (0, 59.9, 60, 99.9):
            result = self.decide(snapshot(used))
            self.assertEqual(result["state"], "OFF")
            self.assertIsNone(result["successor_candidate"])
        self.assertEqual(activity_control.status(self.root)["state"], "STOPPED")
        self.assertFalse(self.decide(snapshot(80))["rearm_authorized"])

    def test_reset_is_separate_explicit_operator_action(self):
        activity_control.request_stop(self.root)
        self.assertEqual(self.decide(snapshot())["state"], "OFF")
        with self.assertRaises(activity_control.ActivityStopped):
            activity_control.reset_after_review(self.root, operator_confirmed=False,
                                                 inventory=lambda: (), pause=lambda _: None)
        activity_control.reset_after_review(self.root, operator_confirmed=True,
                                             inventory=lambda: (), pause=lambda _: None)
        self.assertEqual(self.decide(snapshot())["state"], "TRANSFER_CANDIDATE")

    def test_private_snapshot_read_only_and_outside_dist_denied(self):
        p = self.root / "dist/agent-control/snapshot.json"
        p.parent.mkdir(parents=True)
        p.write_text(json.dumps(snapshot()), encoding="utf-8")
        self.assertEqual(budget.read_private_snapshot(p, root=self.root)["schema"], budget.SCHEMA)
        outside = self.root / "private.json"
        outside.write_text(json.dumps(snapshot()), encoding="utf-8")
        with self.assertRaises(budget.QuotaError):
            budget.read_private_snapshot(outside, root=self.root)
        self.assertFalse((self.root / "dist/game-host/activity-stop.v1.json").exists())

    def test_manifest_cannot_self_certify_dispatch(self):
        data = snapshot()
        data["dispatch_authorized"] = True
        self.assertEqual(self.decide(data)["reason"], "BAD_MANIFEST")
        self.assertFalse(self.decide(snapshot())["dispatch_authorized"])


    def test_malformed_usage_types_and_shared_pool_conflicts_abstain(self):
        data = snapshot()
        data["pools"][0]["unit"] = ["tokens"]
        self.assertEqual(self.decide(data)["state"], "WAIT_EVIDENCE")
        data = snapshot()
        data["candidates"][0]["cost_mode"] = ["FREE"]
        self.assertEqual(self.decide(data)["state"], "WAIT_EVIDENCE")
        data = snapshot()
        data["pools"].append(pool("opencode", "cursor-models", used=13))
        self.assertEqual(self.decide(data)["reason"], "CONTRADICTORY_SHARED_POOL")

    def test_private_snapshot_symlink_directory_denied(self):
        with tempfile.TemporaryDirectory() as outside:
            dist = self.root / "dist"
            try:
                dist.symlink_to(outside, target_is_directory=True)
            except (OSError, NotImplementedError):
                return
            p = Path(outside) / "agent-control/snapshot.json"
            p.parent.mkdir()
            p.write_text(json.dumps(snapshot()), encoding="utf-8")
            with self.assertRaisesRegex(budget.QuotaError, "DIRECTORY_UNTRUSTWORTHY"):
                budget.read_private_snapshot(p, root=self.root)


if __name__ == "__main__":
    unittest.main()
