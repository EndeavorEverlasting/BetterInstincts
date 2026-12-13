"""BetterInstincts lot-file, operator-profile and optional Drive sync adapter.

Read-only by default. No automatic game import, folder scan, cloud upload or
credential discovery. Windows wrapper calls this same stdlib implementation.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from betterinstincts.content_workspace import (
    ContentWorkspaceError, stage_artifact, view_workspace,
)
from betterinstincts.installation_profiles import InstallationProfileError
from betterinstincts.lot_artifact_intake import LotArtifactError, inspect
from betterinstincts.lot_geometry_adapter import LotGeometryError, inspect_coordinates
from betterinstincts.lot_drive_sync import (
    DrivePort, LotDriveSyncError, plan_sync, sync_upload_profile,
)


def _read_json(path: str) -> dict:
    item = Path(path)
    if item.is_symlink() or not item.is_file() or item.stat().st_size > 1_048_576:
        raise ValueError("INPUT_JSON_UNSAFE")
    value = json.loads(item.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("INPUT_JSON_NOT_OBJECT")
    return value


def _context(args) -> dict:
    return {"profile_id": args.profile,
            "settings_file": Path(args.settings_file) if args.settings_file else None,
            "root": Path(args.workspace_root) if args.workspace_root else None}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    inspect_parser = sub.add_parser("inspect", help="Hash and classify explicitly supplied ZIP/Tray files")
    inspect_parser.add_argument("--source", required=True)

    geom = sub.add_parser("geometry", help="Compare optional sourced tile coordinates (not an EA decoder)")
    geom.add_argument("--evidence", required=True)
    geom.add_argument("--source-sha256", required=True)

    for cmd in ("profile", "stage", "sync-plan", "sync-upload", "sync-download"):
        p = sub.add_parser(cmd)
        p.add_argument("--profile", default="default")
        p.add_argument("--settings-file")
        p.add_argument("--workspace-root")
        if cmd == "stage":
            p.add_argument("--source", required=True)
            p.add_argument("--apply", action="store_true",
                           help="Explicitly stage in profile-private data folder; never Sims game folder")
            p.add_argument("--expected-revision", type=int)
        elif cmd == "sync-plan":
            p.add_argument("--remote-index", required=True)
        elif cmd in {"sync-upload", "sync-download"}:
            p.add_argument("--folder-id", required=True)
            p.add_argument("--token-env", default="BETTERINSTINCTS_DRIVE_ACCESS_TOKEN")
            p.add_argument("--approve", action="store_true",
                           help="Explicit operator consent for authenticated cloud transfer")
            if cmd == "sync-download":
                p.add_argument("--remote-id", required=True)
                p.add_argument("--sha256", required=True)
                p.add_argument("--filename", required=True)

    args = parser.parse_args(argv)
    try:
        if args.command == "inspect":
            outcome = inspect(args.source)
        elif args.command == "geometry":
            outcome = inspect_coordinates(_read_json(args.evidence),
                                          source_sha256=args.source_sha256)
        elif args.command == "profile":
            outcome = view_workspace(**_context(args))
        elif args.command == "stage":
            outcome = stage_artifact(args.source, apply=args.apply,
                                     expected_revision=args.expected_revision,
                                     **_context(args))
        elif args.command == "sync-plan":
            remote = _read_json(args.remote_index).get("files")
            if not isinstance(remote, list):
                raise LotDriveSyncError("SYNC_REMOTE_INDEX_FILES_MISSING")
            local = view_workspace(**_context(args))
            outcome = plan_sync(local, remote)
        elif args.command in {"sync-upload", "sync-download"}:
            if not args.approve:
                raise LotDriveSyncError("DRIVE_OPERATOR_APPROVAL_REQUIRED")
            token = os.environ.get(args.token_env)
            if not token:
                raise LotDriveSyncError("DRIVE_BROKER_TOKEN_NOT_PRESENT")
            if args.command == "sync-upload":
                outcome = sync_upload_profile(profile_id=args.profile,
                    settings_file=_context(args)["settings_file"],
                    root=_context(args)["root"], token=token,
                    folder_id=args.folder_id, approved=True)
            else:
                port = DrivePort(token)
                outcome = port.download_to_quarantine(
                    args.folder_id, args.remote_id, expected_sha256=args.sha256,
                    filename=args.filename, approved=True, **_context(args))
        else:
            raise ValueError("LOT_CONTENT_COMMAND_UNHANDLED")
        print(json.dumps(outcome, indent=2, sort_keys=True))
        return 0
    except (LotArtifactError, ContentWorkspaceError, LotGeometryError,
            LotDriveSyncError, InstallationProfileError, ValueError) as exc:
        # Structured errors: never echo a token, local path or remote provider body.
        code = str(exc)
        if not code or len(code) > 150 or "/" in code or "\\" in code:
            code = exc.__class__.__name__.upper()
        print(json.dumps({"state": "REJECTED_NO_UNVERIFIED_EFFECT", "code": code}))
        return 2
    except OSError:
        print(json.dumps({"state": "REJECTED_NO_UNVERIFIED_EFFECT", "code": "FILE_IO_FAILED"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
