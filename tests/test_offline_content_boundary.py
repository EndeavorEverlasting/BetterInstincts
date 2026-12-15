"""Issue #402: fail closed for Gallery/Rune and prove offline Tray source safety."""
from __future__ import annotations

import copy
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from betterinstincts.offline_content_boundary import (
    OfflineContentError,
    assess_lot_source,
    assess_navigation,
    inspect_tray_archive,
    is_online_red_zone,
    load_contract,
)
from betterinstincts.fixed_ui_click_map import (
    empty_ledger, ensure_seeded_ledger, is_forbidden_target,
    load_contract as load_hud_contract, record_click_attempt,
    resolve_target_xy, FixedUiClickMapError,
)
from betterinstincts.scenes import classify, load_catalog, propose_transition


def bundle(path, names=None):
    names = names or ("0x01.trayitem", "0x02.blueprint", "0x03.bpi")
    with zipfile.ZipFile(path, "w") as archive:
        for idx, name in enumerate(names):
            archive.writestr(name, ("test data %s" % idx).encode())


def source(kind, **changed):
    return {**{
        "kind": kind,
        "source_ref": "candidate-opaque-001",
        "verified": True,
        "exact_game_build": "1.121.361.1020",
        "pack_compatible": True,
        "creator_permission": True,
    }, **changed}


