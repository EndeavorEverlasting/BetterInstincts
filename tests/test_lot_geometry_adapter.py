"""Geometry port can compare actual typed coordinates without inventing an EA parser."""
from __future__ import annotations

import hashlib
import json
import unittest

from betterinstincts.lot_geometry_adapter import LotGeometryError, inspect_coordinates

SOURCE = "a" * 64


def evidence(x1=4, x2=55):
    return {
        "schema": "betterinstincts.lot-geometry-observation/v1",
        "source_sha256": SOURCE,
        "coordinate_frame": "LOT_TILE",
        "decoder_id": "local-tray-decoder",
        "width": 64,
        "depth": 64,
        "features": [
            {"id": "POOL_A", "kind": "POOL", "x": x1, "y": 6, "story": "BASEMENT_1"},
            {"id": "WALL_TEST", "kind": "WALL", "x": x2, "y": 6, "story": "BASEMENT_2"},
        ],
    }


class LotGeometryAdapterTests(unittest.TestCase):
    def test_proves_spatial_comparison_only_when_coordinates_provided(self):
        result = inspect_coordinates(evidence(), source_sha256=SOURCE)
        self.assertEqual(result["relation"], "OPPOSITE_REGIONS")
        self.assertEqual(result["separation_grid_tiles"]["x"], 51)
        self.assertEqual(result["geometry_proof"], "UNVERIFIED_DECLARED_COORDINATES")
        self.assertFalse(result["ea_native_parser_proved_by_this_module"])
        self.assertEqual(result["lot_config_root_cause"], "UNKNOWN")

    def test_cross_floor_positions_still_compare_lot_planar_coordinates(self):
        result = inspect_coordinates(evidence(), source_sha256=SOURCE)
        self.assertEqual(result["pool_feature_id"], "POOL_A")
        self.assertEqual(result["wall_feature_id"], "WALL_TEST")
        self.assertFalse(result["game_input_authorized"])

    def test_close_coords_not_claimed_engine_adjacent(self):
        result = inspect_coordinates(evidence(5, 6), source_sha256=SOURCE)
        self.assertEqual(result["relation"], "NEAR_GRID_COORDINATES_NOT_ENGINE_ADJACENCY")

    def test_middle_distance_does_not_become_opposite(self):
        result = inspect_coordinates(evidence(19, 36), source_sha256=SOURCE)
        self.assertEqual(result["relation"], "SEPARATED_NOT_OPPOSITE_QUARTILES")

    def test_source_digest_mismatch_fails_closed(self):
        with self.assertRaisesRegex(LotGeometryError, "SOURCE_DIGEST_MISMATCH"):
            inspect_coordinates(evidence(), source_sha256="b" * 64)

    def test_outside_lot_grid_rejected(self):
        case = evidence()
        case["features"][1]["x"] = 64
        with self.assertRaisesRegex(LotGeometryError, "FEATURE_OUTSIDE_LOT"):
            inspect_coordinates(case, source_sha256=SOURCE)

    def test_duplicate_feature_identity_rejected(self):
        case = evidence()
        case["features"][1]["id"] = "POOL_A"
        with self.assertRaisesRegex(LotGeometryError, "FEATURE_ID_INVALID"):
            inspect_coordinates(case, source_sha256=SOURCE)

    def test_multiple_pools_cannot_be_silently_selected(self):
        case = evidence()
        case["features"].append({"id": "POOL_B", "kind": "POOL", "x": 8, "y": 4, "story": "BASEMENT_1"})
        with self.assertRaisesRegex(LotGeometryError, "SINGLE_POOL_AND_TARGET_WALL_REQUIRED"):
            inspect_coordinates(case, source_sha256=SOURCE)

    def test_claimed_native_not_self_certifying_without_independent_receipt(self):
        case = evidence()
        case["decoder_id"] = "native-tray-decoder"
        result = inspect_coordinates(case, source_sha256=SOURCE)
        self.assertEqual(result["geometry_proof"], "UNVERIFIED_DECLARED_COORDINATES")

    def test_trusted_ref_can_label_provider_data_but_not_gameplay(self):
        case = evidence()
        canonical = json.dumps(case, sort_keys=True, separators=(",", ":")).encode("utf-8")
        digest = hashlib.sha256(canonical).hexdigest()
        result = inspect_coordinates(case, source_sha256=SOURCE,
                                     trusted_evidence_hashes=frozenset({digest}))
        self.assertEqual(result["geometry_proof"], "TRUSTED_PROVIDER_EVIDENCE_REF_NOT_GAMEPLAY_CERT")
        self.assertFalse(result["ea_native_parser_proved_by_this_module"])

    def test_geometry_rejects_boolean_cell_coordinates(self):
        case = evidence()
        case["features"][0]["x"] = True
        with self.assertRaisesRegex(LotGeometryError, "FEATURE_OUTSIDE_LOT"):
            inspect_coordinates(case, source_sha256=SOURCE)

    def test_unsupported_geometry_frame_is_rejected(self):
        case = evidence()
        case["coordinate_frame"] = "SCREEN_PIXELS"
        with self.assertRaisesRegex(LotGeometryError, "UNSUPPORTED_COORDINATE_FRAME"):
            inspect_coordinates(case, source_sha256=SOURCE)


if __name__ == "__main__":
    unittest.main()
