"""Read-only, explicit-input command for basement recovery evidence."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from betterinstincts.basement_recovery import BasementRecoveryError, assess, assess_reproduction, assess_spatial_context

MAX_INPUT_BYTES = 32_000


def evaluate_file(path: Path) -> dict:
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_INPUT_BYTES:
        raise BasementRecoveryError("OBSERVATION_FILE_UNSAFE")
    return assess(json.loads(path.read_text(encoding="utf-8")))


def replay_file(path: Path) -> dict:
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_INPUT_BYTES:
        raise BasementRecoveryError("REPRODUCTION_FILE_UNSAFE")
    return assess_reproduction(json.loads(path.read_text(encoding="utf-8")))


def spatial_context_file(path: Path) -> dict:
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_INPUT_BYTES:
        raise BasementRecoveryError("SPATIAL_CONTEXT_FILE_UNSAFE")
    return assess_spatial_context(json.loads(path.read_text(encoding="utf-8")))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--observation",
                        help="Explicit, source-tagged JSON observation; no game/profile scanning")
    source.add_argument("--reproduction",
                        help="Explicit, three-frame video-replay metadata; no video scanning")
    source.add_argument("--spatial-context",
                        help="Explicit video-grounded lot locality and system hypotheses; no native settings access")
    args = parser.parse_args()
    try:
        if args.observation:
            result = evaluate_file(Path(args.observation))
        elif args.reproduction:
            result = replay_file(Path(args.reproduction))
        else:
            result = spatial_context_file(Path(args.spatial_context))
    except (BasementRecoveryError, OSError, ValueError, TypeError, KeyError) as exc:
        print(json.dumps({"state": "DIAGNOSTIC_REJECTED", "reason": str(exc)}))
        return 1
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
