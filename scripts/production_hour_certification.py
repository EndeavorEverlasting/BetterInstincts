"""Dispatch the operator's distinct one-hour production Sims live certification.

No game input, save modification, or timer proof is manufactured here. The
installed local Codex and the existing checked-out host must perform and prove
the game work under the current BetterInstincts authority contracts.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import subprocess
import sys

from betterinstincts.first_run import FirstRunError
from scripts.continue_certification import (
    HandoffError, checkout_dispatch, evidence_checkout, installed_codex,
)
from scripts.smart_start import read_game_processes

ROOT = Path(__file__).resolve().parents[1]
TASK = ROOT / "docs" / "PRODUCTION_HOUR_CERTIFICATION.md"


def build_handoff(root: Path = ROOT) -> str:
    """Bind the current read-only host process inventory to the correct task."""
    root = evidence_checkout(root)
    try:
        instances = read_game_processes()
    except (FirstRunError, OSError) as error:
        observed = {"state": "PROCESS_INVENTORY_UNAVAILABLE", "reason": str(error)}
    else:
        observed = {
            "state": ("UNIQUE_GAME_PROCESS_OBSERVED" if len(instances) == 1
                      else "NO_GAME_PROCESS_OBSERVED" if not instances
                      else "HOLD_MULTIPLE_GAME_PROCESSES"),
            "instances": [asdict(instance) for instance in instances],
        }

    task = (root / TASK.relative_to(ROOT)).read_text(encoding="utf-8")
    return (
        "OPERATOR-REQUESTED PRODUCTION-HOUR CERTIFICATION, NOT THE OLDEST-LAB "
        "DEVELOPER CERTIFICATION. Follow the current repository-owned player, "
        "save, scene, native adapter and desktop gates. A process inventory "
        "is NOT a game input authorization or gameplay receipt. "
        "Read-only process snapshot: " + json.dumps(observed, sort_keys=True)
        + "\n\n" + task
    )


def dispatch(root: Path = ROOT) -> int:
    """Run one installed local agent; do not fork a competing game controller."""
    if sys.platform != "win32":
        raise HandoffError("Production-hour certification requires the Windows Sims host.")
    root = evidence_checkout(root)
    executable = installed_codex(root)
    with checkout_dispatch(root):
        result = subprocess.run(
            [str(executable), "exec", "-"],
            cwd=root, input=build_handoff(root).encode("utf-8"), check=False,
        )
    return result.returncode


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, default=ROOT)
    parser.add_argument("--print-handoff", action="store_true",
                        help="Inspect the task and read-only process inventory; no agent starts")
    args = parser.parse_args()
    try:
        root = args.checkout.resolve()
        if args.print_handoff:
            print(build_handoff(root))
            return 0
        return dispatch(root)
    except (HandoffError, OSError) as error:
        print(f"Production-hour certification: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
