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


if __name__ == "__main__":
    unittest.main()
