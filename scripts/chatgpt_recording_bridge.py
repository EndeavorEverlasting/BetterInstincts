"""Explicit read-only ChatGPT/local recording intake for BI #427.

Run: python -m scripts.chatgpt_recording_bridge inspect --recording FILE
     --consent-ref ID --origin-ref ID
Or: python -m scripts.chatgpt_recording_bridge prepare --recording FILE
     --sidecar FILE --consent-ref ID --origin-ref ID
     --platform chatgpt-python --exact-game-build EXACT_BUILD
Or: python -m scripts.chatgpt_recording_bridge analyze --recording FILE
     --sidecar FILE --consent-ref ID --origin-ref ID
     --platform chatgpt-python --exact-game-build EXACT_BUILD
Or: python -m scripts.chatgpt_recording_bridge coalesce --report /path/one.json --report /path/two.json
Or: python -m scripts.chatgpt_recording_bridge folder-probe --workspace-id ID --folder-id ID
    (requires existing approved BETTERINSTINCTS_DRIVE_ACCESS_TOKEN broker env; metadata only)
No implicit attachment access, storage, platform effects or network operations.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from betterinstincts.lot_drive_sync import LotDriveSyncError
from betterinstincts.recording_folder_intake import (
    FodderFolderHold, RecordingFolderPort, probe_folder,
)
from betterinstincts.recording_decision_models import (
    SCHEMA as DECISION_SCHEMA,
    RecordingDecisionError, analyze_decision_sequences, coalesce_decision_reports,
)
from betterinstincts.recording_training_bridge import (
    RecordingBridgeError,
    generated_code_sha256,
    inspect_recording,
    load_annotations,
    render_advisory_policy,
    training_packet,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("inspect", "prepare", "analyze", "coalesce", "folder-probe"))
    parser.add_argument("--recording", type=Path)
    parser.add_argument("--workspace-id")
    parser.add_argument("--folder-id")
    parser.add_argument("--token-env", default="BETTERINSTINCTS_DRIVE_ACCESS_TOKEN")
    parser.add_argument("--consent-ref")
    parser.add_argument("--origin-ref")
    parser.add_argument("--report", type=Path, action="append", default=[],
                        help="Explicit bounded JSON decision reports for coalesce; no directory scanning")
    parser.add_argument("--source", choices=("CHATGPT_EXPLICIT_UPLOAD", "LOCAL_OPERATOR_FILE"),
                        default="CHATGPT_EXPLICIT_UPLOAD")
    parser.add_argument("--sidecar", type=Path)
    parser.add_argument("--platform", default="chatgpt-python")
    parser.add_argument("--exact-game-build")
    parser.add_argument("--emit-policy-source", action="store_true",
                        help="Print pure advisory Python source; never execute or install it")
    args = parser.parse_args(argv)
    try:
        if args.operation == "folder-probe":
            if not args.workspace_id or not args.folder_id:
                raise FodderFolderHold("EXACT_WORKSPACE_AND_FOLDER_REQUIRED")
            if args.token_env != "BETTERINSTINCTS_DRIVE_ACCESS_TOKEN":
                raise FodderFolderHold("UNSUPPORTED_TOKEN_BROKER_ENV")
            token = os.environ.get(args.token_env)
            if not token:
                raise FodderFolderHold("EXISTING_DRIVE_BROKER_TOKEN_REQUIRED")
            result = probe_folder(RecordingFolderPort(token),
                                  workspace_id=args.workspace_id,
                                  folder_id=args.folder_id)
            print(json.dumps(result, sort_keys=True))
            return 0
        if args.operation == "coalesce":
            if not 1 <= len(args.report) <= 16:
                raise RecordingDecisionError("REPORT_BATCH_BOUND")
            reports = []
            for path in args.report:
                if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= 1_000_000:
                    raise RecordingDecisionError("EXPLICIT_REPORT_FILE_BOUND")
                payload = json.loads(path.read_text(encoding="utf-8"))
                if not isinstance(payload, dict):
                    raise RecordingDecisionError("EXPLICIT_REPORT_OBJECT_REQUIRED")
                if payload.get("schema") == DECISION_SCHEMA:
                    reports.append(payload)
                elif payload.get("state") in {
                    "OFFLINE_RECORDING_DECISION_CANDIDATE", "REVIEW_REQUIRED_NO_TRAINING",
                }:
                    # The canonical analyze CLI prints an envelope. Reuse it
                    # directly rather than silently requiring manual JSON editing.
                    report = payload.get("decision_report")
                    packet = payload.get("packet")
                    inspected = payload.get("inspection")
                    if (not isinstance(report, dict) or not isinstance(packet, dict)
                            or not isinstance(inspected, dict)
                            or report.get("schema") != DECISION_SCHEMA
                            or report.get("packet_sha256") != packet.get("packet_sha256")
                            or report.get("recording_sha256") != inspected.get("recording_sha256")
                            or payload.get("terminal") !=
                            "HOLD_UNTIL_INDEPENDENT_PLATFORM_PROVIDER_READBACK"
                            or payload.get("generated_code_sha256") != generated_code_sha256(packet)):
                        raise RecordingDecisionError("CANONICAL_ANALYZE_ENVELOPE_MISMATCH")
                    reports.append(report)
                else:
                    raise RecordingDecisionError("BATCH_REPORT_SCHEMA_INVALID")
            print(json.dumps(coalesce_decision_reports(reports), sort_keys=True))
            return 0
        if args.recording is None or not args.consent_ref or not args.origin_ref:
            raise RecordingBridgeError("EXPLICIT_RECORDING_CONSENT_OR_ORIGIN_REQUIRED")
        inspected = inspect_recording(args.recording, consent_ref=args.consent_ref,
                                      origin_ref=args.origin_ref, source=args.source)
        if args.operation == "inspect":
            print(json.dumps(inspected, sort_keys=True))
            return 0
        if args.sidecar is None or not args.exact_game_build:
            raise RecordingBridgeError("SIDECAR_AND_EXACT_BUILD_REQUIRED")
        annotations = load_annotations(args.sidecar)
        packet = training_packet(
            inspected, annotations, platform=args.platform, exact_game_build=args.exact_game_build,
            allow_no_reviewed=(args.operation == "analyze"),
        )
        result = {
            "state": "OFFLINE_ADVISORY_TRAINING_CANDIDATE",
            "inspection": inspected, "packet": packet,
            "generated_code_sha256": generated_code_sha256(packet),
            "terminal": "HOLD_UNTIL_INDEPENDENT_PLATFORM_PROVIDER_READBACK",
        }
        if args.operation == "analyze":
            result["state"] = ("OFFLINE_RECORDING_DECISION_CANDIDATE"
                               if packet["train"] or packet["holdout"]
                               else "REVIEW_REQUIRED_NO_TRAINING")
            result["decision_report"] = analyze_decision_sequences(packet, annotations)
        if args.emit_policy_source:
            result["advisory_python_source"] = render_advisory_policy(packet)
        print(json.dumps(result, sort_keys=True))
        return 0
    except (RecordingBridgeError, RecordingDecisionError, FodderFolderHold,
            LotDriveSyncError, OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({"state": "HOLD", "reason": str(exc)}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
