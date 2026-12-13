"""Read-only agent/offline content route and creator Tray archive inspector.

Never connects to EA, downloads, extracts, installs, starts Sims or mutates saves.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from betterinstincts.offline_content_boundary import (
    OfflineContentError, assess_navigation, inspect_tray_archive, load_contract,
)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    actions = p.add_subparsers(dest="action", required=True)
    route = actions.add_parser("route", help="Check typed Sims UI target without clicking")
    route.add_argument("--target", required=True)
    route.add_argument("--role", default="")
    route.add_argument("--local-library-verified", action="store_true")
    inspect = actions.add_parser("inspect", help="Read/hash a manually selected ZIP, never extract")
    inspect.add_argument("--archive", required=True, type=Path)
    args = p.parse_args(argv)
    try:
        load_contract()
        if args.action == "route":
            result = assess_navigation(args.target, role=args.role,
                                       local_library_verified=args.local_library_verified)
        else:
            result = inspect_tray_archive(args.archive)
        print(json.dumps(result, sort_keys=True))
        return 2 if result.get("blocked") else 0
    except (OfflineContentError, OSError, ValueError, TypeError) as exc:
        print(json.dumps({"state": "BLOCKED", "reason": str(exc),
                          "execute_allowed": False, "network_allowed": False},
                         sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
