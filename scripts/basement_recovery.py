"""Read-only, explicit-input command for basement recovery evidence."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from betterinstincts.basement_recovery import BasementRecoveryError, assess

MAX_INPUT_BYTES = 32_000


def evaluate_file(path: Path) -> dict:
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_INPUT_BYTES:
        raise BasementRecoveryError("OBSERVATION_FILE_UNSAFE")
    return assess(json.loads(path.read_text(encoding="utf-8")))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--observation", required=True,
                        help="Explicit, source-tagged JSON observation; no game or profile scanning")
    args = parser.parse_args()
    try:
        result = evaluate_file(Path(args.observation))
    except (BasementRecoveryError, OSError, ValueError, TypeError, KeyError) as exc:
        print(json.dumps({"state": "DIAGNOSTIC_REJECTED", "reason": str(exc)}))
        return 1
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
