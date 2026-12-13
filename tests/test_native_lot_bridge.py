"""Native decoder bridge fake-run tests; no .NET, game or network required."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile

from betterinstincts.native_lot_bridge import (
    NativeLotBridgeError, decode_explicit, _blueprint,
)
from betterinstincts.lot_artifact_intake import LotArtifactError


class NativeLotBridgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name)
        self.blueprint = b"synthetic-not-ea-blueprint"
        self.original = self.directory / "lot.blueprint"
        self.original.write_bytes(self.blueprint)
        self.archive = self.directory / "lot.zip"
        with zipfile.ZipFile(self.archive, "w") as contents:
            contents.writestr("lot.blueprint", self.blueprint)
            contents.writestr("lot.trayitem", b"lot-info")
            contents.writestr("lot.bpi", b"preview")

    def _fake(self, **overrides):
        digest = hashlib.sha256(self.blueprint).hexdigest()
        report = {
            "schema": "betterinstincts.native-lot-architecture/v1",
            "source_sha256": digest,
            "parser": "LlamaLogic.Architecture/1.0.0",
            "mutates_game": False,
            "gameplay_certified": False,
            "lot_size": {"x": 64, "z": 40},
            "pool_block_count": 1,
            "blocks": [
                {"id": 3, "kind": "POOL", "level": -1,
                 "has_floor": True, "loops": [[{"x": 5, "z": 7}]]},
                {"id": 12, "kind": "STANDARD", "level": -2,
                 "has_floor": False, "loops": [[{"x": 55, "z": 32}]]},
            ],
        }
        report.update(overrides)
        def runner(argv, **kwargs):
            self.assertEqual(argv[0], "dotnet")
            self.assertEqual(argv[-1], "-")
            self.assertIn("--no-restore", argv)
            self.assertEqual(kwargs["input"], self.blueprint)
            self.assertFalse(kwargs["check"])
            self.assertLessEqual(kwargs["timeout"], 35)
            return subprocess.CompletedProcess(argv, 0, stdout=json.dumps(report).encode())
        return runner

    def test_exact_original_blueprint_is_parsed_by_explicit_host_port(self):
        result = decode_explicit(self.original, runner=self._fake())
        self.assertEqual(result["pool_block_count"], 1)
        self.assertEqual(result["blocks"][1]["level"], -2)
        self.assertFalse(result["blocks"][1]["has_floor"])
        self.assertEqual(result["geometry_evidence"],
                         "THIRD_PARTY_ARCHITECTURE_DECODE_REQUIRES_HOST_AND_GAME_VERSION_VALIDATION")
        self.assertFalse(result["gameplay_certified"])

    def test_single_original_lot_zip_streams_blueprint_without_extraction(self):
        result = decode_explicit(self.archive, runner=self._fake())
        self.assertEqual(result["source_component_sha256"],
                         hashlib.sha256(self.blueprint).hexdigest())
        self.assertTrue(self.archive.is_file())
        self.assertFalse((self.directory / "objects").exists())
        self.assertEqual(len(list(self.directory.iterdir())), 2)

    def test_report_digest_mismatch_is_rejected(self):
        with self.assertRaisesRegex(NativeLotBridgeError, "PROVENANCE_INVALID"):
            decode_explicit(self.original, runner=self._fake(source_sha256="b" * 64))

    def test_executable_path_is_fixed_dotnet_no_shell(self):
        with self.assertRaisesRegex(NativeLotBridgeError, "RUNTIME_UNSUPPORTED"):
            decode_explicit(self.original, runner=self._fake(), runtime="powershell -c evil")

    def test_unknown_block_type_is_rejected(self):
        bad = [{"id": 1, "kind": "UNKNOWN", "level": -1,
                "has_floor": True, "loops": [[{"x": 5, "z": 6}]]}]
        with self.assertRaisesRegex(NativeLotBridgeError, "BLOCK_KIND_INVALID"):
            decode_explicit(self.original, runner=self._fake(blocks=bad, pool_block_count=0))

    def test_unverified_extreme_coordinates_are_rejected(self):
        bad = [{"id": 1, "kind": "POOL", "level": -1,
                "has_floor": True, "loops": [[{"x": 300, "z": 6}]]}]
        with self.assertRaisesRegex(NativeLotBridgeError, "SEGMENT_OUTSIDE_LOT"):
            decode_explicit(self.original, runner=self._fake(blocks=bad))

    def test_error_does_not_promote_bad_json_or_game_effect(self):
        with self.assertRaisesRegex(NativeLotBridgeError, "PROVENANCE_INVALID"):
            decode_explicit(self.original, runner=self._fake(gameplay_certified=True))

    def test_file_not_found_rejected_without_game_fallback(self):
        with self.assertRaisesRegex(NativeLotBridgeError, "NATIVE_INPUT_NOT_REGULAR"):
            decode_explicit(self.directory / "missing.blueprint", runner=self._fake())

    def test_unsafe_archive_member_rejected_before_third_party_execution(self):
        hostile = self.directory / "bad.zip"
        with zipfile.ZipFile(hostile, "w") as contents:
            contents.writestr("../evil.blueprint", b"unsafe")
        with self.assertRaisesRegex(LotArtifactError, "ZIP_ENTRY_PATH_UNSAFE"):
            decode_explicit(hostile, runner=self._fake())

    def test_no_auto_network_or_local_cleanup_on_runner_failure(self):
        def bad(argv, **kwargs):
            raise subprocess.TimeoutExpired(argv, 35)
        with self.assertRaisesRegex(NativeLotBridgeError, "EXECUTION_FAILED"):
            decode_explicit(self.original, runner=bad)
        self.assertEqual(self.original.read_bytes(), self.blueprint)




class NativeLotSpatialRelationTests(NativeLotBridgeTests):
    def test_native_pool_and_selected_wall_are_opposite_regions(self):
        from betterinstincts.native_lot_bridge import compare_pool_to_wall
        decoded = decode_explicit(self.original, runner=self._fake())
        result = compare_pool_to_wall(decoded, wall_block_id=12)
        self.assertEqual(result["relation"], "OPPOSITE_LOT_REGIONS")
        self.assertFalse(result["wall_has_floor"])
        self.assertTrue(result["requires_independent_host_validation"])
        self.assertEqual(result["underlying_settings_root_cause"], "NOT_ESTABLISHED")

    def test_wrong_wall_id_cannot_forge_target_selection(self):
        from betterinstincts.native_lot_bridge import compare_pool_to_wall
        decoded = decode_explicit(self.original, runner=self._fake())
        with self.assertRaisesRegex(NativeLotBridgeError, "TARGET_WALL_ID_NOT_FOUND"):
            compare_pool_to_wall(decoded, wall_block_id=900)

    def test_multiple_pools_require_explicit_identity(self):
        from betterinstincts.native_lot_bridge import compare_pool_to_wall
        decoded = decode_explicit(self.original, runner=self._fake())
        second = dict(decoded["blocks"][0], id=6)
        decoded["blocks"].append(second)
        with self.assertRaisesRegex(NativeLotBridgeError, "POOL_IDENTITY_AMBIGUOUS"):
            compare_pool_to_wall(decoded, wall_block_id=12)
        result = compare_pool_to_wall(decoded, wall_block_id=12, pool_block_id=3)
        self.assertEqual(result["pool_block_id"], 3)

    def test_untyped_target_cannot_influence_native_comparison(self):
        from betterinstincts.native_lot_bridge import compare_pool_to_wall
        decoded = decode_explicit(self.original, runner=self._fake())
        with self.assertRaisesRegex(NativeLotBridgeError, "TARGET_WALL_ID_INVALID"):
            compare_pool_to_wall(decoded, wall_block_id=True)


if __name__ == "__main__":
    unittest.main()
