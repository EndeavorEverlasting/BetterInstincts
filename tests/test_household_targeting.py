"""Household lifecycles default to everyone and never widen a bad subset."""
import contextlib
import io
import json
import unittest
from unittest.mock import patch

from betterinstincts.diy_skill_force import DiySkillForceError, plan_household_skill_force
from betterinstincts.household_targeting import HouseholdTargetingError, select_targets
from scripts import diy_skill_force as executor

MEMBERS = [
    {"key": "sim-1", "name": "Ada Example", "life_stage": "elder", "employment": "retired", "groups": ["grandparents"]},
    {"key": "sim-2", "name": "Bo Example", "aliases": ["Bo Former"], "life_stage": "adult", "employment": "employed"},
    {"key": "sim-3", "name": "Cy Example", "life_stage": "teen"},
]


class SelectTargetsTests(unittest.TestCase):
    def targets(self, **kw):
        return select_targets(MEMBERS, **kw)["targets"]

    def test_default_is_whole_household(self):
        self.assertEqual(select_targets(MEMBERS), {
            "scope": "WHOLE_HOUSEHOLD", "targets": ["sim-1", "sim-2", "sim-3"], "protected": []})

    def test_every_selector_form(self):
        for selector, key in (("SIM-1", "sim-1"), ("ada", "sim-1"), ("Bo Former", "sim-2"),
                              ("grandparents", "sim-1"), ("life_stage:teen", "sim-3"), ("employed", "sim-2")):
            self.assertEqual(self.targets(only=[selector]), [key], selector)

    def test_household_order_and_exclusion(self):
        self.assertEqual(self.targets(only=["cy", "ada"]), ["sim-1", "sim-3"])
        result = select_targets(MEMBERS, exclude=["teen"])
        self.assertEqual((result["targets"], result["protected"]), (["sim-1", "sim-2"], ["sim-3"]))

    def test_bad_selectors_never_widen(self):
        for kw in ({"only": []}, {"only": [""]}, {"only": ["nobody"]}, {"only": "ada"}, {"exclude": []},
                   {"only": ["ada"], "exclude": ["ada"]}, {"only": ["group:ada"]}):
            with self.assertRaises(HouseholdTargetingError, msg=kw):
                select_targets(MEMBERS, **kw)

    def test_ambiguity_needs_a_prefix(self):
        twins = [*MEMBERS, {"key": "sim-4", "name": "Ada Other"}, {"key": "sim-5", "name": "Teen Example"}]
        with self.assertRaisesRegex(HouseholdTargetingError, "AMBIGUOUS_TARGET_NAME"):
            select_targets(twins, only=["ada"])
        with self.assertRaisesRegex(HouseholdTargetingError, "AMBIGUOUS_TARGET:"):
            select_targets(twins, only=["teen"])
        self.assertEqual(select_targets(twins, only=["name:teen"])["targets"], ["sim-5"])

    def test_duplicate_or_missing_keys_rejected(self):
        for members in ([], [{"name": "A"}], [{"key": "a"}, {"key": "A"}]):
            with self.assertRaises(HouseholdTargetingError):
                select_targets(members)


class SkillSubsetTests(unittest.TestCase):
    ROSTER = ["key-a", "key-b", "key-c"]

    def test_only_targeted_portrait_gets_commands(self):
        plan = plan_household_skill_force(members=3, skill_ids=["handiness", "robotics"],
                                          member_keys=self.ROSTER, session_id="subset", target_indexes=[1])
        self.assertEqual((plan["cells_needing_work"], plan["members_needing_work"]), (2, 1))
        with patch.object(executor, "_execute_plan", return_value={"state": "DISPATCHED"}) as dispatch, \
             patch.object(executor, "_select_next_household_member", return_value={}) as select, \
             patch.object(executor, "_park_safe_cursor_rest", return_value={}):
            result = executor._execute_household(plan, process_id=1, session_id="subset", redo=True,
                                                 roster_keys=self.ROSTER, first_portrait_attested=True)
        self.assertEqual([c.kwargs["member_index"] for c in dispatch.call_args_list], [1, 1])
        self.assertEqual(select.call_count, 5)
        self.assertEqual({c.get("reason") for c in result["cells"] if c["member_index"] != 1},
                         {"OUTSIDE_OPERATOR_TARGET"})

    def test_default_and_invalid_targets(self):
        plan = plan_household_skill_force(members=3, skill_ids=["handiness"])
        self.assertEqual((plan["target_indexes"], plan["cells_needing_work"]), ([0, 1, 2], 3))
        for bad in ([], [3], [-1]):
            with self.assertRaises(DiySkillForceError):
                plan_household_skill_force(members=3, skill_ids=["handiness"], target_indexes=bad)

    def cli(self, *extra):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = executor.main(["household", "--members", "3", "--skill", "handiness", *extra])
        return code, out.getvalue()

    def test_cli_subset(self):
        roster = [a for key in self.ROSTER for a in ("--roster-key", key)]
        code, out = self.cli(*roster, "--except", "key-a")
        self.assertEqual(code, 0, out)
        self.assertEqual(json.loads(out)["plan"]["target_indexes"], [1, 2])
        for args, reason in ((["--only", "key-b"], "SUBSET_NEEDS_THE_FULL_ORDERED_ROSTER"),
                             ([*roster, "--only", "typo"], "UNKNOWN_TARGET")):
            code, out = self.cli(*args)
            self.assertEqual(code, 2)
            self.assertIn(reason, out)


if __name__ == "__main__":
    unittest.main()
