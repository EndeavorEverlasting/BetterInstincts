"""Regression for #405: unknown pack evidence is NOT missing DLC or a user gate."""
from __future__ import annotations

from contextlib import redirect_stdout
import io
import json
import unittest
from unittest.mock import patch

from betterinstincts.pack_capabilities import (
    PackCapabilityError, evaluate_capabilities, evaluate_from_probe,
)
from scripts.bimm import main as bimm_cli


FEATURES = {"core": [], "pool_arcade": ["EP01"], "specialist": ["EP01", "GP02"]}


class PackCapabilityTests(unittest.TestCase):
    def by_id(self, result):
        return {row["id"]: row for row in result["features"]}

    def test_unknown_dlc_keeps_core_and_does_not_invent_missing_pack(self):
        report = evaluate_capabilities(FEATURES)
        states = self.by_id(report)
        self.assertEqual(report["pack_evidence"]["state"], "UNKNOWN")
        self.assertIsNone(report["pack_evidence"]["enabled_packs"])
        self.assertTrue(states["core"]["enabled"])
        self.assertEqual(states["pool_arcade"]["state"], "DISABLED_PENDING_PACK_EVIDENCE")
        self.assertEqual(states["pool_arcade"]["missing_packs"], [])
        self.assertFalse(report["base_game_or_mod_blocked"])
        self.assertFalse(report["can_auto_reconcile"])

    def test_confirmed_absence_disables_only_optional_features(self):
        report = evaluate_capabilities(FEATURES, [], source="PLAYER_REPORTED")
        states = self.by_id(report)
        self.assertTrue(states["core"]["enabled"])
        self.assertFalse(states["pool_arcade"]["enabled"])
        self.assertEqual(states["pool_arcade"]["missing_packs"], ["EP01"])
        self.assertFalse(report["base_game_or_mod_blocked"])

    def test_partial_and_full_pack_sets(self):
        partial = evaluate_capabilities(FEATURES, ["ep01"], source="PLAYER_REPORTED")
        p = self.by_id(partial)
        self.assertTrue(p["pool_arcade"]["enabled"])
        self.assertFalse(p["specialist"]["enabled"])
        self.assertEqual(p["specialist"]["missing_packs"], ["GP02"])
        full = evaluate_capabilities(FEATURES, ["EP01", "GP02"], source="PLAYER_REPORTED")
        self.assertTrue(all(x["enabled"] for x in full["features"]))
        self.assertFalse(full["gameplay_certified"])
        self.assertFalse(full["can_install_mods"])

    def test_malformed_provenance_never_launders_an_assumption(self):
        with self.assertRaisesRegex(PackCapabilityError, "SOURCE_MISMATCH"):
            evaluate_capabilities(FEATURES, ["EP01"])
        with self.assertRaisesRegex(PackCapabilityError, "SOURCE_MISMATCH"):
            evaluate_capabilities(FEATURES, source="PLAYER_REPORTED")
        with self.assertRaisesRegex(PackCapabilityError, "INVALID_PACK_EVIDENCE_SOURCE"):
            evaluate_capabilities(FEATURES, ["EP01"], source="ASSUMED_PRESENT")
        with self.assertRaisesRegex(PackCapabilityError, "DUPLICATE_PACK_ID"):
            evaluate_capabilities(FEATURES, ["EP01", "ep01"], source="PLAYER_REPORTED")
        with self.assertRaisesRegex(PackCapabilityError, "INVALID_PACK_ID"):
            evaluate_capabilities(FEATURES, ["../../saves"], source="PLAYER_REPORTED")

    def test_missing_prober_does_not_block_base_runtime(self):
        result = evaluate_from_probe(FEATURES)
        self.assertEqual(result["probe_status"], "NO_ADAPTER_AVAILABLE")
        self.assertTrue(self.by_id(result)["core"]["enabled"])

    def test_faulty_native_probe_is_unknown_not_zero_packs(self):
        called = []
        def fail():
            called.append(True)
            raise OSError("native adapter unavailable")
        result = evaluate_from_probe(FEATURES, fail)
        self.assertEqual(called, [True])
        self.assertEqual(result["probe_status"], "ADAPTER_FAILED_NO_PACK_ASSERTION")
        self.assertIsNone(result["pack_evidence"]["enabled_packs"])
        self.assertEqual(self.by_id(result)["pool_arcade"]["missing_packs"], [])
        self.assertFalse(result["base_game_or_mod_blocked"])

    def test_native_report_is_not_an_install_or_game_certificate(self):
        report = evaluate_from_probe(FEATURES, lambda: ["EP01", "GP02"])
        self.assertEqual(report["pack_evidence"]["source"], "NATIVE_ADAPTER_REPORTED")
        self.assertEqual(report["probe_status"], "NATIVE_ADAPTER_REPORTED_NOT_CERTIFIED")
        self.assertFalse(report["can_install_mods"])
        self.assertFalse(report["gameplay_certified"])

    def test_read_only_eval_no_filesystem_or_game_access(self):
        with patch("builtins.open", side_effect=AssertionError("unexpected file IO")):
            report = evaluate_capabilities(FEATURES, ["EP01"], source="PLAYER_REPORTED")
        self.assertTrue(self.by_id(report)["core"]["enabled"])

    def test_machine_policy_preserves_assistance_runtime_separation(self):
        from pathlib import Path
        source = Path(__file__).resolve().parents[1] / "contracts" / "bimm-pack-posture.v1.json"
        policy = json.loads(source.read_text(encoding="utf-8"))
        self.assertEqual(
            policy["conversational_guidance"]["default"],
            "ASSUME_RELEVANT_PACKS_PRESENT_UNLESS_OPERATOR_SAYS_OTHERWISE",
        )
        self.assertFalse(policy["conversational_guidance"]["assumption_is_runtime_evidence"])
        self.assertFalse(policy["runtime_evidence"]["unobserved_means_missing"])
        self.assertEqual(
            policy["capabilities"]["core_runtime"],
            "AVAILABLE_WITH_OR_WITHOUT_OPTIONAL_DLC",
        )
        self.assertIn("AUTO_INSTALL_ON_ASSUMPTION", policy["capabilities"]["never"])

    def test_cli_unknown_keeps_core_without_paths_or_player_interrogation(self):
        out = io.StringIO()
        with redirect_stdout(out):
            status = bimm_cli(["capabilities", "--feature", "pool_arcade=EP01"])
        self.assertEqual(status, 0)
        result = json.loads(out.getvalue())
        self.assertTrue(self.by_id(result)["core"]["enabled"])
        self.assertEqual(self.by_id(result)["pool_arcade"]["state"], "DISABLED_PENDING_PACK_EVIDENCE")

    def test_cli_explicit_empty_pack_set_is_not_unknown(self):
        out = io.StringIO()
        with redirect_stdout(out):
            status = bimm_cli(["capabilities", "--feature", "pool_arcade=EP01", "--confirm-no-packs"])
        self.assertEqual(status, 0)
        result = json.loads(out.getvalue())
        self.assertEqual(self.by_id(result)["pool_arcade"]["missing_packs"], ["EP01"])
        self.assertEqual(result["pack_evidence"]["source"], "PLAYER_REPORTED")


if __name__ == "__main__":
    unittest.main()
