"""Synthetic-only lot intake regression: never commit EA binary files to Git."""
from __future__ import annotations

import os
from pathlib import Path
import stat
import tempfile
import unittest
import zipfile

from betterinstincts.lot_artifact_intake import LotArtifactError, inspect, load_contract


class LotArtifactIntakeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def _zip(self, name="lot.zip", names=None, compression=zipfile.ZIP_STORED):
        entries = names if names is not None else {
            "Export/0xabc.blueprint": b"not-native-blueprint",
            "Export/0xabc.trayitem": b"not-native-tray",
            "Export/0xabc.bpi": b"fake-bpi",
        }
        path = self.root / name
        with zipfile.ZipFile(path, "w", compression=compression) as out:
            for member, data in entries.items():
                out.writestr(member, data)
        return path

    def test_contract_declares_no_binary_geometry_parser(self):
        spec = load_contract()
        self.assertEqual(spec["native_geometry_decoder"], "NOT_IMPLEMENTED_IN_THIS_ADAPTER")
        self.assertIn(".blueprint", spec["supported_extensions"])

    def test_one_complete_bundle_is_only_candidate_not_native_geometry(self):
        result = inspect(self._zip())
        self.assertEqual(result["bundle_status"], "CANDIDATE_COMPLETE_LOT_BUNDLE")
        self.assertEqual(result["component_count"], 3)
        self.assertEqual(result["native_geometry_state"], "NOT_DECODED")
        self.assertIsNone(result["pool_wall_relation"])
        self.assertFalse(result["safe_to_auto_install"])
        self.assertEqual(len(result["source_sha256"]), 64)

    def test_partial_bundle_does_not_claim_complete_lot(self):
        result = inspect(self._zip(names={"a.blueprint": b"a", "a.trayitem": b"b"}))
        self.assertEqual(result["bundle_status"], "INCOMPLETE_TRAY_LOT_COMPONENTS")

    def test_multiple_lots_are_ambiguous_not_silently_mixed(self):
        result = inspect(self._zip(names={
            "a.blueprint": b"a", "b.blueprint": b"b",
            "a.trayitem": b"c", "b.trayitem": b"d", "a.bpi": b"x",
        }))
        self.assertEqual(result["bundle_status"], "AMBIGUOUS_MULTIPLE_LOTS")

    def test_zip_traversal_is_denied(self):
        with self.assertRaisesRegex(LotArtifactError, "ZIP_ENTRY_PATH_UNSAFE"):
            inspect(self._zip(names={"../evil.blueprint": b"evil"}))

    def test_absolute_zip_member_is_denied(self):
        with self.assertRaisesRegex(LotArtifactError, "ZIP_ENTRY_PATH_UNSAFE"):
            inspect(self._zip(names={"/root/a.blueprint": b"x"}))

    def test_windows_zip_member_is_denied(self):
        with self.assertRaisesRegex(LotArtifactError, "ZIP_ENTRY_PATH_UNSAFE"):
            inspect(self._zip(names={r"C:\Users\lot.blueprint": b"x"}))

    def test_casefold_duplicate_zip_names_rejected(self):
        with self.assertRaisesRegex(LotArtifactError, "ZIP_DUPLICATE_CASEFOLD_NAME"):
            inspect(self._zip(names={"A.blueprint": b"a", "a.BLUEPRINT": b"b"}))

    def test_zip_member_symlink_rejected(self):
        path = self.root / "evil.zip"
        info = zipfile.ZipInfo("link.blueprint")
        info.create_system = 3
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        with zipfile.ZipFile(path, "w") as out:
            out.writestr(info, "target")
        with self.assertRaisesRegex(LotArtifactError, "ZIP_SYMLINK_REJECTED"):
            inspect(path)

    def test_zip_bomb_ratio_rejected(self):
        archive = self._zip(names={"a.blueprint": b"a" * 500_000},
                            compression=zipfile.ZIP_DEFLATED)
        with self.assertRaisesRegex(LotArtifactError, "ZIP_COMPRESSION_RATIO_REJECTED"):
            inspect(archive)

    def test_disallowed_executable_archive_member_rejected(self):
        with self.assertRaisesRegex(LotArtifactError, "ZIP_ENTRY_TYPE_UNSUPPORTED"):
            inspect(self._zip(names={"RunThis.exe": b"MZ"}))

    def test_explicit_directory_inspect_has_no_mutation(self):
        folder = self.root / "input"
        folder.mkdir()
        (folder / "x.trayitem").write_bytes(b"a")
        (folder / "x.blueprint").write_bytes(b"b")
        (folder / "x.bpi").write_bytes(b"c")
        result = inspect(folder)
        self.assertEqual(result["source_type"], "EXPLICIT_DIRECTORY")
        self.assertEqual(result["bundle_status"], "CANDIDATE_COMPLETE_LOT_BUNDLE")
        self.assertFalse(result["writes_to_sims"])

    def test_explicit_single_custom_content_is_quarantine_only(self):
        path = self.root / "x.ts4script"
        path.write_bytes(b"PK\x03\x04")
        result = inspect(path)
        self.assertEqual(result["bundle_status"], "CUSTOM_CONTENT_REVIEW_REQUIRED")
        self.assertFalse(result["safe_to_auto_install"])

    def test_protected_game_save_and_symlinks_not_accepted(self):
        path = self.root / "Slot_00000007.save"
        path.write_bytes(b"DBPF")
        with self.assertRaisesRegex(LotArtifactError, "INPUT_KIND_REJECTED"):
            inspect(path)
        other = self.root / "x.blueprint"
        other.write_bytes(b"x")
        link = self.root / "link.blueprint"
        try:
            link.symlink_to(other)
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks unavailable")
        with self.assertRaisesRegex(LotArtifactError, "INPUT_FILE_NOT_REGULAR"):
            inspect(link)



