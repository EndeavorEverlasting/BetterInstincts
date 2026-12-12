"""Offline Satisfaction/Servo eval CLI for a manually supplied native receipt.

This command reads only its explicit JSON argument; it never opens Sims,
sends input, scans saves, persists profiles or queues game actions. The
installed exact-build EA adapter remains a separate, locally certified owner.

Examples:
  python -m scripts.satisfaction_servo_care points --input-json '{"actor_ref":"sim:one","target_points":200,"game_build":"patch:known","now":110,"player_requested":true,"observed":{"actor_ref":"sim:one","game_build":"patch:known","source":"EA_NATIVE","capture_ref":"capture:before","observed_at":100,"points":500}}'
  python -m scripts.satisfaction_servo_care servo --input-json '{"roster":[],"caregivers":[],"game_build":"patch:known","now":110}'
"""
from __future__ import annotations

import argparse
import json
from collections.abc import Mapping

from betterinstincts.satisfaction_points import (
    SatisfactionTargetError, plan_satisfaction_target,
)
from betterinstincts.servo_care import ServoCareError, evaluate_servo_care

MAX_JSON_BYTES = 48_000
POINTS_ARGS = frozenset({
    "actor_ref", "target_points", "observed", "game_build", "now",
    "player_requested", "native_exact_set_verified", "native_source_ref",
})
SERVO_ARGS = frozenset({
    "roster", "caregivers", "game_build", "now",
    "next_portrait_index", "roster_complete", "player_active",
})


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("points", "servo"))
    parser.add_argument("--input-json", required=True,
                        help="Explicit, bounded sanitized native observation JSON")
    args = parser.parse_args(argv)
    try:
        if len(args.input_json.encode("utf-8")) > MAX_JSON_BYTES:
            raise ValueError("INPUT_JSON_TOO_LARGE")
        observation = json.loads(args.input_json)
        if not isinstance(observation, Mapping):
            raise ValueError("INPUT_OBJECT_REQUIRED")
        allowed = POINTS_ARGS if args.mode == "points" else SERVO_ARGS
        if set(observation) - allowed:
            raise ValueError("UNKNOWN_INPUT_FIELD")
        result = (plan_satisfaction_target(**observation) if args.mode == "points"
                  else evaluate_servo_care(**observation))
        print(json.dumps(result, sort_keys=True))
        return 0
    except (UnicodeError, json.JSONDecodeError, ValueError, TypeError,
            SatisfactionTargetError, ServoCareError) as exc:
        print(json.dumps({"state": "BLOCKED", "reason": str(exc),
                          "effect_authorized": False}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
