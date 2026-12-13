"""Source-level file picker tests, without requiring a Windows desktop."""
from __future__ import annotations

from pathlib import Path
import tempfile
import unittest
import zipfile

from scripts import lot_content_gui as gui
from betterinstincts.lot_artifact_intake import LotArtifactError


class LotContentFilePickerTests(unittest.TestCase):
    def test_read_only_preview_does_not_modify_source_or_create_cloud_state(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "original.zip"
            with zipfile.ZipFile(path, "w") as out:
                out.writestr("lot.blueprint", b"opaque")
                out.writestr("lot.trayitem", b"metadata")
                out.writestr("lot.bpi", b"picture")
            before = path.read_bytes()
            preview = gui.inspect_selection(str(path))
            self.assertEqual(preview["bundle_status"], "CANDIDATE_COMPLETE_LOT_BUNDLE")
            self.assertIsNone(preview["pool_wall_relation"])
            self.assertEqual(before, path.read_bytes())
            self.assertEqual(list(Path(root).iterdir()), [path])

    def test_malicious_zip_cannot_succeed_through_ui_helper(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "hostile.zip"
            with zipfile.ZipFile(path, "w") as out:
                out.writestr("../escape.blueprint", b"bad")
            with self.assertRaisesRegex(LotArtifactError, "ZIP_ENTRY_PATH_UNSAFE"):
                gui.inspect_selection(str(path))

    def test_cancel_file_picker_does_not_stage_anything(self):
        class FakeDialog:
            @staticmethod
            def askopenfilename(**kwargs):
                return ""
        self.assertEqual(gui.choose_lot_file(object(), filedialog=FakeDialog), "")


if __name__ == "__main__":
    unittest.main()
