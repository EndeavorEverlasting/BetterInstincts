"""Focused real classifier/replay/coverage regressions; no host effects."""
import copy
import json
import subprocess
import sys
import unittest

from scripts.strangler_commons import classify, compare, coverage

RECIPE = "a" * 64
CANDIDATE = "b" * 64
OUTPUT = "c" * 64


def inputs(**overrides):
    return dict({"authority": "ADMITTED", "evidence": "CURRENT", "effect": "NONE",
                 "signal": "RULE_BOUND_JUDGMENT", "ready_parent": False}, **overrides)


def trial(ref, tokens):
    return {"output_digest": OUTPUT, "protected_outcomes_equal": True,
            "evidence_ref": ref,
            "metrics": {"model_tokens_including_fallback": tokens,
                        "avoidable_human_gates": 0, "repeated_judgments": 1,
                        "elapsed_ms": 100}}


def cases():
    return [{"case_id": kind.lower(), "kind": kind, "recipe_digest": RECIPE,
             "candidate_digest": CANDIDATE,
             "baseline": trial(kind + "-baseline", 100),
             "candidate": trial(kind + "-candidate", 10)}
            for kind in ("NORMAL", "RECOVERY")]


class StranglerCommonsTests(unittest.TestCase):
    def test_parent_first_and_existing_recipe(self):
        self.assertEqual(classify(**inputs(ready_parent=True))["disposition"],
                         "ADVANCE_PARENT_CAPTURE_OPPORTUNITY")
        self.assertEqual(classify(**inputs(signal="KNOWN_RECIPE"))["disposition"],
                         "ROUTE_EXISTING_OWNER")
        self.assertEqual(classify(**inputs(signal="NOVEL_WORK", ready_parent=True))["disposition"],
                         "ADVANCE_PARENT")

    def test_known_recipe_cannot_displace_ready_parent(self):
        self.assertEqual(classify(**inputs(signal="KNOWN_RECIPE", ready_parent=True))["disposition"],
                         "ADVANCE_PARENT_CAPTURE_OPPORTUNITY")

    def test_report_obligation_survives_primary_gate(self):
        for overrides, expected in (({"authority": "HOLD"}, "HOLD"),
                                    ({"effect": "UNKNOWN"}, "RECONCILE_EFFECT"),
                                    ({"evidence": "STALE"}, "RECOVER_EVIDENCE")):
            result = classify(**inputs(required_report=True, **overrides))
            self.assertEqual(result["disposition"], expected)
            self.assertTrue(result["required_report_pending"])
            self.assertEqual(result["effect_authority"], "NONE")

    def test_repeated_and_idle_without_new_operator_gate(self):
        for signal in ("REPEATED_COMMAND", "RULE_BOUND_JUDGMENT", "REPEATED_REPORT",
                       "RECOVERY", "IDLE_CAPACITY"):
            self.assertEqual(classify(**inputs(signal=signal)),
                             {"disposition": "GRADUATION_CANDIDATE",
                              "effect_authority": "NONE",
                              "proof_ceiling": "ADVISORY_UPSTREAM_INPUTS_NOT_AUTHENTICATED"})
        self.assertEqual(classify(**inputs(required_report=True))["disposition"],
                         "DELIVER_REQUIRED_REPORT")

    def test_protected_boundaries_and_unknown_effect(self):
        for boundary in ("HOLD", "DENIED", "OPERATOR_DECISION"):
            self.assertEqual(classify(**inputs(authority=boundary))["disposition"], boundary)
        self.assertEqual(classify(**inputs(effect="UNKNOWN"))["disposition"], "RECONCILE_EFFECT")
        self.assertEqual(classify(**inputs(evidence="STALE"))["disposition"], "RECOVER_EVIDENCE")
        with self.assertRaises(ValueError):
            classify(**inputs(ready_parent=1))

    def test_actual_comparison(self):
        result = compare(recipe_digest=RECIPE, candidate_digest=CANDIDATE, cases=cases())
        self.assertEqual(result["disposition"], "ADVISORY_QUALIFIED")
        self.assertEqual(result["cutover_authority"], "NONE")
        self.assertEqual(result["case_count"], 2)

    def test_regression_dominates_unknown_and_aggregate_savings(self):
        rows = cases()
        rows[0]["candidate"]["metrics"]["elapsed_ms"] = None
        rows[1]["candidate"]["metrics"]["model_tokens_including_fallback"] = 101
        self.assertEqual(compare(recipe_digest=RECIPE, candidate_digest=CANDIDATE,
                                 cases=rows)["disposition"], "REGRESSION")
        rows = cases()
        rows[0]["candidate"]["metrics"]["elapsed_ms"] = None
        self.assertEqual(compare(recipe_digest=RECIPE, candidate_digest=CANDIDATE,
                                 cases=rows)["disposition"], "UNKNOWN")

    def test_outcome_regression_and_invalid_provenance(self):
        rows = cases()
        rows[1]["candidate"]["output_digest"] = "d" * 64
        self.assertEqual(compare(recipe_digest=RECIPE, candidate_digest=CANDIDATE,
                                 cases=rows)["disposition"], "REGRESSION")
        for change in ("digest", "evidence"):
            rows = copy.deepcopy(cases())
            if change == "digest":
                rows[0]["candidate_digest"] = "d" * 64
            else:
                rows[1]["candidate"]["evidence_ref"] = rows[0]["baseline"]["evidence_ref"]
            with self.assertRaises(ValueError):
                compare(recipe_digest=RECIPE, candidate_digest=CANDIDATE, cases=rows)

    def test_capture_coverage_not_completion(self):
        item = {"parent_id": "BI-350", "step_id": "inspect", "kind": "OBSERVED",
                "evidence_ref": "private:receipt-1"}
        result = coverage(parent_id="BI-350", expected_steps=["inspect", "repair"],
                          annotations=[item])
        self.assertEqual(result["missing"], ["repair"])
        self.assertEqual(result["disposition"], "CAPTURE_INCOMPLETE")
        result = coverage(parent_id="BI-350", expected_steps=["inspect", "repair"],
                          annotations=[item, dict(item, step_id="repair",
                                                 kind="NO_OPPORTUNITY",
                                                 evidence_ref="private:receipt-2")])
        self.assertEqual(result["disposition"], "CAPTURE_RECORDED")
        self.assertEqual(result["effect_authority"], "NONE")
        with self.assertRaises(ValueError):
            coverage(parent_id="BI-350", expected_steps=["inspect"],
                     annotations=[dict(item, parent_id="other")])

    def test_cli_actual_json_input_output(self):
        proc = subprocess.run([sys.executable, "-m", "scripts.strangler_commons", "classify"],
                              input=json.dumps(inputs()), text=True, capture_output=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["disposition"], "GRADUATION_CANDIDATE")
        proc = subprocess.run([sys.executable, "-m", "scripts.strangler_commons", "coverage"],
                              input=json.dumps({"parent_id": "BI-350",
                                                "expected_steps": ["a"], "annotations": []}),
                              text=True, capture_output=True)
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(json.loads(proc.stdout)["disposition"], "CAPTURE_INCOMPLETE")


if __name__ == "__main__":
    unittest.main()
