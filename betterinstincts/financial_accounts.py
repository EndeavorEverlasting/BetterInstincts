"""Plan SNBank account arrangements for any household, and check the readback.

Policy only: supplied JSON in, a plan or comparison out. This module never
touches the game, saves or the SNBank mod, and a plan is not proof that an
account exists. Household facts are always arguments, never stored here.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Mapping, Sequence

from betterinstincts.household_targeting import HouseholdTargetingError, select_targets

CONTRACT_PATH = Path(__file__).resolve().parents[1] / "contracts/financial-accounts-configuration.v1.json"
PROFILE_SCHEMA = "betterinstincts.household-profile/v1"
_ACCOUNT_FIELDS = {"type", "percent", "name", "opening_deposit", "weekly_contribution",
                   "debit_card", "bill_payments", "amount"}
_ARRANGEMENT_FIELDS = {"accounts", "household_percent", "income", "features"}


class FinancialAccountsError(ValueError):
    """The household profile, arrangement or readback cannot be used safely."""


def load_contract() -> dict:
    return json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))


def _whole(value: object, label: str, *, low: int = 0, high: int = 9_999_999) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise FinancialAccountsError(f"{label}_INVALID:{value}")
    return value


def _members(household: Mapping) -> list[Mapping]:
    if not isinstance(household, Mapping) or household.get("schema") != PROFILE_SCHEMA:
        raise FinancialAccountsError("HOUSEHOLD_PROFILE_SCHEMA_INVALID")
    members = household.get("members")
    if not isinstance(members, list) or not all(
        isinstance(m, Mapping) and isinstance(m.get("name"), str) and m["name"].strip() for m in members
    ):
        raise FinancialAccountsError("HOUSEHOLD_MEMBERS_NEED_KEY_AND_NAME")
    return members


def _default_preset(member: Mapping, cfg: Mapping) -> str | None:
    for name in cfg["preset_order"]:
        rule = cfg["presets"][name]["applies_to"]
        if all(member.get(field) in allowed for field, allowed in rule.items()):
            return name
    return None


def _build(member: Mapping, arrangement: Mapping, cfg: Mapping) -> dict:
    unknown = set(arrangement) - _ARRANGEMENT_FIELDS - {"applies_to"}
    if unknown:
        raise FinancialAccountsError("UNKNOWN_ARRANGEMENT_FIELDS:" + ",".join(sorted(unknown)))
    raw_accounts = arrangement.get("accounts")
    if not isinstance(raw_accounts, list) or not raw_accounts:
        raise FinancialAccountsError("ARRANGEMENT_NEEDS_ACCOUNTS")
    accounts: list[dict] = []
    checks = {"direct_deposit", "percentage_split"}
    for raw in raw_accounts:
        if not isinstance(raw, Mapping) or raw.get("type") not in cfg["account_types"]:
            raise FinancialAccountsError("UNKNOWN_ACCOUNT_TYPE")
        if set(raw) - _ACCOUNT_FIELDS:
            raise FinancialAccountsError("UNKNOWN_ACCOUNT_FIELDS:" + ",".join(sorted(set(raw) - _ACCOUNT_FIELDS)))
        spec = cfg["account_types"][raw["type"]]
        account = {
            "type": raw["type"], "label": spec["label"], "support": spec["support"],
            "percent": _whole(raw.get("percent", 0), "PERCENT", high=100),
        }
        if spec.get("requires"):
            account["requires"] = spec["requires"]
        if spec.get("requires_amount"):
            if "amount" not in raw:
                raise FinancialAccountsError("LOAN_NEEDS_AN_EXPLICIT_AMOUNT")
            account["amount"] = _whole(raw["amount"], "AMOUNT", low=1)
            if account["percent"]:
                raise FinancialAccountsError("LOAN_CANNOT_RECEIVE_DEPOSITS")
        elif "amount" in raw:
            raise FinancialAccountsError("AMOUNT_IS_FOR_LOANS_ONLY")
        if raw.get("name"):
            account["name"] = str(raw["name"]).replace("{first_name}", member["name"].split()[0])
            checks.add("account_naming")
        for field in ("opening_deposit", "weekly_contribution"):
            if field in raw:
                account[field] = _whole(raw[field], field.upper())
        if account.get("weekly_contribution"):
            checks.add("recurring_transfer")
        for field in ("debit_card", "bill_payments"):
            if field in raw:
                if not isinstance(raw[field], bool):
                    raise FinancialAccountsError(f"{field.upper()}_MUST_BE_TRUE_OR_FALSE")
                account[field] = raw[field]
        accounts.append(account)
    if len({a["type"] for a in accounts}) != len(accounts):
        raise FinancialAccountsError("ONE_ACCOUNT_PER_TYPE_PER_ARRANGEMENT")
    household_percent = _whole(arrangement.get("household_percent"), "HOUSEHOLD_PERCENT", high=100)
    total = household_percent + sum(a["percent"] for a in accounts)
    if total != 100:
        raise FinancialAccountsError(f"DEPOSIT_SPLIT_MUST_TOTAL_100:{total}")
    extra = arrangement.get("features") or []
    if not isinstance(extra, list) or not set(extra) <= set(cfg["features"]):
        raise FinancialAccountsError("UNKNOWN_FEATURE")
    return {
        "accounts": accounts,
        "household_percent": household_percent,
        "income": str(arrangement.get("income") or "total eligible income"),
        "confirm_in_game": {f: cfg["features"][f] for f in sorted(checks | set(extra))},
    }


def plan_accounts(
    household: Mapping,
    *,
    only: Sequence[str] | None = None,
    exclude: Sequence[str] | None = None,
    preset: str | None = None,
    arrangements: Sequence[Mapping] | None = None,
) -> dict:
    """Plan accounts for the whole household, or for the selected members.

    Each target uses the first matching source: an entry in ``arrangements``
    (each with its own ``only``), then ``preset``, then the preset matching the
    member's life stage and employment. Members with no match are held.
    """
    cfg = load_contract()
    members = _members(household)
    selection = select_targets(members, only=only, exclude=exclude)
    if preset is not None and preset not in cfg["presets"]:
        raise FinancialAccountsError(f"UNKNOWN_PRESET:{preset}")
    custom: dict[str, tuple[str, Mapping]] = {}
    for entry in arrangements or []:
        if not isinstance(entry, Mapping) or not entry.get("only"):
            raise FinancialAccountsError("ARRANGEMENT_NEEDS_ONLY")
        body = {k: v for k, v in entry.items() if k not in {"only", "preset"}}
        name = entry.get("preset")
        if (name is None) == (not body):
            raise FinancialAccountsError("ARRANGEMENT_NEEDS_A_PRESET_OR_ACCOUNTS_NOT_BOTH")
        if name is not None and name not in cfg["presets"]:
            raise FinancialAccountsError(f"UNKNOWN_PRESET:{name}")
        for key in select_targets(members, only=entry["only"])["targets"]:
            if key not in selection["targets"]:
                raise FinancialAccountsError(f"ARRANGEMENT_OUTSIDE_SELECTED_TARGETS:{key}")
            if key in custom:
                raise FinancialAccountsError(f"TWO_ARRANGEMENTS_FOR_ONE_MEMBER:{key}")
            custom[key] = (name or "custom", cfg["presets"][name] if name else body)

    by_key = {m["key"]: m for m in members}
    planned, held = [], []
    for key in selection["targets"]:
        member = by_key[key]
        name, arrangement = custom.get(key, (preset or _default_preset(member, cfg), None))
        if name is None:
            held.append({"key": key, "name": member["name"], "reason": "NO_DEFAULT_ARRANGEMENT_FOR_THIS_MEMBER"})
            continue
        built = _build(member, arrangement or cfg["presets"][name], cfg)
        planned.append({"key": key, "name": member["name"], "arrangement": name, **built})
    return {
        "state": "PLAN_READY" if planned and not held else "PLAN_PARTIAL" if planned else "HELD",
        "household": household.get("household_name"),
        "home": household.get("home"),
        "world": household.get("world"),
        "scope": selection["scope"],
        "members": planned,
        "held": held,
        "protected": [{"key": k, "name": by_key[k]["name"]} for k in selection["protected"]],
        "execute_allowed": False,
        "proof_ceiling": cfg["proof_ceiling"],
    }


def render_brief(plan: Mapping) -> str:
    """Render the plan as the instruction text an operator or agent follows."""
    where = ", ".join(str(v) for v in (plan.get("home"), plan.get("world")) if v)
    lines = [
        f"Using the installed SimRealist SNBank mod, configure accounts for the "
        f"{plan.get('household') or 'active'} household{' at ' + where if where else ''}.", "",
    ]
    for m in plan["members"]:
        lines.append(f"{m['name']} (sole owner of each account below):")
        for a in m["accounts"]:
            if a["type"] == "loan":
                lines.append(f"- Loan of §{a['amount']:,}. Confirm terms with the player before accepting.")
                continue
            text = f"- Create or reuse a {a['label']}"
            text += f" named \"{a['name']}\" if naming is supported" if a.get("name") else ""
            lines.append(text + f"; deposit {a['percent']}% of {m['income']}.")
            if a.get("opening_deposit"):
                lines.append(f"  - Opening deposit: §{a['opening_deposit']:,} from household funds, if available.")
            if a.get("weekly_contribution"):
                lines.append(f"  - Weekly transfer: §{a['weekly_contribution']:,} from household funds if recurring "
                             "transfers are supported; otherwise report it as a manual contribution.")
            if a.get("debit_card") is False:
                lines.append("  - Do not enable a debit card.")
            if a.get("bill_payments") is False:
                lines.append("  - Do not connect it to household bill payments.")
        lines.append(f"- Leave {m['household_percent']}% in shared household funds.")
        unsure = [f.replace("_", " ") for f, s in m["confirm_in_game"].items() if s != "DOCUMENTED"]
        unsure += [a["label"] for a in m["accounts"] if a["support"] != "DOCUMENTED"]
        if unsure:
            lines.append("- Confirm support in the installed version first: " + ", ".join(unsure) + ".")
        lines.append("")
    if plan["held"]:
        lines += ["Waiting for an arrangement: " + ", ".join(h["name"] for h in plan["held"]) + ".", ""]
    if plan["protected"]:
        lines += ["Do not modify: " + ", ".join(p["name"] for p in plan["protected"]) + ".", ""]
    lines += [
        "Rules:",
        "- Reuse a matching account instead of opening a duplicate. Use standard accounts without premium fees.",
        "- Add no joint owners. Move no household money beyond a stated opening deposit, weekly transfer or the required minimum.",
        "- Keep careers, retirement status, school, relationships, traits and existing bank settings unchanged.",
        "- Use no money cheats. Report anything unsupported instead of working around it.",
        "",
        "Report for each Sim: accounts, owner, opening balance, deposit percentages, money moved and unsupported features.",
    ]
    return "\n".join(lines) + "\n"


def check_readback(plan: Mapping, observed: Mapping) -> dict:
    """Compare balances, owners and percentages read in game with the plan.

    ``observed`` maps member key to ``accounts`` (type to ``owners``,
    ``percent``, ``balance`` and any planned settings), ``household_percent``
    and ``unsupported`` ({item: explanation}). Missing data is never a pass.
    """
    if not isinstance(observed, Mapping):
        raise FinancialAccountsError("READBACK_MUST_MAP_MEMBER_KEYS")
    rows = []
    for m in plan["members"]:
        seen = observed.get(m["key"])
        seen = seen if isinstance(seen, Mapping) else {}
        found = seen.get("accounts") if isinstance(seen.get("accounts"), Mapping) else {}
        unsupported = seen.get("unsupported") if isinstance(seen.get("unsupported"), Mapping) else {}
        problems = []
        for a in m["accounts"]:
            kind = a["type"]
            if kind in unsupported:
                continue
            got = found.get(kind)
            if not isinstance(got, Mapping):
                problems.append(f"{kind}: not observed")
                continue
            if got.get("owners") != [m["key"]]:
                problems.append(f"{kind}: owner is not this Sim alone")
            if type(got.get("balance")) is not int:
                problems.append(f"{kind}: balance not recorded")
            for field in ("percent", "name", "opening_deposit", "weekly_contribution",
                          "debit_card", "bill_payments", "amount"):
                if field == "percent" and kind == "loan":
                    continue
                if field in a and field not in unsupported and (
                    type(got.get(field)) is not type(a[field]) or got[field] != a[field]
                ):
                    problems.append(f"{kind}: {field} expected {a[field]}, observed {got.get(field)}")
        # An unsupported account shifts its share, so only then is this not comparable.
        share_known = not {"household_percent", *(a["type"] for a in m["accounts"])} & set(unsupported)
        if share_known and seen.get("household_percent") != m["household_percent"]:
            problems.append("household share: does not match")
        rows.append({
            "key": m["key"], "name": m["name"],
            "status": "MISMATCH" if problems else "MATCHES_WITH_LIMITATIONS" if unsupported else "MATCHES",
            "problems": problems, "unsupported": dict(unsupported), "accounts": dict(found),
        })
    states = {r["status"] for r in rows}
    if not rows or plan["held"] or "MISMATCH" in states:
        state = "INCOMPLETE"
    else:
        state = "MATCHES_WITH_LIMITATIONS" if "MATCHES_WITH_LIMITATIONS" in states else "MATCHES"
    return {"state": state, "members": rows, "held": plan["held"],
            "proof_ceiling": "SUPPLIED_READBACK_COMPARED_NOT_INDEPENDENTLY_OBSERVED"}


__all__ = ["FinancialAccountsError", "HouseholdTargetingError", "plan_accounts", "render_brief", "check_readback"]
