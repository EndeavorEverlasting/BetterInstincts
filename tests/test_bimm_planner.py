"""BIMM planner tests: exact claims, stable impact and no game/save writes."""
from __future__ import annotations

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest

from betterinstincts.bimm import BIMM, BIMMError
from betterinstincts.bimm_planner import dependency_graph, patch_migration
from scripts.bimm import main as cli

BUILD = "1.121.342.1030"
NEXT = "1.122.1.1000"


class BIMMPlannerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.mods = self.base / "Mods"
        self.mods.mkdir()
        self.library = self.base / "LocalLibrary"
        self.app = BIMM(self.mods, self.library, BUILD, packs=["EP01"])
        self.binary = self.base / "test.package"
        self.binary.write_bytes(b"DBPF" + b"test-manifest")
        self.saves = self.base / "Saves"
        self.saves.mkdir()
        self.user_save = self.saves / "Slot_00000007.save"
        self.user_save.write_bytes(b"protected-save")
        self.other_mod = self.mods / "Foreign.package"
        self.other_mod.write_bytes(b"foreign-must-survive")

    def add(self, mod, version="1.0", builds=(BUILD,), packs=(), requires=()):
        return self.app.import_release(mod, version, [self.binary],
                                       builds=builds, packs=packs, requires=requires)

    def test_empty_plan_never_creates_library_or_mods(self):
        graph = dependency_graph(self.app)
        self.assertEqual(graph["status"], "DECLARED_MATCH_NOT_GAME_CERTIFIED")
        self.assertEqual(graph["nodes"], [])
        self.assertEqual(graph["changes"], [])
        self.assertFalse(self.library.exists())
        self.assertFalse((self.mods / "BIMM").exists())

    def test_known_exact_patch_graph_and_diff(self):
        self.add("alpha")
        graph = dependency_graph(self.app, selections={"alpha": "1.0"})
        self.assertEqual(graph["nodes"][0]["patch_evidence"], "EXACT_DECLARED_MATCH_NOT_CERTIFIED")
        self.assertEqual(graph["status"], "DECLARED_MATCH_NOT_GAME_CERTIFIED")
        self.assertEqual(graph["changes"][0]["action"], "ADD")
        self.assertFalse(graph["mutation_authorized"])
        self.assertFalse((self.mods / "BIMM").exists())

    def test_missing_and_wrong_version_dependencies(self):
        self.add("base", "1.0")
        self.add("base", "2.0")
        self.add("addon", requires=({"mod_id": "base", "versions": ["1.0"]},))
        absent = dependency_graph(self.app, selections={"addon": "1.0"})
        self.assertEqual(absent["dependencies"][0]["status"], "MISSING")
        self.assertEqual(absent["status"], "BLOCKED")
        wrong = dependency_graph(self.app, selections={"addon": "1.0", "base": "2.0"})
        self.assertEqual(wrong["dependencies"][0]["status"], "WRONG_VERSION")
        self.assertEqual(wrong["status"], "BLOCKED")

    def test_reverse_dependents_and_cycle_are_explainable(self):
        self.add("base")
        self.add("middle", requires=({"mod_id": "base", "versions": ["1.0"]},))
        self.add("top", requires=({"mod_id": "middle", "versions": ["1.0"]},))
        graph = dependency_graph(self.app, selections={
            "base": "1.0", "middle": "1.0", "top": "1.0"
        })
        self.assertEqual(graph["reverse_dependents"]["base"], ["middle", "top"])
        self.assertEqual(graph["cycles"], [])
        self.add("one", requires=({"mod_id": "two", "versions": ["1.0"]},))
        self.add("two", requires=({"mod_id": "one", "versions": ["1.0"]},))
        graph = dependency_graph(self.app, selections={"one": "1.0", "two": "1.0"})
        self.assertEqual(graph["cycles"], [["one", "two"]])
        self.assertEqual(graph["status"], "REVIEW_REQUIRED")

    def test_patch_unknown_and_known_mismatch_are_separate(self):
        self.add("known")
        self.add("unknown", builds=())
        mismatch = dependency_graph(self.app, selections={"known": "1.0"}, game_build=NEXT)
        self.assertEqual(mismatch["status"], "BLOCKED")
        self.assertEqual(mismatch["blockers"][0]["code"], "EXACT_PATCH_NOT_DECLARED_COMPATIBLE")
        unknown = dependency_graph(self.app, selections={"unknown": "1.0"})
        self.assertEqual(unknown["status"], "REVIEW_REQUIRED")
        self.assertEqual(unknown["warnings"][0]["code"], "UNKNOWN_PATCH_CLAIM")

    def test_missing_pack_never_treated_as_patch_compatible(self):
        self.add("deluxe", packs=["EP02"])
        graph = dependency_graph(self.app, selections={"deluxe": "1.0"})
        self.assertEqual(graph["status"], "BLOCKED")
        self.assertEqual(graph["nodes"][0]["missing_packs"], ["EP02"])

    def test_management_hash_drift_blocks_planning(self):
        self.add("owned")
        self.app.install("owned", "1.0", game_stopped=True)
        managed = next((self.mods / "BIMM").iterdir())
        managed.write_bytes(b"tampered")
        with self.assertRaisesRegex(BIMMError, "MANAGED_CONTENT_DRIFT"):
            dependency_graph(self.app)

    def test_migration_exact_cached_candidate_is_review_only(self):
        self.add("alpha", "1.0")
        self.add("alpha", "2.0", builds=(NEXT,))
        self.app.install("alpha", "1.0", game_stopped=True)
        before = (self.library / "state.json").read_bytes()
        report = patch_migration(self.app, target_build=NEXT)
        self.assertEqual(report["status"], "MANUAL_REVIEW_REQUIRED")
        self.assertEqual(report["candidate_switches"], {"alpha": "2.0"})
        self.assertEqual(report["actions"][0]["status"], "SINGLE_CACHED_CANDIDATE_REVIEW")
        self.assertEqual(report["cohort_graph"]["changes"][0]["action"], "SWITCH")
        self.assertFalse(report["automatic_switch_authorized"])
        self.assertEqual(before, (self.library / "state.json").read_bytes())
        self.assertFalse(report["gameplay_certified"])

    def test_migration_multiple_matches_do_not_guess(self):
        self.add("alpha", "1.0")
        self.add("alpha", "2.0", builds=(NEXT,))
        self.add("alpha", "3.0", builds=(NEXT,))
        self.app.install("alpha", "1.0", game_stopped=True)
        report = patch_migration(self.app, target_build=NEXT)
        self.assertEqual(report["status"], "BLOCKED")
        self.assertEqual(report["candidate_switches"], {})
        self.assertEqual(report["unresolved_mods"], ["alpha"])
        self.assertEqual(report["actions"][0]["status"], "AMBIGUOUS_CACHED_CANDIDATES")

    def test_migration_missing_claim_and_packs_block(self):
        self.add("alpha")
        self.app.install("alpha", "1.0", game_stopped=True)
        self.assertEqual(patch_migration(self.app, target_build=NEXT)["status"], "BLOCKED")
        self.app.uninstall("alpha", game_stopped=True)
        with_pack = BIMM(self.mods, self.library, BUILD, packs=["EP01", "EP02"])
        with_pack.import_release("beta", "1.0", [self.binary],
                                 builds=(BUILD, NEXT), packs=["EP02"])
        with_pack.install("beta", "1.0", game_stopped=True)
        result = patch_migration(with_pack, target_build=NEXT, target_packs=["EP01"])
        self.assertEqual(result["status"], "BLOCKED")
        self.assertEqual(result["actions"][0]["status"], "NO_EXACT_PATCH_CANDIDATE")
        self.assertIn("PACKS_MISSING", [row["code"] for row in
                                       result["cohort_graph"]["blockers"]])
        self.assertEqual(self.user_save.read_bytes(), b"protected-save")
        self.assertEqual(self.other_mod.read_bytes(), b"foreign-must-survive")

    def test_migration_aggregate_dependency_violation_vetoes_unique_choice(self):
        self.add("base", "1.0", builds=(BUILD, NEXT))
        self.add("dependent", "1.0", requires=({"mod_id": "base", "versions": ["1.0"]},))
        self.add("dependent", "2.0", builds=(NEXT,),
                 requires=({"mod_id": "base", "versions": ["2.0"]},))
        self.app.apply_profile({"base": "1.0", "dependent": "1.0"}, game_stopped=True)
        result = patch_migration(self.app, target_build=NEXT)
        self.assertEqual(result["status"], "BLOCKED")
        self.assertEqual(result["candidate_switches"], {"dependent": "2.0"})
        self.assertIn("DEPENDENCY_WRONG_VERSION",
                      [x["code"] for x in result["cohort_graph"]["blockers"]])

    def test_recovery_hold_prevents_planning_without_mutation(self):
        self.add("alpha")
        self.app.install("alpha", "1.0", game_stopped=True)
        (self.library / "active-transaction.json").write_text("{}", encoding="utf-8")
        with self.assertRaisesRegex(BIMMError, "UNFINISHED_TRANSACTION"):
            dependency_graph(self.app)
        self.assertTrue((self.library / "active-transaction.json").exists())

    def test_invalid_target_and_selector_deny(self):
        with self.assertRaisesRegex(BIMMError, "INVALID_TARGET_EXACT"):
            patch_migration(self.app, target_build="latest")
        with self.assertRaisesRegex(BIMMError, "INVALID_TARGET_PACK"):
            patch_migration(self.app, target_build=NEXT, target_packs=["../../saves"])
        with self.assertRaisesRegex(BIMMError, "INVALID_PLANNED"):
            dependency_graph(self.app, selections={"../escape": "1.0"})

    def test_cli_json_graph_and_migration_without_install(self):
        args = ["--mods-root", str(self.mods), "--library-root", str(self.library),
                "--game-build", BUILD]
        self.add("alpha")
        out = io.StringIO()
        with redirect_stdout(out):
            code = cli([*args, "graph", "--select", "alpha=1.0"])
        self.assertEqual(code, 0)
        self.assertFalse(json.loads(out.getvalue())["mutation_authorized"])
        out = io.StringIO()
        with redirect_stdout(out):
            code = cli([*args, "migrate", "--target-build", NEXT])
        self.assertEqual(code, 0)
        self.assertFalse(json.loads(out.getvalue())["gameplay_certified"])
        self.assertFalse((self.mods / "BIMM").exists())


if __name__ == "__main__":
    unittest.main()