def _vint(number: int) -> bytes:
    pieces = []
    while number > 127:
        pieces.append((number & 127) | 128)
        number >>= 7
    pieces.append(number)
    return bytes(pieces)


def _field_varint(field: int, number: int) -> bytes:
    return _vint(field << 3) + _vint(number)


def _field_bytes(field: int, data: bytes) -> bytes:
    return _vint((field << 3) | 2) + _vint(len(data)) + data


def _synthetic_lot_metadata() -> bytes:
    import struct
    lot = _field_varint(2, 40) + _field_varint(3, 30)
    specific = _field_bytes(1, lot)
    metadata = (_field_varint(1, 1234) + _field_varint(2, 2)
                + _field_bytes(4, b"Gibbi Point - synthetic")
                + _field_bytes(10, specific))
    return struct.pack("<II", 0, len(metadata)) + metadata


class NativeTrayMetadataTests(unittest.TestCase):
    """Actual protobuf wire format is tested independently of opaque blueprint bytes."""

    def test_native_lot_record_identity_and_dimensions_not_floorplan(self):
        from betterinstincts.lot_artifact_intake import parse_trayitem_metadata
        result = parse_trayitem_metadata(_synthetic_lot_metadata())
        self.assertEqual(result["item_kind"], "LOT")
        self.assertEqual(result["lot_dimensions"], {"width": 40, "depth": 30})
        self.assertEqual(result["label"], "Gibbi Point - synthetic")
        self.assertEqual(result["metadata_proof"], "TRAYITEM_EXCHANGE_FIELDS_NOT_BLUEPRINT_GEOMETRY")

    def test_zip_inspector_embeds_sourced_native_metadata_and_remains_non_geometry(self):
        import tempfile
        from betterinstincts.lot_artifact_intake import inspect
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "lot.zip"
            with zipfile.ZipFile(path, "w") as writer:
                writer.writestr("lot.trayitem", _synthetic_lot_metadata())
                writer.writestr("lot.blueprint", b"opaque-data")
                writer.writestr("lot.bpi", b"image")
            result = inspect(path)
        self.assertEqual(result["tray_lot_metadata"]["lot_dimensions"], {"width": 40, "depth": 30})
        self.assertEqual(result["native_geometry_state"], "NOT_DECODED")
        self.assertIsNone(result["pool_wall_relation"])

    def test_malformed_protobuf_fails_closed(self):
        from betterinstincts.lot_artifact_intake import parse_trayitem_metadata, LotArtifactError
        import struct
        for bad in [b"", b"\x00"*8, struct.pack("<II", 0, 2) + b"\xff\xff",
                    struct.pack("<II", 2, 3) + b"abc"]:
            with self.subTest(bad=bad), self.assertRaises(LotArtifactError):
                parse_trayitem_metadata(bad)

    def test_unsupported_household_metadata_never_claims_a_lot(self):
        from betterinstincts.lot_artifact_intake import parse_trayitem_metadata
        import struct
        raw = _field_varint(2, 1) + _field_bytes(4, b"Household")
        result = parse_trayitem_metadata(struct.pack("<II", 0, len(raw)) + raw)
        self.assertEqual(result["item_kind"], "HOUSEHOLD")
        self.assertIsNone(result["lot_dimensions"])

    def test_bounded_protobuf_reader_rejects_truncated_nested_size(self):
        from betterinstincts.lot_artifact_intake import parse_trayitem_metadata, LotArtifactError
        import struct
        raw = _field_varint(2, 2) + _vint((10 << 3) | 2) + _vint(200) + b"X"
        with self.assertRaisesRegex(LotArtifactError, "TRAY_PROTOBUF_LENGTH_INVALID"):
            parse_trayitem_metadata(struct.pack("<II", 0, len(raw)) + raw)

    def test_unparseable_tray_item_is_not_silently_claimed_native(self):
        from betterinstincts.lot_artifact_intake import inspect
        import tempfile
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "one.trayitem"
            p.write_bytes(b"not-a-valid-trayitem")
            result = inspect(p)
        self.assertIsNone(result["tray_lot_metadata"])
        self.assertEqual(result["native_geometry_state"], "NOT_DECODED")


if __name__ == "__main__":
    unittest.main()
