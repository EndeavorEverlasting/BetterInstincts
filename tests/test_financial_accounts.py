"""SNBank arrangements: presets, protection, limits and honest readback."""
import contextlib
import io
import json
import re
import tempfile
import unittest
from pathlib import Path

from betterinstincts.financial_accounts import (
    FinancialAccountsError, check_readback, load_contract, plan_accounts, render_brief,
)
from scripts import financial_accounts_configuration as cli

ROOT = Path(__file__).resolve().parents[1]
SKILL = "skills/financial-accounts-configuration/SKILL.md"
HOUSEHOLD = {
    "schema": "betterinstincts.household-profile/v1", "household_name": "Example", "home": "Sample Lot",
    "members": [
        {"key": "g1", "name": "Ada Example", "life_stage": "elder", "employment": "retired", "groups": ["grandparents"]},
        {"key": "p1", "name": "Bo Example", "life_stage": "adult", "employment": "employed"},
        {"key": "t1", "name": "Cy Example", "life_stage": "teen", "employment": "student"},
    ],
}


def observed_for(plan):
    fields = ("percent", "name", "opening_deposit", "weekly_contribution", "debit_card", "bill_payments", "amount")
    return {m["key"]: {
        "accounts": {a["type"]: {"owners": [m["key"]], "balance": 20, **{f: a[f] for f in fields if f in a}}
                     for a in m["accounts"]},
        "household_percent": m["household_percent"]} for m in plan["members"]}


class PlanTests(unittest.TestCase):
    def test_default_covers_everyone_with_original_splits(self):
        plan = plan_accounts(HOUSEHOLD)
        self.assertEqual((plan["state"], plan["scope"], plan["execute_allowed"]),
                         ("PLAN_READY", "WHOLE_HOUSEHOLD", False))
        self.assertEqual(
            [([(a["type"], a["percent"]) for a in m["accounts"]], m["household_percent"]) for m in plan["members"]],
            [([("checking", 40), ("savings", 35)], 25), ([("savings", 25)], 75), ([("savings", 100)], 0)])
        teen = plan["members"][2]["accounts"][0]
        self.assertEqual((teen["name"], teen["opening_deposit"], teen["weekly_contribution"]),
                         ("Cy's Future Fund", 1000, 200))

    def test_subset_protects_everyone_else(self):
        plan = plan_accounts(HOUSEHOLD, only=["grandparents"])
        self.assertEqual([m["key"] for m in plan["members"]], ["g1"])
        brief = render_brief(plan)
        self.assertIn("Do not modify: Bo Example, Cy Example.", brief)
        self.assertIn("pension income", brief)

    def test_unmatched_member_is_held(self):
        household = {**HOUSEHOLD, "members": [*HOUSEHOLD["members"], {"key": "c1", "name": "Di Example", "life_stage": "child"}]}
        plan = plan_accounts(household)
        self.assertEqual((plan["state"], [h["key"] for h in plan["held"]]), ("PLAN_PARTIAL", ["c1"]))
        self.assertEqual(check_readback(plan, observed_for(plan))["state"], "INCOMPLETE")

    def test_every_account_type_can_be_arranged(self):
        kinds = [k for k in load_contract()["account_types"] if k != "loan"]
        accounts = [{"type": k, "percent": 10} for k in kinds] + [{"type": "loan", "amount": 5000}]
        plan = plan_accounts(HOUSEHOLD, only=["bo"], arrangements=[
            {"only": ["bo"], "accounts": accounts, "household_percent": 50}])
        self.assertEqual(len(plan["members"][0]["accounts"]), 6)
        self.assertIn("Loan of §5,000", render_brief(plan))
        self.assertEqual(check_readback(plan, observed_for(plan))["state"], "MATCHES")

    def test_unsafe_arrangements_rejected(self):
        saving = {"type": "savings", "percent": 25}
        cases = {
            "TOTAL_100": {"accounts": [saving], "household_percent": 70},
            "EXPLICIT_AMOUNT": {"accounts": [{"type": "loan"}], "household_percent": 100},
            "UNKNOWN_ACCOUNT_TYPE": {"accounts": [{"type": "crypto", "percent": 1}], "household_percent": 99},
            "UNKNOWN_ACCOUNT_FIELDS": {"accounts": [{**saving, "owners": ["p1"]}], "household_percent": 75},
            "PERCENT_INVALID": {"accounts": [{"type": "savings", "percent": True}], "household_percent": 99},
            "NOT_BOTH": {"preset": "retiree", "household_percent": 25},
        }
        for reason, body in cases.items():
            with self.assertRaisesRegex(FinancialAccountsError, reason):
                plan_accounts(HOUSEHOLD, arrangements=[{"only": ["bo"], **body}])
        with self.assertRaisesRegex(FinancialAccountsError, "OUTSIDE_SELECTED"):
            plan_accounts(HOUSEHOLD, only=["ada"], arrangements=[{"only": ["bo"], "preset": "retiree"}])


class ReadbackTests(unittest.TestCase):
    def setUp(self):
        self.plan = plan_accounts(HOUSEHOLD)
        self.seen = observed_for(self.plan)

    def state(self):
        return check_readback(self.plan, self.seen)["state"]

    def test_match_and_reported_limitation(self):
        self.assertEqual(self.state(), "MATCHES")
        del self.seen["t1"]["accounts"]["savings"]["weekly_contribution"]
        self.assertEqual(self.state(), "INCOMPLETE")
        self.seen["t1"]["unsupported"] = {"weekly_contribution": "No recurring transfers"}
        self.assertEqual(self.state(), "MATCHES_WITH_LIMITATIONS")

    def test_wrong_or_missing_values_never_pass(self):
        account = self.seen["g1"]["accounts"]["checking"]
        for field, value in (("owners", ["g1", "p1"]), ("percent", 35), ("balance", None)):
            original, account[field] = account[field], value
            self.assertEqual(self.state(), "INCOMPLETE", field)
            account[field] = original
        del self.seen["p1"]
        self.assertEqual(self.state(), "INCOMPLETE")


class SkillAndCliTests(unittest.TestCase):
    def test_native_adapters_point_to_one_procedure(self):
        canonical = (ROOT / ".agents" / SKILL).read_text(encoding="utf-8")
        header = canonical.split("---")[1]
        for host in (".claude", ".cursor"):
            text = (ROOT / host / SKILL).read_text(encoding="utf-8")
            self.assertEqual(text.split("---")[1], header)
            self.assertIn(".agents/" + SKILL, text)

    def test_skill_examples_work_and_use_placeholders(self):
        text = (ROOT / ".agents" / SKILL).read_text(encoding="utf-8")
        profile, arrangements, seen = [json.loads(b) for b in re.findall(r"```json\n(.*?)```", text, re.S)]
        self.assertEqual({m["name"] for m in profile["members"]}, {"FIRST LAST"})
        self.assertEqual(plan_accounts(profile, arrangements=arrangements)["state"], "PLAN_READY")
        plan = plan_accounts(profile, only=["grandparents"])
        self.assertEqual(check_readback(plan, seen)["state"], "MATCHES_WITH_LIMITATIONS")

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "household.json"
            path.write_text(json.dumps(HOUSEHOLD), encoding="utf-8")
            for extra, code in (([], 0), (["--only", "nobody"], 2)):
                out, err = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    self.assertEqual(cli.main(["plan", "--household", str(path), *extra]), code)
                self.assertEqual(bool(out.getvalue()), code == 0)


if __name__ == "__main__":
    unittest.main()
