"""Issue #402: direct Tray vs nested wrapper, Windows candidate and proof ceiling."""
from __future__ import annotations

import io
import json
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from betterinstincts.tray_install_audit import (
    TrayAuditError, audit_extracted_lot, propose_local_tray,
    summary_without_archive, windows_documents_known_folder,
)
from scripts import tray_install_audit


SAMPLE = {
    "0xABC.trayitem": b"typed lot information",
    "0xABC.blueprint": b"building footprint bytes",
    "0xABC.bpi": b"building room bytes",
}


def make_archive(root: Path, *, explicit_folder: bool = False) -> Path:
    path = root / "creator-lot.zip"
    with zipfile.ZipFile(path, "w") as archive:
        if explicit_folder:
            archive.writestr("Lot/", b"")
        for name, contents in SAMPLE.items():
            archive.writestr(("Lot/" if explicit_folder else "") + name, contents)
    return path


def write_parts(folder: Path, *, names: tuple[str, ...] | None = None) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name in names if names is not None else SAMPLE:
        (folder / name).write_bytes(SAMPLE[name])


class TrayInstallAuditTests(unittest.TestCase):
    def test_direct_root_is_hash_verified_not_game_verified(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "Documents" / "Electronic Arts" / "The Sims 4" / "Tray"
            archive = make_archive(base)
            write_parts(root)
            before = {n: (root / n).read_bytes() for n in SAMPLE}
            result = audit_extracted_lot(tray_root=root, archive_path=archive)
            self.assertEqual(result["state"], "DIRECT_TRAY_FILES_VERIFIED")
            self.assertEqual(len(result["direct"]["matching"]), 3)
            self.assertFalse(result["game_library_observed"])
            self.assertFalse(result["game_build_verified"])
            self.assertFalse(result["native_callback_verified"])
            self.assertFalse(result["restart_allowed"])
            self.assertFalse(result["move_allowed"])
            self.assertFalse(result["execute_allowed"])
            self.assertEqual(before, {n: (root / n).read_bytes() for n in SAMPLE})

    def test_nested_wrapper_detected_without_file_move(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "Tray"
            root.mkdir()
            archive = make_archive(base, explicit_folder=True)
            wrapper = root / "Lot"
            write_parts(wrapper)
            result = audit_extracted_lot(tray_root=root, archive_path=archive)
            self.assertEqual(result["state"], "ONE_WRAPPER_FOLDER_DETECTED")
            self.assertEqual(result["wrapper_candidates"], ["Lot"])
            self.assertEqual(list(root.iterdir()), [wrapper])
            self.assertFalse(result["move_allowed"])

    def test_partial_direct_lot_blocks_instead_of_auto_repair(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "Tray"
            root.mkdir()
            archive = make_archive(base)
            write_parts(root, names=("0xABC.trayitem",))
            write_parts(root / "creator", names=("0xABC.blueprint", "0xABC.bpi"))
            result = audit_extracted_lot(tray_root=root, archive_path=archive)
            self.assertEqual(result["state"], "PARTIAL_DIRECT_TRAY_HOLD")
            self.assertTrue((root / "creator" / "0xABC.bpi").is_file())

    def test_filename_collision_is_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "Tray"
            archive = make_archive(base)
            write_parts(root)
            (root / "0xABC.bpi").write_bytes(b"other user's lot data")
            result = audit_extracted_lot(tray_root=root, archive_path=archive)
            self.assertEqual(result["state"], "TRAY_FILE_COLLISION_HOLD")
            self.assertEqual((root / "0xABC.bpi").read_bytes(), b"other user's lot data")

    def test_duplicate_wrapper_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "Tray"
            root.mkdir()
            archive = make_archive(base)
            write_parts(root / "Creator1")
            write_parts(root / "Creator2")
            result = audit_extracted_lot(tray_root=root, archive_path=archive)
            self.assertEqual(result["state"], "MULTIPLE_WRAPPER_FOLDERS_HOLD")
            self.assertEqual(sorted(result["wrapper_candidates"]), ["Creator1", "Creator2"])

    def test_no_matching_files_never_promotes_lot(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "Tray"
            root.mkdir()
            archive = make_archive(base)
            result = audit_extracted_lot(tray_root=root, archive_path=archive)
            self.assertEqual(result["state"], "LOT_NOT_VERIFIED_IN_SELECTED_TRAY")
            self.assertFalse(result["game_library_observed"])

    def test_scoped_inventory_not_a_specific_creator_lot_proof(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "Tray"
            write_parts(root)
            result = summary_without_archive(tray_root=root)
            self.assertEqual(result["direct_lot_file_counts"][".trayitem"], 1)
            self.assertFalse(result["specific_archive_match_proved"])
            self.assertFalse(result["execute_allowed"])

    def test_safe_windows_documents_candidate_does_not_pretend_active_game_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            docs = Path(tmp) / "Documents"
            docs.mkdir()
            receipt = propose_local_tray(documents=docs)
            self.assertFalse(receipt["authoritative_active_game_folder"])
            self.assertFalse(receipt["exists"])
            self.assertFalse(receipt["execute_allowed"])
            self.assertTrue(receipt["tray_root"].endswith("Electronic Arts/The Sims 4/Tray"))

    def test_unavailable_native_api_cannot_be_faked(self):
        with patch("betterinstincts.tray_install_audit.sys.platform", "linux"):
            with self.assertRaisesRegex(TrayAuditError, "REQUIRES_WINDOWS"):
                windows_documents_known_folder()

    def test_not_a_tray_root_and_symlink_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            wrong = base / "Mods"
            wrong.mkdir()
            archive = make_archive(base)
            with self.assertRaisesRegex(TrayAuditError, "EXPLICIT_TRAY_ROOT"):
                audit_extracted_lot(tray_root=wrong, archive_path=archive)
            correct = base / "RealTray"
            correct.mkdir()
            link = base / "Tray"
            try:
                link.symlink_to(correct, target_is_directory=True)
            except (OSError, NotImplementedError):
                # Windows installations without developer-mode symlink rights
                # still certify the explicit-root refusal above.
                return
            with self.assertRaisesRegex(TrayAuditError, "EXPLICIT_TRAY_ROOT"):
                summary_without_archive(tray_root=link)

    def test_cli_returns_read_only_receipts_and_nonzero_on_wrapper(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "Tray"
            root.mkdir()
            archive = make_archive(base)
            write_parts(root / "PackedLot")
            output = io.StringIO()
            with redirect_stdout(output):
                code = tray_install_audit.main(["audit", "--tray", str(root),
                                                "--archive", str(archive)])
            self.assertEqual(code, 2)
            receipt = json.loads(output.getvalue())
            self.assertEqual(receipt["state"], "ONE_WRAPPER_FOLDER_DETECTED")
            self.assertFalse(receipt["move_allowed"])
            output = io.StringIO()
            with redirect_stdout(output):
                code = tray_install_audit.main(["inventory", "--tray", str(root)])
            self.assertEqual(code, 0)
            self.assertFalse(json.loads(output.getvalue())["specific_archive_match_proved"])

    def test_corrupt_archive_blocked_without_touching_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "Tray"
            root.mkdir()
            bad = base / "bad.zip"
            bad.write_bytes(b"not ZIP contents")
            before = bad.read_bytes()
            output = io.StringIO()
            with redirect_stdout(output):
                code = tray_install_audit.main(["audit", "--tray", str(root),
                                                "--archive", str(bad)])
            self.assertEqual(code, 2)
            self.assertEqual(json.loads(output.getvalue())["state"],
                             "TRAY_READ_ONLY_AUDIT_BLOCKED")
            self.assertEqual(bad.read_bytes(), before)
            self.assertEqual(list(root.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
