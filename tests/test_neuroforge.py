"""NeuroForge pure policy tests: no game, EA assets, desktop or save effects."""
from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from betterinstincts.neuroforge import (
    NeuroForgeError, load_contract, parse_brief, plan_build,
    review_sample, suggest_sample_sprint,
)
from scripts.neuroforge import main


class NeuroForgeTests(unittest.TestCase):
    def setUp(self):
        self.cfg = load_contract()
        self.ctx = {
            "game_build": "LAB_FIXTURE_BUILD",
            "source_build": "LAB_FIXTURE_BUILD",
            "source_state": "LOCAL_OBSERVED",
            "source_ref": "independent-source-fixture",
            "available_lot_types": ["gym", "apartment_interior", "residential_rental"],
            "editable_envelope": "WHOLE_LOT",
            "installed_features": ["FOR_RENT"],
            "budget": 100000,
            "estimated_cost": 60000,
        }

    def test_name_and_all_operator_styles_preserved(self):
        self.assertEqual(self.cfg["name"], "NeuroForge")
        ids = {s["id"] for s in self.cfg["styles"]}
        self.assertTrue({"casa-verde", "meridian", "willow-court",
                         "palm-grove-residence"}.issubset(ids))
        self.assertEqual(len(ids), len(self.cfg["styles"]))
        self.assertEqual(len(self.cfg["learning_domains"]), 8)

    def test_command_gym_and_apartment_complex(self):
        self.assertEqual(parse_brief("Build a gym with The Meridian style")["style_id"], "meridian")
        self.assertEqual(parse_brief("Build an apartment complex in Casa Verde style")["lot_type"], "residential_rental")

    def test_known_style_yields_advisory_only(self):
        out = plan_build("Build a gym with The Meridian style", self.ctx)
        self.assertEqual(out["status"], "PLAN_READY_FOR_INDEPENDENT_NATIVE_REVIEW")
        self.assertFalse(out["execute_allowed"])
        self.assertIsNone(out["control_permit"])
        self.assertTrue(out["reuse_first"])
        self.assertIn("INDEPENDENT_FINAL_CENSUS", out["phases"])

    def test_unknown_style_does_not_substitute(self):
        out = plan_build("Build a gym with that style", self.ctx)
        self.assertIn("UNKNOWN_STYLE_NO_SILENT_SUBSTITUTION", out["reasons"])
        self.assertEqual(out["status"], "BLOCKED")

    def test_unknown_lot_fails_closed(self):
        with self.assertRaisesRegex(NeuroForgeError, "UNKNOWN_LOT_TYPE"):
            parse_brief("Build a spaceship with Casa Verde style")

    def test_unreviewed_delegation_denied(self):
        out = plan_build("Build a gym", self.ctx)
        self.assertIn("STYLE_SELECTION_REQUIRED", out["reasons"])
        self.ctx["style_delegation"] = True
        self.ctx["delegated_style_id"] = "willow-court"
        self.assertEqual(plan_build("Build a gym", self.ctx)["style_id"], "willow-court")

    def test_apartment_fixed_shell_preserved(self):
        self.ctx["editable_envelope"] = "UNIT_INTERIOR"
        out = plan_build("Build an apartment in Casa Verde style", self.ctx)
        self.assertEqual(out["status"], "PLAN_READY_FOR_INDEPENDENT_NATIVE_REVIEW")
        self.assertTrue(out["fixed_shell"])
        self.assertFalse(out["exterior_style_application"])
        self.assertNotIn("SHELL_IF_EDITABLE", out["phases"])

    def test_rental_pack_and_unit_count(self):
        self.ctx["installed_features"] = []
        self.ctx["units"] = 7
        out = plan_build("Build an apartment complex in Casa Verde style", self.ctx)
        self.assertIn("REQUIRED_FEATURE_NOT_VERIFIED", out["reasons"])
        self.assertIn("UNSUPPORTED_RENTAL_UNIT_COUNT", out["reasons"])

    def test_budget_and_provenance_fail_closed(self):
        self.ctx["estimated_cost"] = 120000
        self.ctx["source_state"] = "HYPOTHESIS"
        out = plan_build("Build a gym in The Meridian style", self.ctx)
        self.assertIn("ESTIMATE_EXCEEDS_BUDGET", out["reasons"])
        self.assertIn("UNVERIFIED_EXACT_BUILD_CAPABILITIES", out["reasons"])

    def test_caller_cannot_smuggle_action_permission(self):
        self.ctx["player_effect_authorized"] = True
        out = plan_build("Build a gym with The Meridian style", self.ctx)
        self.assertIn("EFFECT_AUTHORITY_CANNOT_BE_DELEGATED_TO_PLANNER", out["reasons"])
        self.assertFalse(out["execute_allowed"])

    def sample(self):
        return {
            "sample_id": "fixture-reviewed-1", "source_ref": "reviewer-capture",
            "before_ref": "distinct-before", "after_ref": "distinct-after",
            "source_state": "LOCAL_OBSERVED", "review_origin": "INDEPENDENT_HUMAN",
            "outcome_confirmed": True, "holdout": True, "reviewed": True,
            "game_build": "LAB_FIXTURE_BUILD", "lot_type": "gym",
            "style_id": "casa-verde",
            "scores": {"functional": 5, "routing": 4, "aesthetic": 5,
                       "budget": 3, "accessibility": 4},
        }

    def test_independent_sample_quality_has_no_learning_permit(self):
        out = review_sample(self.sample())
        self.assertEqual(out["status"], "QUALITY_EVIDENCE_ACCEPTED")
        self.assertEqual(out["quality_score_0_to_5"], 4.45)
        self.assertFalse(out["training_authorized"])
        self.assertFalse(out["execute_allowed"])

    def test_contradicted_or_unreviewed_sample_denied(self):
        sample = self.sample()
        sample.update(review_origin="AGENT", after_ref="distinct-before",
                      holdout=False)
        out = review_sample(sample)
        self.assertEqual(out["status"], "REVIEW_REQUIRED")
        self.assertIsNone(out["quality_score_0_to_5"])

    def test_invalid_quality_metric_does_not_score(self):
        sample = self.sample()
        sample["scores"]["aesthetic"] = 9
        self.assertEqual(review_sample(sample)["status"], "REVIEW_REQUIRED")

    def test_opt_in_periodic_suggestion_never_executes(self):
        now = datetime(2026, 12, 14, tzinfo=timezone.utc)
        candidates = [{"sample_id": "s1", "source_state": "LOCAL_OBSERVED"}]
        out = suggest_sample_sprint(consent=True, now=now,
                                    last_review=now - timedelta(days=2),
                                    candidates=candidates)
        self.assertEqual(out["status"], "SUGGESTED_FOR_OPERATOR_REVIEW")
        self.assertFalse(out["background_job_created"])
        self.assertFalse(out["build_dispatched"])
        self.assertEqual(out["candidates"], ["s1"])
        self.assertEqual(suggest_sample_sprint(
            consent=False, now=now, last_review=None, candidates=candidates
        )["status"], "NOT_DUE_OR_NOT_AUTHORIZED")
        self.assertEqual(suggest_sample_sprint(
            consent=True, now=now, last_review=now, candidates=candidates
        )["status"], "NOT_DUE_OR_NOT_AUTHORIZED")

    def test_naive_timestamps_fail(self):
        with self.assertRaisesRegex(NeuroForgeError, "TIMEZONE"):
            suggest_sample_sprint(consent=True, now=datetime(2026, 12, 14),
                                  last_review=None, candidates=[])

    def test_contract_duplicate_styles_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = json.loads((Path(__file__).resolve().parents[1] /
                              "contracts/neuroforge.v1.json").read_text())
            cfg["styles"].append(cfg["styles"][0].copy())
            path = Path(tmp) / "duplicates.json"
            path.write_text(json.dumps(cfg))
            with self.assertRaisesRegex(NeuroForgeError, "DUPLICATE"):
                load_contract(path)

    def test_cli_reports_advisory_receipt(self):
        from contextlib import redirect_stdout
        from io import StringIO
        stream = StringIO()
        with redirect_stdout(stream):
            rc = main(["plan", "--command", "Build a gym in The Meridian style",
                       "--context-json", json.dumps(self.ctx)])
        self.assertEqual(rc, 0)
        out = json.loads(stream.getvalue())
        self.assertFalse(out["execute_allowed"])
        self.assertEqual(out["capability"], "BIB_NEUROFORGE")


if __name__ == "__main__":
    unittest.main()