class OfflineContentBoundaryTests(unittest.TestCase):
    def test_contract_cannot_drop_redzone_coverage(self):
        cfg = load_contract()
        self.assertTrue(cfg["deny_automatic_network"])
        self.assertTrue(cfg["deny_automatic_install"])
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.json"
            weak = copy.deepcopy(cfg)
            weak["red_zone_controls"].remove("live.top_gallery")
            p.write_text(json.dumps(weak))
            with self.assertRaisesRegex(OfflineContentError, "COVERAGE_LOST"):
                load_contract(p)

    def test_online_destinations_denied_even_in_offline_sessions(self):
        for target in ("gallery_home", "gallery_detail", "marketplace_home",
                       "rune_tab", "rune_profile", "live.top_gallery",
                       "gallery.online_tab", "gallery.rune_profile_tab",
                       "rune.friend", "account.online",
                       "ea.online_login", "marketplace.purchase", "Gallery", "Rune", "EA Gallery"):
            with self.subTest(target=target):
                result = assess_navigation(target, local_library_verified=True)
                self.assertEqual(result["state"], "DENY_ONLINE_RED_ZONE")
                self.assertTrue(result["blocked"])
                self.assertFalse(result["execute_allowed"])
                self.assertFalse(result["network_allowed"])

    def test_local_library_is_not_the_online_gallery(self):
        for name in ("library_home", "library_detail",
                     "gallery.my_library_search_field",
                     "gallery.my_library_search_clear"):
            with self.subTest(name=name):
                self.assertFalse(is_online_red_zone(name))
                self.assertTrue(assess_navigation(name)["blocked"])
                decision = assess_navigation(name, local_library_verified=True)
                self.assertFalse(decision["blocked"])
                self.assertFalse(decision["execute_allowed"])
                self.assertFalse(decision["network_allowed"])

    def test_online_role_cannot_be_laundered_through_local_library(self):
        for role in ("OPEN_RUNE_PROFILE", "OPEN_RUNE_TAB", "OPEN_ONLINE_ACCOUNT",
                     "OPEN_EA_STORE", "OPEN_GALLERY_COMMUNITY"):
            with self.subTest(role=role):
                result = assess_navigation("library.home", role=role,
                                           local_library_verified=True)
                self.assertEqual(result["state"], "DENY_ONLINE_RED_ZONE")
                self.assertFalse(result["execute_allowed"])

    def test_local_alias_casefold_requires_fresh_proof(self):
        for alias in (" Library.Home ", "LIBRARY_HOME", " gallery.my_library_search_field "):
            result = assess_navigation(alias)
            self.assertEqual(result["state"], "LOCAL_LIBRARY_REQUIRES_FRESH_PROOF")
            self.assertTrue(result["blocked"])
        self.assertFalse(assess_navigation(" Library.Home ",
                                          local_library_verified=True)["blocked"])

    def test_contract_rejects_local_online_alias_collision(self):
        with tempfile.TemporaryDirectory() as td:
            cfg = load_contract()
            p = Path(td) / "bad.json"
            cfg["local_scenes"].append("gallery_home")
            p.write_text(json.dumps(cfg), encoding="utf-8")
            with self.assertRaisesRegex(OfflineContentError, "ALIAS_CONFLICT"):
                load_contract(p)

    def test_seeded_ea_store_cannot_be_attested_as_safe_click(self):
        self.assertTrue(is_forbidden_target("live.top_ea_store"))
        ledger = ensure_seeded_ledger(empty_ledger())
        with self.assertRaises(FixedUiClickMapError):
            record_click_attempt(ledger, target_id="live.top_ea_store",
                                 client_xy=[1530, 22], classification="HIT")

    def test_role_attested_online_target_is_denied_not_text_search(self):
        self.assertTrue(is_online_red_zone("new-profile-control", role="OPEN_RUNE_PROFILE"))
        self.assertTrue(is_online_red_zone(""))
        self.assertFalse(is_online_red_zone("lot_with_Rune_in_name"))
        self.assertFalse(assess_navigation("main_menu")["execute_allowed"])

    def test_scene_graph_cannot_resurrect_gallery_transition(self):
        cfg = load_catalog()
        scene = next(row for row in cfg["scenes"] if row["id"] == "main_menu")
        known = classify(cfg, cfg["game_version"], scene["required_cues"])
        for target in ("gallery_home", "marketplace_home"):
            decision = propose_transition(cfg, known, target)
            self.assertEqual(decision["state"], "BLOCKED")
            self.assertEqual(decision["reason"], "ONLINE_CONTENT_RED_ZONE")
            self.assertFalse(decision["network_allowed"])
        local = propose_transition(cfg, known, "library_home")
        self.assertEqual(local["state"], "PROPOSED_MANUAL_ONLY")
        self.assertEqual(local["execution"], "MANUAL_ONLY")

    def test_fixed_gallery_target_forbidden_and_stale_ledger_not_a_bypass(self):
        cfg = load_hud_contract()
        self.assertEqual(cfg["seed_targets_1920x1080"]["live.top_gallery"]["status"],
                         "FORBIDDEN_AGENT_ONLINE")
        self.assertTrue(is_forbidden_target("live.top_gallery"))
        self.assertTrue(is_forbidden_target("rune.tab"))
        self.assertFalse(is_forbidden_target("gallery.my_library_search_field"))
        ledger = ensure_seeded_ledger(empty_ledger())
        ledger["targets"]["live.top_gallery"]["status"] = "VERIFIED_HIT"
        self.assertTrue(resolve_target_xy(ledger, "live.top_gallery")["denied"])
        with self.assertRaises(FixedUiClickMapError):
            record_click_attempt(ledger, target_id="live.top_gallery",
                                 client_xy=[1609, 22], classification="HIT")

    def test_complete_tray_bundle_is_readonly_and_has_content_hashes(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "candidate.zip"
            bundle(p, ("Folder/0x01.trayitem", "Folder/0x02.blueprint", "Folder/0x03.bpi",
                       "readme.txt"))
            before = p.read_bytes()
            result = inspect_tray_archive(p)
            self.assertEqual(result["state"], "OFFLINE_TRAY_STRUCTURE_VERIFIED")
            self.assertEqual(result["lot_component_counts"][".bpi"], 1)
            self.assertTrue(all(len(row["sha256"]) == 64 for row in result["contents"]))
            self.assertFalse(result["import_allowed"])
            self.assertFalse(result["game_compatibility_proved"])
            self.assertFalse(result["creator_rights_proved"])
            self.assertEqual(p.read_bytes(), before)
            self.assertEqual(sorted(x.name for x in Path(td).iterdir()), ["candidate.zip"])

    def test_explicit_safe_directory_entries_are_read_only(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "nested_creator_lot.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("Lot/", b"")
                archive.writestr("Lot/a.trayitem", b"lot metadata")
                archive.writestr("Lot/a.blueprint", b"lot footprint")
                archive.writestr("Lot/a.bpi", b"lot data")
            before = path.read_bytes()
            receipt = inspect_tray_archive(path)
            self.assertEqual(receipt["state"], "OFFLINE_TRAY_STRUCTURE_VERIFIED")
            self.assertEqual(len(receipt["contents"]), 3)
            self.assertFalse(receipt["import_allowed"])
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual([p.name for p in Path(td).iterdir()], ["nested_creator_lot.zip"])

    def test_unsafe_explicit_directory_entries_still_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            for i, directory in enumerate(("../outside/", "bad//folder/", "C:/root/")):
                path = Path(td) / ("bad_directory_%s.zip" % i)
                with zipfile.ZipFile(path, "w") as archive:
                    archive.writestr(directory, b"")
                    archive.writestr("lot.trayitem", b"metadata")
                    archive.writestr("lot.blueprint", b"footprint")
                    archive.writestr("lot.bpi", b"lot data")
                with self.subTest(directory=directory):
                    with self.assertRaisesRegex(OfflineContentError, "PATH_UNSAFE"):
                        inspect_tray_archive(path)

    def test_nonempty_explicit_directory_record_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad-folder.zip"
            with zipfile.ZipFile(p, "w") as archive:
                archive.writestr("Lot/", b"unexpected data")
                archive.writestr("Lot/l.trayitem", b"1")
                archive.writestr("Lot/l.blueprint", b"2")
                archive.writestr("Lot/l.bpi", b"3")
            with self.assertRaisesRegex(OfflineContentError, "UNSAFE_DIRECTORY_RECORD"):
                inspect_tray_archive(p)

    def test_archive_byte_buffer_is_read_exactly_once(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "stable.zip"
            bundle(p)
            original_read = Path.read_bytes
            seen = []
            def spy(path):
                if path == p:
                    seen.append(str(path))
                return original_read(path)
            with patch.object(Path, "read_bytes", new=spy):
                result = inspect_tray_archive(p)
            self.assertEqual(result["state"], "OFFLINE_TRAY_STRUCTURE_VERIFIED")
            self.assertEqual(len(seen), 1)

    def test_zip_slip_scripts_custom_content_and_missing_lot_fail(self):
        cases = [
            (("../save.trayitem", "normal.blueprint", "normal.bpi"), "PATH_UNSAFE"),
            (("lot.trayitem", "lot.blueprint", "lot.bpi", "evil.exe"), "TYPE_DENIED"),
            (("lot.trayitem", "lot.blueprint", "lot.bpi", "mod.package"), "TYPE_DENIED"),
            (("lot.trayitem", "lot.bpi"), "NOT_SINGLE_COMPLETE_LOT"),
            (("a/dup.bpi", "b/dup.bpi", "lot.trayitem", "lot.blueprint"), "DUPLICATE_BASENAME"),
        ]
        with tempfile.TemporaryDirectory() as td:
            for i, (names, expected) in enumerate(cases):
                p = Path(td) / ("%s.zip" % i)
                bundle(p, names)
                with self.subTest(names=names), self.assertRaisesRegex(OfflineContentError, expected):
                    inspect_tray_archive(p)

    def test_budget_denial_is_not_partial_extract_or_file_write(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "size.zip"
            bundle(p)
            cfg = copy.deepcopy(load_contract())
            cfg["archive"]["max_uncompressed_bytes"] = 3
            with self.assertRaisesRegex(OfflineContentError, "BUDGET"):
                inspect_tray_archive(p, cfg=cfg)
            self.assertEqual([x.name for x in Path(td).iterdir()], ["size.zip"])

    def test_online_listing_cannot_masquerade_as_offline_download(self):
        for kind in ("GALLERY_LISTING_ONLY", "UNVERIFIED_EXTERNAL_URL"):
            result = assess_lot_source(source(kind))
            self.assertEqual(result["state"], "NOT_A_LOCAL_ASSET")
            self.assertFalse(result["network_allowed"])
            self.assertFalse(result["import_allowed"])

    def test_reuse_precedence_and_external_rights(self):
        cases = [("NATIVE_INSTALLED_RESOURCE", "READ_ONLY_NATIVE_RESOURCE_INSPECTION", 1),
                 ("LOCAL_TRAY", "LOCAL_LOT_CANDIDATE", 2),
                 ("VERIFIED_CREATOR_TRAY", "STAGE_FOR_OPERATOR_REVIEW", 3)]
        for kind, state, priority in cases:
            with self.subTest(kind=kind):
                receipt = assess_lot_source(source(kind))
                self.assertEqual(receipt["state"], state)
                self.assertEqual(receipt["priority"], priority)
                self.assertFalse(receipt["import_allowed"])
                self.assertFalse(receipt["execute_allowed"])
        self.assertEqual(assess_lot_source(source("VERIFIED_CREATOR_TRAY",
                        creator_permission=False))["state"], "EXTERNAL_TRAY_UNVERIFIED")
        self.assertEqual(assess_lot_source(source("LOCAL_TRAY",
                        exact_game_build=None))["state"], "LOCAL_LOT_UNVERIFIED")
        self.assertEqual(assess_lot_source(source("LOCAL_LIBRARY_VISIBLE"))["state"],
                         "LOCAL_LIBRARY_VISUALLY_OBSERVED_NOT_ASSET_VERIFIED")
        with self.assertRaisesRegex(OfflineContentError, "UNKNOWN_LOT_SOURCE"):
            assess_lot_source(source("EA_GALLERY_DIRECT"))

    def test_host_effect_dispatch_rejects_injected_gallery_and_rune_routes(self):
        from unittest.mock import patch
        from scripts import host_menu
        malicious = {
            "state": "HOST_MENU_JOURNEY_PLANNED",
            "steps": [
                {"id": "open_load_game", "gate": "OPEN_LOAD_GAME",
                 "to": "load_game_picker", "execution": "HOST_SENDINPUT",
                 "click": [202, 575]},
                {"id": "open_gallery", "gate": "OPEN_GALLERY",
                 "to": "gallery_home", "execution": "HOST_SENDINPUT",
                 "click": [1609, 22]},
            ],
        }
        with patch.object(host_menu, "plan_journey", return_value=malicious):
            with self.assertRaisesRegex(host_menu.GateError, "ONLINE_CONTENT_RED_ZONE"):
                host_menu.run_journey(
                    journey="reboot", process_id=None, execute=False,
                    from_step=None, from_scene=None, run_id=None, settle_sec=0.5,
                )
        malicious["steps"][1] = {
            "id": "open_rune", "gate": "OPEN_RUNE_PROFILE",
            "to": "rune_profile", "execution": "HOST_SENDINPUT",
            "click": [1300, 20],
        }
        with patch.object(host_menu, "plan_journey", return_value=malicious):
            with self.assertRaisesRegex(host_menu.GateError, "ONLINE_CONTENT_RED_ZONE"):
                host_menu.run_journey(
                    journey="reboot", process_id=None, execute=False,
                    from_step=None, from_scene=None, run_id=None, settle_sec=0.5,
                )

    def test_host_menu_plan_refuses_hidden_online_gate_and_resume(self):
        from unittest.mock import patch
        from scripts import host_menu
        original = {
            "state": "HOST_MENU_JOURNEY_PLANNED",
            "steps": [{"id": "open_load_game", "to": "load_game_picker",
                       "gate": "OPEN_ONLINE_ACCOUNT", "execution": "HOST_SENDINPUT",
                       "click": [200, 575]}],
        }
        for gate in ("OPEN_ONLINE_ACCOUNT", "OPEN_GALLERY_COMMUNITY",
                     "OPEN_RUNE_TAB", "OPEN_EA_STORE"):
            changed = dict(original)
            changed["steps"] = [{**original["steps"][0], "gate": gate}]
            with self.subTest(gate=gate):
                with patch.object(host_menu, "plan_journey", return_value=changed):
                    with self.assertRaisesRegex(host_menu.GateError, "ONLINE_CONTENT_RED_ZONE"):
                        host_menu.run_journey(journey="reboot", process_id=None,
                                              execute=False, from_step=None,
                                              from_scene=None, run_id=None, settle_sec=0.5)
        resumed = dict(original)
        resumed["steps"] = [{**original["steps"][0], "gate": "RESUME"}]
        with patch.object(host_menu, "plan_journey", return_value=resumed):
            with self.assertRaisesRegex(host_menu.GateError, "HOST_MENU_FORBIDDEN_GATE"):
                host_menu.run_journey(journey="reboot", process_id=None,
                                      execute=False, from_step=None,
                                      from_scene=None, run_id=None, settle_sec=0.5)

    def test_cli_offline_route_denial_and_local_library_recovery(self):
        import io
        from contextlib import redirect_stdout
        from scripts.offline_content_boundary import main
        output = io.StringIO()
        with redirect_stdout(output):
            code = main(["route", "--target", "rune.tab"])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(output.getvalue())["state"], "DENY_ONLINE_RED_ZONE")
        output = io.StringIO()
        with redirect_stdout(output):
            code = main(["route", "--target", "library_home", "--local-library-verified"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output.getvalue())["state"], "LOCAL_LIBRARY_ADVISORY_ONLY")

    def test_cli_readonly_archive_inspection_has_no_import_effect(self):
        import io
        from contextlib import redirect_stdout
        from scripts.offline_content_boundary import main
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "lot.zip"
            bundle(path)
            output = io.StringIO()
            with redirect_stdout(output):
                code = main(["inspect", "--archive", str(path)])
            self.assertEqual(code, 0)
            receipt = json.loads(output.getvalue())
            self.assertEqual(receipt["state"], "OFFLINE_TRAY_STRUCTURE_VERIFIED")
            self.assertFalse(receipt["import_allowed"])
            self.assertEqual([p.name for p in Path(td).iterdir()], ["lot.zip"])

    def test_archive_path_and_zip_corruption_fail_closed(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.zip"
            p.write_bytes(b"not a zip")
            with self.assertRaisesRegex(OfflineContentError, "CORRUPT"):
                inspect_tray_archive(p)
            with self.assertRaisesRegex(OfflineContentError, "PATH_OR_SIZE_UNSAFE"):
                inspect_tray_archive(Path(td) / "missing.zip")


if __name__ == "__main__":
    unittest.main()
