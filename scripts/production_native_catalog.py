"""Fetch independent in-game save inventory through the pinned native bridge.

This command cannot open or write Sims saves; it only writes one bounded
run-scoped private JSON from the existing exact-build native startup port.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path
import sys

from betterinstincts.save_policy import RUN_ID_RE
from scripts.launch_save_route import load_context
from scripts.production_lifecycle import MAX_BYTES, read_receipt
from scripts.save_catalog import read_catalog
from scripts.smart_start import read_game_processes
from scripts.startup_handoff import StartupBridge, StartupBlocked

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / "dist" / "game-host" / "production-hour"


class CatalogError(ValueError):
    pass


def refresh_native_catalog(
    run_id: str, context_path: Path, *, root: Path = ROOT,
    inventory=read_game_processes, bridge_type=StartupBridge,
    reader=read_catalog, load=load_context,
) -> dict:
    if sys.platform != "win32":
        raise CatalogError("WINDOWS_GAME_HOST_REQUIRED")
    if not isinstance(run_id, str) or not RUN_ID_RE.fullmatch(run_id):
        raise CatalogError("RUN_ID_INVALID")
    root = Path(root).resolve(strict=True)
    folder = root / "dist/game-host/production-hour"
    if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
        raise CatalogError("PRIVATE_RUN_FOLDER_INVALID")
    receipt_path = folder / (run_id + ".json")
    receipt = read_receipt(receipt_path)
    if receipt.get("run_id") != run_id:
        raise CatalogError("RUN_BINDING_CHANGED")
    processes = inventory()
    if len(processes) != 1:
        raise CatalogError("SINGLE_GAME_PROCESS_REQUIRED")
    process = processes[0]
    if (process.pid != receipt.get("game_process_pid")
            or process.creation_ticks != receipt.get("game_process_creation_ticks")):
        raise CatalogError("GAME_PROCESS_IDENTITY_CHANGED")
    if not process.game_version:
        raise CatalogError("EXACT_GAME_VERSION_REQUIRED")
    context_path = Path(context_path).resolve(strict=True)
    context = load(context_path)
    if (context.get("startup_mode") != "production"
            or context.get("game_version") != process.game_version):
        raise CatalogError("PRODUCTION_EXACT_BUILD_CONTEXT_REQUIRED")
    bridge = bridge_type(context_path, context, process)
    packet = bridge.read_save_catalog(catalog_only=True)
    # The canonical validator itself checks exact process binding, full patch,
    # <120s freshness, MAIN_MENU source, unique title/slot and captures.
    reader(process, packet)
    if packet.get("scene") != "MAIN_MENU":
        raise CatalogError("MAIN_MENU_REQUIRED")
    if asdict(process) != packet.get("process"):
        raise CatalogError("NATIVE_CATALOG_PROCESS_MISMATCH")
    encoded = (json.dumps(packet, sort_keys=True, indent=2) + "\n").encode("utf-8")
    if len(encoded) > MAX_BYTES:
        raise CatalogError("PRIVATE_CATALOG_LIMIT_EXCEEDED")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (run_id + ".catalog.json")
    temp = folder / (run_id + ".catalog.new")
    if path.is_symlink() or temp.exists() or temp.is_symlink():
        raise CatalogError("UNSAFE_OR_CONCURRENT_CATALOG_PATH")
    try:
        # Only replace a previously generated owned catalog after a new live
        # observation; do not edit user-selected raw assets or saves.
        with temp.open("xb") as output:
            output.write(encoded)
        os.replace(temp, path)
    finally:
        if temp.exists():
            temp.unlink()
    if path.read_bytes() != encoded:
        raise CatalogError("NATIVE_CATALOG_READBACK_FAILED")
    return {
        "state": "NATIVE_GAME_SAVE_CATALOG_RECORDED",
        "run_id": run_id,
        "file": str(path),
        "catalog_capture_ref": packet.get("capture_ref"),
        "game_process_pid": process.pid,
        "control_permit": None,
        "save_modified": False,
        "proof_ceiling": "NATIVE_CATALOG_CAPTURE_NOT_SAVED_GAME_CONFIRMATION",
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-id", required=True)
    p.add_argument("--context", type=Path, required=True,
                   help="Existing, exact-build private production startup context")
    args = p.parse_args(argv)
    try:
        print(json.dumps(refresh_native_catalog(args.run_id, args.context), sort_keys=True))
        return 0
    except (CatalogError, StartupBlocked, ValueError, OSError, TypeError) as error:
        print(json.dumps({"state": "NATIVE_CATALOG_BLOCKED", "reason": str(error)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
