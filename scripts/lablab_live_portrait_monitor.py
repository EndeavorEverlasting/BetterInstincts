#!/usr/bin/env python3
"""Plan (default) LabLab Live portrait monitoring: needs → work → bills.

Offline planners live in betterinstincts.live_portrait_monitor. This CLI does
not click unless a future --execute path is separately certified under
screen_admit. The 2026-12-07 Live run used dist/game-host one-shot; this is the
Strangler replacement surface.

Examples:
  python -m scripts.lablab_live_portrait_monitor plan-cycle --portrait-index 0
  python -m scripts.lablab_live_portrait_monitor eval-needs --portrait-key P0 --need hunger=0.2
  python -m scripts.lablab_live_portrait_monitor midnight-plan
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from betterinstincts.live_portrait_monitor import (
    LivePortraitMonitorError,
    evaluate_needs_vs_queue,
    midnight_closeout_plan,
    plan_cycle,
)

DEFAULT_STRIP = [[354, 1055], [404, 1055], [454, 1055]]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)

    cyc = sub.add_parser("plan-cycle")
    cyc.add_argument("--portrait-index", type=int, default=0)
    cyc.add_argument("--cadence-sec", type=int, default=120)
    cyc.add_argument(
        "--portrait-xy",
        action="append",
        default=[],
        help="client X,Y for a portrait; repeat for strip order",
    )

    ev = sub.add_parser("eval-needs")
    ev.add_argument("--portrait-key", required=True)
    ev.add_argument("--need", action="append", default=[], help="name=0..1")
    ev.add_argument("--queue", action="append", default=[])
    ev.add_argument("--work-cue", default=None)
    ev.add_argument("--bills-due", action="store_true")

    sub.add_parser("midnight-plan")

    args = p.parse_args(argv)
    try:
        if args.command == "plan-cycle":
            strip = DEFAULT_STRIP
            if args.portrait_xy:
                strip = []
                for item in args.portrait_xy:
                    x_s, y_s = item.split(",", 1)
                    strip.append([int(x_s), int(y_s)])
            result = plan_cycle(
                portrait_index=int(args.portrait_index),
                portrait_xy=strip,
                cadence_sec=int(args.cadence_sec),
            )
        elif args.command == "eval-needs":
            needs = {}
            for item in args.need:
                name, value = item.split("=", 1)
                needs[name] = float(value)
            result = evaluate_needs_vs_queue(
                portrait_key=args.portrait_key,
                observed_needs=needs or None,
                pending_queue=args.queue,
                work_cue=args.work_cue,
                bills_due=bool(args.bills_due) or None,
            )
        else:
            result = midnight_closeout_plan()
        print(json.dumps(result, sort_keys=True))
        return 0
    except (LivePortraitMonitorError, ValueError, TypeError) as exc:
        print(json.dumps({"state": "BLOCKED", "reason": str(exc)}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
