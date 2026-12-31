"""Plan or check SNBank accounts for a household. Never sends game input.

    python -m scripts.financial_accounts_configuration plan --household FILE
    python -m scripts.financial_accounts_configuration plan --household FILE --only grandparents
    python -m scripts.financial_accounts_configuration check --household FILE --observed FILE

FILE may be - for stdin. Keep household files outside the repository.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from betterinstincts.financial_accounts import (
    FinancialAccountsError, HouseholdTargetingError, check_readback, plan_accounts, render_brief,
)


def _read(source: str) -> object:
    text = sys.stdin.read() if source == "-" else Path(source).read_text(encoding="utf-8-sig")
    return json.loads(text)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("plan", "check"):
        cmd = sub.add_parser(name)
        cmd.add_argument("--household", required=True, help="Household profile JSON, or - for stdin")
        cmd.add_argument("--only", action="append", help="Limit to this member, name or group. Repeatable")
        cmd.add_argument("--except", dest="exclude", action="append", help="Leave this member out. Repeatable")
        cmd.add_argument("--preset", help="Use one preset for every target")
        cmd.add_argument("--arrangements", help="JSON list of per-member arrangements")
        if name == "plan":
            cmd.add_argument("--json", action="store_true", help="Print the plan as JSON instead of a brief")
        else:
            cmd.add_argument("--observed", required=True, help="Values read back in game, as JSON")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        arrangements = _read(args.arrangements) if args.arrangements else None
        if arrangements is not None and not isinstance(arrangements, list):
            raise FinancialAccountsError("ARRANGEMENTS_MUST_BE_A_LIST")
        plan = plan_accounts(_read(args.household), only=args.only, exclude=args.exclude,
                             preset=args.preset, arrangements=arrangements)
        if args.command == "plan":
            print(json.dumps(plan, indent=2, ensure_ascii=False) if args.json else render_brief(plan), end="")
            return 0 if plan["state"] == "PLAN_READY" else 3
        result = check_readback(plan, _read(args.observed))
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if result["state"] != "INCOMPLETE" else 3
    except (FinancialAccountsError, HouseholdTargetingError, OSError, ValueError) as exc:
        print(f"FINANCIAL_ACCOUNTS_HELD {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
