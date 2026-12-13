"""Inspect one explicit Sims LastException text file; do not touch the game.

Example (PowerShell):
  python -m scripts.fairy_wing_exception --report "C:\\Users\\...\\The Sims 4\\lastException.txt" --game-build 1.130.84.1020

Reads only the supplied path. Prints fixed-size sanitized JSON without full
log text, runtime object IDs, Sim names or private file paths. No edits.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from betterinstincts.fairy_wing_exception import (
    MAX_TEXT_BYTES, FairyWingExceptionError, classify_fairy_wing_exception,
)


def read_explicit_report(path: str) -> str:
    candidate = Path(path)
    if candidate.is_symlink() or not candidate.is_file():
        raise FairyWingExceptionError("REPORT_PATH_NOT_REGULAR_FILE")
    if candidate.stat().st_size > MAX_TEXT_BYTES:
        raise FairyWingExceptionError("REPORT_FILE_OVERSIZED")
    # A bounded read detects an in-flight growth race; do not list or
    # discover profile paths or copy log contents to the repository.
    with candidate.open("rb") as stream:
        data = stream.read(MAX_TEXT_BYTES + 1)
    if len(data) > MAX_TEXT_BYTES:
        raise FairyWingExceptionError("REPORT_FILE_OVERSIZED")
    return data.decode("utf-8-sig", errors="replace")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", required=True, help="Explicit local LastException.txt path")
    parser.add_argument("--game-build", default=None, help="Optional four-component build label")
    args = parser.parse_args(argv)
    try:
        raw = read_explicit_report(args.report)
        result = classify_fairy_wing_exception(
            raw, source="LAST_EXCEPTION_FILE", game_build=args.game_build,
        )
        print(json.dumps(result, sort_keys=True))
        return 0
    except (OSError, UnicodeError, FairyWingExceptionError) as exc:
        # Suppress OSError messages: those can contain the private source
        # file path. Stable types are sufficient for a local agent to recover.
        reason = str(exc) if isinstance(exc, FairyWingExceptionError) else "REPORT_READ_FAILED"
        print(json.dumps({
            "state": "BLOCKED",
            "reason": reason,
            "effect_authorized": False,
            "source_attribution": "UNRESOLVED",
        }, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
