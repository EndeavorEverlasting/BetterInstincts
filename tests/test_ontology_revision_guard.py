import copy
from unittest.mock import patch
import json
import tempfile
from pathlib import Path
import unittest
from scripts.check_ontology import (ROOT, ONTOLOGY, active_ontology_blob, read_json, require_current_consultation, validate_revision_guard, REVISION_12_FLOOR_BLOB, require_active_branch_consultation, validate_active_workflow_consultation_refs)


class CumulativeOntologyTests(unittest.TestCase):
    def setUp(self):
        self.data = read_json(ROOT / ONTOLOGY)

    def test_active_floor(self):
        validate_revision_guard(self.data)

    def test_stale_consultation(self):
        with self.assertRaisesRegex(ValueError, "STALE_ONTOLOGY"):
            require_current_consultation({"ontology_blob_sha": REVISION_12_FLOOR_BLOB})
        require_current_consultation({"ontology_blob_sha": active_ontology_blob()})

    def test_cumulative_concept(self):
        del self.data["concepts"]["PLAYER_INTENT"]
        with self.assertRaisesRegex(ValueError, "CUMULATIVE_CONCEPT_LOST"):
            validate_revision_guard(self.data)

    def test_cumulative_relation(self):
        self.data["relations"].pop(0)
        with self.assertRaisesRegex(ValueError, "CUMULATIVE_RELATION_LOST"):
            validate_revision_guard(self.data)

    def test_cumulative_invariant(self):
        self.data["invariants"].pop(0)
        with self.assertRaisesRegex(ValueError, "CUMULATIVE_INVARIANT_LOST"):
            validate_revision_guard(self.data)

    def test_new_sovereignty_floor(self):
        self.data["invariants"] = [x for x in self.data["invariants"] if x["id"] != "BI-ONT-055"]
        with self.assertRaisesRegex(ValueError, "SOVEREIGNTY_INVARIANTS_MISSING"):
            validate_revision_guard(self.data)

    def test_stale_revision(self):
        self.data["revision"] = 12
        with self.assertRaisesRegex(ValueError, "ACTIVE_ONTOLOGY_REVISION_STALE"):
            validate_revision_guard(self.data)

    def test_active_branch_requires_new_receipt(self):
        with patch("scripts.check_ontology.git", side_effect=[json.dumps(self.data), ""]):
            with self.assertRaisesRegex(ValueError, "ACTIVE_BRANCH_RECONSULTATION_REQUIRED"):
                require_active_branch_consultation("base", self.data, ["scripts/new.py"])

    def test_active_branch_refuses_same_revision_drift(self):
        earlier = copy.deepcopy(self.data)
        earlier["goal"] = "different"
        with patch("scripts.check_ontology.git", return_value=json.dumps(earlier)):
            with self.assertRaisesRegex(ValueError, "ONTOLOGY_CHANGED_WITHOUT_REVISION"):
                require_active_branch_consultation("base", self.data, [])

    def test_stale_operational_workflow_reference(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".github/workflows").mkdir(parents=True)
            (root / "contracts/consultations").mkdir(parents=True)
            (root / ONTOLOGY).write_text(json.dumps(self.data), encoding="utf-8")
            manifest = root / "contracts/consultations/historical.json"
            manifest.write_text(json.dumps({"ontology_blob_sha": REVISION_12_FLOOR_BLOB}), encoding="utf-8")
            workflow = root / ".github/workflows/test.yml"
            workflow.write_text("run: python -m scripts.semantic_preflight --consultation contracts/consultations/historical.json --operation offline_experiment", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "STALE_ONTOLOGY_CONSULTATION"):
                validate_active_workflow_consultation_refs(root)
            workflow.write_text("run: python -m scripts.check_ontology --consultation contracts/consultations/historical.json", encoding="utf-8")
            validate_active_workflow_consultation_refs(root)
