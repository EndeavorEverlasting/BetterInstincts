"""BIMM custom-content refresh governance; no native game or filesystem effects."""
import json
from pathlib import Path
import unittest
from io import StringIO
from contextlib import redirect_stdout

from betterinstincts.bimm_content_refresh import (
    SCHEMA, PRODUCT, assess_refresh, infer_content_kind,
)

REPO = Path(__file__).resolve().parents[1]


class ContentRefreshTests(unittest.TestCase):
    def test_product_name_is_canonical(self):
        self.assertEqual(PRODUCT, "BetterInstincts Mod Manager (BIMM)")

    def test_contract_matches_evaluator(self):
        policy = json.loads((REPO / "contracts/bimm-content-refresh.v1.json").read_text())
        self.assertEqual(policy["product"], "BetterInstincts Mod Manager")
        self.assertEqual(policy["integration"]["restart_implementation"], "NOT_IMPLEMENTED")
        self.assertEqual(policy["proof_ceiling"], "SOURCE_READ_ONLY_CANDIDATE_NOT_HOST_OR_GAME_CERTIFIED")

    def test_filename_only_distinguishes_tray_package_and_script(self):
        self.assertEqual(infer_content_kind("gym.trayitem")["kind"], "TRAY_UNCLASSIFIED")
        self.assertEqual(infer_content_kind("foo.blueprint")["kind"], "TRAY_UNCLASSIFIED")
        self.assertEqual(infer_content_kind("cc.package")["kind"], "PACKAGE_UNCLASSIFIED")
        self.assertEqual(infer_content_kind("mod.ts4script")["kind"], "SCRIPT_MOD")
        self.assertEqual(infer_content_kind("gym.zip")["kind"], "UNKNOWN")
        self.assertFalse(infer_content_kind("mod.ts4script")["install_authorized"])

    def test_filename_cannot_be_path_or_traversal(self):
        for name in ("../gym.trayitem", r"C:\game\mod.package", "", "../", "/etc/passwd"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                infer_content_kind(name)

    def test_player_can_reuse_visible_content_without_restart(self):
        out = assess_refresh(content_kind="TRAY_LOT", import_complete=True,
                             game_running=True, content_visible=True)
        self.assertEqual(out["state"], "CONTENT_ALREADY_VISIBLE")
        self.assertEqual(out["refresh_path"], "NONE")
        self.assertFalse(out["restart_candidate"])

    def test_unverified_import_does_not_trigger_restart(self):
        out = assess_refresh(content_kind="TRAY_LOT", game_running=True,
                             content_visible=False)
        self.assertEqual(out["state"], "VERIFY_IMPORT_COMPLETION")
        self.assertFalse(out["restart_candidate"])

    def test_unknown_zip_or_custom_type_holds_instead_of_guessing(self):
        out = assess_refresh(content_kind="UNKNOWN", import_complete=True,
                             game_running=True, content_visible=False)
        self.assertEqual(out["state"], "UNCLASSIFIED_CONTENT")
        self.assertFalse(out["restart_candidate"])
        with self.assertRaises(ValueError):
            assess_refresh(content_kind="SHADY_SCRIPT", import_complete=True)

    def test_stopped_game_needs_normal_launch_not_restart(self):
        out = assess_refresh(content_kind="PACKAGE_CC", import_complete=True,
                             game_running=False, content_visible=False)
        self.assertEqual(out["refresh_path"], "NEXT_NORMAL_LAUNCH")
        self.assertFalse(out["restart_candidate"])

    def test_game_process_unknown_holds(self):
        out = assess_refresh(content_kind="SCRIPT_MOD", import_complete=True,
                             content_visible=False)
        self.assertEqual(out["state"], "GAME_PROCESS_UNOBSERVED")

    def test_absent_visibility_evidence_holds(self):
        out = assess_refresh(content_kind="TRAY_ROOM", import_complete=True,
                             game_running=True)
        self.assertEqual(out["state"], "VISIBILITY_UNOBSERVED")

    def test_main_menu_attempt_is_not_full_process_restart(self):
        out = assess_refresh(content_kind="TRAY_LOT", import_complete=True,
                             game_running=True, content_visible=False,
                             main_menu_retry=True)
        self.assertEqual(out["refresh_path"], "FULL_GAME_PROCESS_RESTART_CANDIDATE")
        self.assertFalse(out["execute_allowed"])
        self.assertIn("SAVE_PERSISTED_CURRENT", out["missing_gates"])

    def test_observed_restart_and_new_visibility_is_successful(self):
        out = assess_refresh(content_kind="TRAY_LOT", import_complete=True,
                             game_running=True, content_visible=True,
                             main_menu_retry=True, full_process_restart_attempted=True)
        self.assertEqual(out["state"], "VISIBLE_AFTER_RESTART_REPORTED")
        self.assertFalse(out["restart_candidate"])

    def test_restart_failure_cannot_loop(self):
        out = assess_refresh(content_kind="TRAY_LOT", import_complete=True,
                             game_running=True, content_visible=False,
                             full_process_restart_attempted=True)
        self.assertEqual(out["state"], "RESTART_UNSUCCESSFUL_NO_BLIND_RETRY")
        self.assertFalse(out["restart_candidate"])

    def test_in_game_gallery_item_requeries_first(self):
        out = assess_refresh(content_kind="IN_GAME_LIBRARY_ITEM", import_complete=True,
                             game_running=True, content_visible=False)
        self.assertEqual(out["state"], "REQUERY_IN_GAME_LIBRARY_FIRST")

    def test_package_and_script_have_same_interop_protections(self):
        for kind in ("TRAY_ROOM", "TRAY_HOUSEHOLD", "PACKAGE_CC",
                     "PACKAGE_UNCLASSIFIED", "PACKAGE_GAME_MOD", "SCRIPT_MOD"):
            with self.subTest(kind=kind):
                out = assess_refresh(content_kind=kind, import_complete=True,
                                     game_running=True, content_visible=False)
                self.assertTrue(out["restart_candidate"])
                self.assertEqual(out["state"], "RESTART_DEFERRED_RETAIN_INTENT")
                self.assertFalse(out["execute_allowed"])

    def ready(self, **changes):
        values = dict(
            content_kind="TRAY_LOT", import_complete=True,
            game_running=True, content_visible=False,
            save_state="PERSISTED_CURRENT", current_save_revision_verified=True,
            idle_ms=15000, operator_busy=False, restart_opt_in=True,
            process_identity_verified=True, scene_safe=True,
            desktop_owner_available=True, effects_reconciled=True,
        )
        values.update(changes)
        return assess_refresh(**values)

    def test_all_caller_gates_only_admit_host_revalidation_not_restart(self):
        out = self.ready()
        self.assertEqual(out["state"], "HOST_REVALIDATION_AND_SEPARATE_RESTART_AUTHORITY_REQUIRED")
        self.assertEqual(out["missing_gates"], [])
        self.assertFalse(out["execute_allowed"])
        self.assertFalse(out["gameplay_certified"])
        self.assertEqual(out["evidence"], "CALLER_REPORTED_NOT_HOST_CERTIFIED")

    def test_before_15_seconds_does_not_qualify(self):
        out = self.ready(idle_ms=14999)
        self.assertIn("TRUSTED_IDLE_GE_15000", out["missing_gates"])

    def test_active_voice_or_unknown_presence_defers(self):
        for busy in (True, None):
            with self.subTest(busy=busy):
                out = self.ready(operator_busy=busy)
                self.assertIn("OPERATOR_NOT_BUSY", out["missing_gates"])

    def test_save_in_progress_dirty_or_unknown_defers(self):
        for saved in ("UNSAVED", "SAVING", "FAILED", "UNKNOWN"):
            with self.subTest(saved=saved):
                out = self.ready(save_state=saved)
                self.assertIn("SAVE_PERSISTED_CURRENT", out["missing_gates"])
        out = self.ready(current_save_revision_verified=False)
        self.assertIn("CURRENT_SAVE_REVISION", out["missing_gates"])

    def test_no_opt_in_or_stale_pid_or_busy_lease_defers(self):
        for key, expected in (
            ("restart_opt_in", "EXPLICIT_OPT_IN"),
            ("process_identity_verified", "FRESH_PROCESS_IDENTITY"),
            ("desktop_owner_available", "EXCLUSIVE_DESKTOP_OWNER_AVAILABLE"),
            ("scene_safe", "SAFE_SCENE_AND_NO_UNSAVED_BUILD_EDITS"),
            ("effects_reconciled", "PENDING_EFFECTS_RECONCILED"),
        ):
            with self.subTest(key=key):
                out = self.ready(**{key: False})
                self.assertIn(expected, out["missing_gates"])

    def test_bad_flags_never_silently_coerce(self):
        for params in ({"idle_ms": True}, {"operator_busy": "false"},
                       {"game_running": 1}, {"save_state": "SAVED_I_THINK"}):
            with self.subTest(params=params), self.assertRaises(ValueError):
                assess_refresh(content_kind="TRAY_LOT", **params)

    def test_cli_preview_is_read_only(self):
        from scripts.bimm import main
        buf = StringIO()
        with redirect_stdout(buf):
            code = main(["refresh-plan", "--kind", "TRAY_LOT",
                         "--import-complete", "--game-running", "yes",
                         "--visible", "no", "--main-menu-retry"])
        self.assertEqual(code, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["schema"], SCHEMA)
        self.assertEqual(data["state"], "RESTART_DEFERRED_RETAIN_INTENT")
        self.assertFalse(data["execute_allowed"])


if __name__ == "__main__":
    unittest.main()
