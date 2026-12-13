"""Read-only audit of an operator-selected Sims 4 lot ZIP and local Tray.

No Gallery/Rune, EA Connect, download, install, copy, relocation, restart,
global discovery, automatic hook, game input, or save mutation.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from betterinstincts.tray_install_audit import (
    TrayAuditError, audit_extracted_lot, propose_local_tray,
    summary_without_archive,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    candidate = commands.add_parser("known-folder", help="Read Windows Documents KnownFolder only")
    candidate.add_argument("--documents", type=Path, default=None,
                           help="Explicit substitute for tests or reviewed redirected Documents path")
    inventory = commands.add_parser("inventory", help="Count direct Tray lot files, no identity claims")
    inventory.add_argument("--tray", type=Path, required=True)
    audit = commands.add_parser("audit", help="Compare ZIP lot hashes against direct Tray and one wrapper")
    audit.add_argument("--tray", type=Path, required=True)
    audit.add_argument("--archive", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "known-folder":
            result = propose_local_tray(documents=args.documents)
        elif args.command == "inventory":
            result = summary_without_archive(tray_root=args.tray)
        else:
            result = audit_extracted_lot(tray_root=args.tray, archive_path=args.archive)
        print(json.dumps(result, sort_keys=True))
        return 0 if result["state"] in {
            "KNOWN_FOLDER_TRAY_CANDIDATE_ONLY",
            "TRAY_ROOT_SCOPED_INVENTORY_ONLY",
            "DIRECT_TRAY_FILES_VERIFIED",
        } else 2
    except (TrayAuditError, OSError, ValueError, TypeError) as exc:
        print(json.dumps({"state": "TRAY_READ_ONLY_AUDIT_BLOCKED", "reason": str(exc),
                          "execute_allowed": False, "network_allowed": False}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
