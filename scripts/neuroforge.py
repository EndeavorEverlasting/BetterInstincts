"""Offline NeuroForge command-line preview: no Sims input or file mutation."""
from __future__ import annotations

import argparse
import json
from datetime import datetime

from betterinstincts.neuroforge import (
    NeuroForgeError, plan_build, review_sample, suggest_sample_sprint,
)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    plan = actions.add_parser("plan", help="Review a build brief against attested capabilities")
    plan.add_argument("--command", required=True)
    plan.add_argument("--context-json", required=True, help="Read-only JSON of source-verified lot capability")
    review = actions.add_parser("review", help="Qualify independent building-quality sample")
    review.add_argument("--sample-json", required=True)
    pulse = actions.add_parser("pulse", help="Suggest an opt-in periodic sample sprint; never run it")
    pulse.add_argument("--consent", action="store_true", help="Explicit opt-in for this proposal")
    pulse.add_argument("--now", required=True, help="ISO-8601 timestamp with timezone")
    pulse.add_argument("--last-review", help="ISO-8601 timestamp with timezone")
    pulse.add_argument("--candidates-json", required=True)
    args = parser.parse_args(argv)
    try:
        if args.action == "plan":
            out = plan_build(args.command, json.loads(args.context_json))
        elif args.action == "review":
            out = review_sample(json.loads(args.sample_json))
        else:
            out = suggest_sample_sprint(
                consent=args.consent, now=datetime.fromisoformat(args.now),
                last_review=datetime.fromisoformat(args.last_review) if args.last_review else None,
                candidates=json.loads(args.candidates_json),
            )
        print(json.dumps(out, indent=2, sort_keys=True))
        return 0 if out["status"] not in ("BLOCKED", "REVIEW_REQUIRED") else 2
    except (NeuroForgeError, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "BLOCKED", "error": str(exc), "execute_allowed": False}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
