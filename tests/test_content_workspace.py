"""Per-installation profile lot+CC staging is private, explicit and add-only."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from betterinstincts.content_workspace import (
    ContentWorkspaceError, profile_path, stage_artifact, view_workspace, workspace_root,
)
from betterinstincts.installation_profiles import create_profile


class ContentWorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.root = self.home / "private-content"
        self.settings = self.home / "settings" / "settings.v1.json"
        self.lot = self.home / "one_lot.zip"
        with zipfile.ZipFile(self.lot, "w") as writer:
            writer.writestr("lot.blueprint", b"blueprint")
            writer.writestr("lot.trayitem", b"trayitem")
            writer.writestr("lot.bpi", b"image")

    def _opts(self, profile="default"):
        return {"profile_id": profile, "settings_file": self.settings, "root": self.root}

    def test_portable_default_roots_do_not_point_to_sims_data(self):
        win = workspace_root(platform="win32", home=self.home,
                             environment={"LOCALAPPDATA": str(self.home / "AppData" / "Local")})
        linux = workspace_root(platform="linux", home=self.home, environment={})
        mac = workspace_root(platform="darwin", home=self.home, environment={})
        self.assertIn("BetterInstincts", str(win))
        self.assertIn("betterinstincts", str(linux))
        self.assertIn("Application Support", str(mac))
        for path in (win, linux, mac):
            self.assertNotIn("Electronic Arts", str(path))

    def test_preview_does_not_create_directories(self):
        result = stage_artifact(self.lot, **self._opts())
        self.assertEqual(result["state"], "DRY_RUN")
        self.assertFalse(self.root.exists())
        self.assertTrue(self.lot.is_file())

    def test_stage_writes_only_private_content_addressed_blob(self):
        before = self.lot.read_bytes()
        outcome = stage_artifact(self.lot, apply=True, **self._opts())
        self.assertEqual(outcome["state"], "STAGED_VERIFIED_LOCAL_ONLY")
        self.assertFalse(outcome["sims_modified"])
        self.assertFalse(outcome["drive_modified"])
        home = profile_path("default", settings_file=self.settings, root=self.root)
        target = home / "objects" / outcome["filename"]
        self.assertEqual(target.read_bytes(), before)
        self.assertEqual(before, self.lot.read_bytes())
        self.assertEqual(hashlib.sha256(target.read_bytes()).hexdigest(), outcome["source_sha256"])
        self.assertEqual(view_workspace(**self._opts())["revision"], 1)

    def test_same_content_idempotent_after_readback(self):
        first = stage_artifact(self.lot, apply=True, **self._opts())
        second = stage_artifact(self.lot, apply=True, **self._opts())
        self.assertEqual(first["manifest_revision"], second["manifest_revision"])
        self.assertEqual(len(view_workspace(**self._opts())["objects"]), 1)

    def test_stale_revision_denies_new_writes(self):
        stage_artifact(self.lot, apply=True, **self._opts())
        content = self.home / "a.blueprint"
        content.write_bytes(b"new")
        with self.assertRaisesRegex(ContentWorkspaceError, "EXPECTED_REVISION_CONFLICT"):
            stage_artifact(content, apply=True, expected_revision=0, **self._opts())
        self.assertEqual(view_workspace(**self._opts())["revision"], 1)

    def test_two_profiles_cannot_see_each_others_objects(self):
        create_profile("alpha", self.settings)
        create_profile("beta", self.settings)
        stage_artifact(self.lot, apply=True, **self._opts("alpha"))
        self.assertEqual(len(view_workspace(**self._opts("alpha"))["objects"]), 1)
        self.assertEqual(len(view_workspace(**self._opts("beta"))["objects"]), 0)
        self.assertFalse(profile_path("beta", settings_file=self.settings, root=self.root).exists())

    def test_unknown_profile_is_not_silently_created(self):
        with self.assertRaisesRegex(Exception, "PROFILE_NOT_FOUND"):
            view_workspace(**self._opts("absent"))

    def test_corrupt_manifest_denied_without_reset(self):
        home = profile_path("default", settings_file=self.settings, root=self.root)
        home.mkdir(parents=True)
        path = home / "index.v1.json"
        path.write_text("{malformed", encoding="utf-8")
        with self.assertRaisesRegex(ContentWorkspaceError, "INDEX_MALFORMED"):
            stage_artifact(self.lot, apply=True, **self._opts())
        self.assertEqual(path.read_text(), "{malformed")

    def test_repo_checkout_not_storage(self):
        from betterinstincts.content_workspace import REPO
        with self.assertRaisesRegex(ContentWorkspaceError, "REPO_WORKTREE"):
            profile_path("default", settings_file=self.settings, root=REPO / "staged")

    def test_game_data_not_storage(self):
        game_dir = self.home / "Documents" / "Electronic Arts" / "The Sims 4" / "Mods"
        with self.assertRaisesRegex(ContentWorkspaceError, "EA_GAME_DATA"):
            profile_path("default", settings_file=self.settings, root=game_dir)

    def test_directory_stage_requires_explicit_archive(self):
        with self.assertRaisesRegex(ContentWorkspaceError, "DIRECTORY_ZIP_FIRST"):
            stage_artifact(self.home, apply=True, **self._opts())

    def test_locked_profile_does_not_remove_foreign_lock(self):
        home = profile_path("default", settings_file=self.settings, root=self.root)
        home.mkdir(parents=True)
        lock = home / ".index.lock"
        lock.write_text("another writer")
        with self.assertRaisesRegex(ContentWorkspaceError, "WORKSPACE_WRITER_BUSY"):
            stage_artifact(self.lot, apply=True, **self._opts())
        self.assertEqual(lock.read_text(), "another writer")


if __name__ == "__main__":
    unittest.main()
