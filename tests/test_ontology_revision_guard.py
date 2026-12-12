import copy
import unittest
from scripts.check_ontology import (ROOT, ONTOLOGY, active_ontology_blob, read_json, require_current_consultation, validate_revision_guard, REVISION_12_FLOOR_BLOB)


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
