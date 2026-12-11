import copy
import unittest
from scripts.lifecycle_feedback import project


class FeedbackTests(unittest.TestCase):
    def setUp(self):
        self.registry = {"schema": "betterinstincts.feature-atlas.registry/v1", "features": [{"id": "atlas", "issue": 358, "function_ids": ["projection"]}]}
        self.row = dict(step="check", feature="atlas", function="projection", gap="REGRESSION", signal="RECOVERY", authority="ADMITTED", evidence="CURRENT", effect="NONE", evidence_digest="1"*64, ready_parent=True, required_report=False)
        self.run = dict(run_id="run-1", source_sha="a"*40, phase="EVALUATION", expected_steps=["check"], observations=[self.row])

    def result(self):
        return project(self.registry, self.run)

    def route(self):
        return self.result()["findings"][0]["route"]

    def test_routes_existing_owner(self):
        f = self.result()["findings"][0]
        self.assertEqual((f["owner_issue"], f["route"]), (358, "STRANGLER_CLASSIFY"))
        self.assertEqual(f["strangler_input"]["signal"], "RECOVERY")
        self.assertEqual(self.result()["effect_authority"], "NONE")

    def test_missing(self):
        self.run["expected_steps"].append("review")
        self.assertEqual(self.result()["missing"], ["review"])
        self.assertEqual(self.result()["status"], "CAPTURE_INCOMPLETE")

    def test_replay(self):
        self.run["observations"].append(copy.copy(self.row))
        self.assertEqual(len(self.result()["findings"]), 1)

    def test_conflict(self):
        self.run["observations"].append(dict(self.row, gap="MISSING_CAPABILITY"))
        with self.assertRaisesRegex(ValueError, "CONFLICTING_STEP"):
            self.result()

    def test_reused_receipt(self):
        self.run["expected_steps"].append("review")
        self.run["observations"].append(dict(self.row, step="review"))
        with self.assertRaisesRegex(ValueError, "REUSED_EVIDENCE"):
            self.result()

    def test_unknown_and_ambiguous_owner(self):
        self.row["function"] = "unmapped"
        self.assertEqual(self.result()["findings"][0]["owner_issue"], 361)
        self.row["function"] = "projection"
        self.registry["features"].append(copy.copy(self.registry["features"][0]))
        self.assertEqual(self.route(), "ATLAS_OWNER_TRIAGE")

    def test_infrastructure_not_regression(self):
        self.row["gap"] = "CI_NOT_RUN"
        self.assertEqual(self.route(), "RECOVER_CI_INFRASTRUCTURE")

    def test_native_proof_separate(self):
        self.row["gap"] = "HOST_PROOF_MISSING"
        self.assertEqual(self.route(), "NATIVE_CERTIFICATION_REQUIRED")

    def test_protected_holds(self):
        self.row["authority"] = "HOLD"
        self.row["effect"] = "UNKNOWN"
        self.assertEqual(self.route(), "HOLD")
        self.row["authority"] = "ADMITTED"
        self.assertEqual(self.route(), "RECONCILE_EFFECT")

    def test_no_opportunity_needs_evidence(self):
        self.row["gap"] = "NO_OPPORTUNITY"
        self.assertEqual(self.route(), "ANNOTATED_NO_OPPORTUNITY")
        self.row["evidence"] = "MISSING"
        self.assertEqual(self.route(), "RECOVER_EVIDENCE")

    def test_required_report(self):
        self.row["required_report"] = True
        self.assertEqual(self.route(), "DELIVER_REQUIRED_REPORT")

    def test_report_survives_primary_hold_and_unknown_effect(self):
        self.row.update(required_report=True, authority="HOLD")
        finding = self.result()["findings"][0]
        self.assertEqual(finding["route"], "HOLD")
        self.assertTrue(finding["required_report_pending"])
        self.row.update(authority="ADMITTED", effect="UNKNOWN")
        finding = self.result()["findings"][0]
        self.assertEqual(finding["route"], "RECONCILE_EFFECT")
        self.assertTrue(finding["required_report_pending"])

    def test_feature_owner_distinct_from_next_routing_owner(self):
        self.row["gap"] = "HOST_PROOF_MISSING"
        finding = self.result()["findings"][0]
        self.assertEqual((finding["owner_issue"], finding["routing_issue"]), (358, 360))
        self.row["gap"] = "REGRESSION"
        finding = self.result()["findings"][0]
        self.assertEqual((finding["owner_issue"], finding["routing_issue"]), (358, 350))

    def test_recurrence_stable_across_revisions(self):
        first = self.result()["findings"][0]
        self.run.update(run_id="run-2", source_sha="b"*40)
        self.row["evidence_digest"] = "2"*64
        second = self.result()["findings"][0]
        self.assertEqual(first["recurrence_key"], second["recurrence_key"])
        self.assertNotEqual(first["occurrence"], second["occurrence"])


if __name__ == "__main__":
    unittest.main()
