"""Dispatch a bounded production Sims agent, then reconcile safe game shutdown.

The agent receives a unique private receipt path. Closing Sims is allowed only
after independently observed new Save As and fresh game/player admission.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict
import json
import subprocess  # retained test seam: certify no relaunch on quarantined hosts
import time
from pathlib import Path
import sys
from uuid import uuid4

from betterinstincts.first_run import FirstRunError
from betterinstincts.installation_profiles import InstallationProfileError, view
from scripts.continue_certification import (
    HandoffError, checkout_dispatch, evidence_checkout, installed_codex,
)
from scripts.production_lifecycle import (
    LifecycleError, assess, read_receipt, MAX_AGENT_MS,
)
from scripts.smart_start import read_game_processes
from scripts.activity_control import require_permit, request_stop
from scripts.windows_agent_job import AgentJobError, run_agent_job

ROOT = Path(__file__).resolve().parents[1]
TASK = ROOT / "docs" / "PRODUCTION_HOUR_CERTIFICATION.md"
RECEIPT_DIR = Path("dist/game-host/production-hour")
AGENT_SECONDS = MAX_AGENT_MS // 1000


def build_handoff(root: Path = ROOT, *, run_id: str | None = None) -> str:
    """Scope actual source evidence and optional unique private receipt."""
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
    if run_id is None:
        receipt_instructions = "DRY_INSPECTION_ONLY: no run ID or receipt was created."
    else:
        path = root / RECEIPT_DIR / (run_id + ".json")
        receipt_instructions = (
            "Production run ID: " + run_id + "; write ONLY observed bounded "
            "private receipt data to " + str(path) + ". Use the exact "
            "betterinstincts.production-lifecycle-receipt/v1 schema, validate "
            "with scripts.production_lifecycle, and never invent intervals, "
            "game evidence, save names or process exit. A separately observed fresh "
            "in-game save inventory must be written to " + str(path.with_suffix(".catalog.json"))
            + " and validated by scripts.save_catalog; do not treat the agent "
            "receipt as independent save proof. Reserve sufficient agent budget "
            "for new Save As, catalog readback and verified graceful shutdown."
        )
    return (
        "OPERATOR-REQUESTED PRODUCTION-HOUR CERTIFICATION, NOT THE OLDEST-LAB "
        "DEVELOPER CERTIFICATION. Agent wall-clock limit: 3600 seconds. "
        "Meaningful-work attention floor: 1800 seconds if safe useful work "
        "exists; do not pad idle time or make false effort receipts. The "
        "Sims gameplay lifecycle is independent of the agent token budget. "
        "Follow repo-owned player, save, scene, native adapter and desktop "
        "gates. A process inventory is NOT game input authorization. "
        "Read-only process snapshot: " + json.dumps(observed, sort_keys=True)
        + "\n" + receipt_instructions + "\n\n" + task
    )


def _reconcile_shutdown(path: Path, expected_run_id: str) -> dict:
    """After the agent ends, verify a saved session is closed; never force kill."""
    from scripts.production_graceful_exit import close_after_verified_save

    try:
        receipt = read_receipt(path)
        if receipt.get("run_id") != expected_run_id:
            raise LifecycleError("CERTIFICATION_RUN_ID_MISMATCH")
        summary = assess(receipt)
        running = read_game_processes()
        if not running:
            return {"state": "GAME_PROCESS_ABSENT_INDEPENDENT_SAVE_PROOF_PENDING",
                    "game_process_exited": True,
                    "independent_new_save_proven": False,
                    "receipt_proof": summary}
        if not summary["save_as_distinct_claim_recorded"]:
            raise LifecycleError("SAVE_AS_NOT_VERIFIED_KEEP_GAME_AND_PROTECT_DATA")
        if summary["exit_requested_claim_recorded"]:
            raise LifecycleError("EXIT_WAS_REQUESTED_BUT_GAME_REMAINS_NO_BLIND_RETRY")
        return close_after_verified_save(path, catalog_path=path.with_suffix(".catalog.json"))
    except (LifecycleError, FirstRunError, OSError, ValueError) as error:
        return {"state": "SAFE_HOLD_SAVE_OR_EXIT_UNVERIFIED",
                "reason": str(error), "game_process_exited": False}


def _ensure_production_profile() -> dict:
    """No automatic setting changes; stop before dispatch on a dev profile."""
    try:
        profile = view()
    except (InstallationProfileError, OSError, ValueError) as error:
        raise HandoffError("PRODUCTION_PROFILE_UNAVAILABLE: " + str(error)) from error
    if (profile.get("launch") or {}).get("mode") != "production":
        raise HandoffError("ACTIVE_PROFILE_IS_NOT_PRODUCTION_CHANGE_IT_EXPLICITLY")
    return profile


def _prepare_game_outside_agent_job(root: Path) -> dict:
    """Adopt one stable, already-running game; do not risk another launch storm.

    The December 3 recursive TS4/fpb incident invalidated automatic production
    launch on this unproved host. Restore automatic launch only after separate
    root-cause repair and exact-build fault-injection/live admission proof.
    """
    require_permit(root)
    try:
        instances = read_game_processes()
    except FirstRunError as error:
        request_stop(root, "PROCESS_INVENTORY_UNTRUSTWORTHY")
        raise HandoffError("GAME_PROCESS_INVENTORY_UNAVAILABLE:" + str(error)) from error
    if len(instances) > 1:
        request_stop(root, "SPAWN_STORM")
        raise HandoffError("AMBIGUOUS_SIMS_PROCESSES_STOP_LATCHED")
    if not instances:
        raise HandoffError("PRODUCTION_AUTO_LAUNCH_QUARANTINED_ADOPT_EXISTING_GAME_ONLY")
    first = instances[0]
    # Require the SAME exact PID, process creation identity and executable
    # across separated observations. A transient lull in a spawn storm is not
    # a stable game available for adoption.
    for _ in range(2):
        time.sleep(0.25)
        try:
            observed = read_game_processes()
        except FirstRunError as error:
            request_stop(root, "PROCESS_INVENTORY_UNTRUSTWORTHY")
            raise HandoffError("GAME_PROCESS_STABILITY_INVENTORY_UNTRUSTWORTHY") from error
        if observed != (first,):
            request_stop(root, "SPAWN_STORM")
            raise HandoffError("GAME_PROCESS_UNSTABLE_STOP_LATCHED")
    return {"pid": first.pid, "creation_ticks": first.creation_ticks}


def dispatch(root: Path = ROOT) -> int:
    if sys.platform != "win32":
        raise HandoffError("Production-hour certification requires the Windows Sims host.")
    root = evidence_checkout(root)
    _ensure_production_profile()
    executable = installed_codex(root)
    run_id = uuid4().hex
    receipt_path = root / RECEIPT_DIR / (run_id + ".json")
    with checkout_dispatch(root):
        _prepare_game_outside_agent_job(root)
        timed_out = False
        supervised = False
        try:
            result = run_agent_job(
                executable, root, build_handoff(root, run_id=run_id).encode("utf-8"),
                AGENT_SECONDS,
            )
            agent_exit = result.returncode
            timed_out = result.timed_out
            supervised = result.process_tree_supervised
        except AgentJobError as error:
            agent_exit = 2
            print("Agent supervision: " + str(error), file=sys.stderr)
        shutdown = _reconcile_shutdown(receipt_path, run_id)
    try:
        attention = assess(read_receipt(receipt_path))
        floor_recorded = attention["attention_floor_met_by_recorded_intervals"]
    except (LifecycleError, OSError, ValueError):
        floor_recorded = False
    print(json.dumps({
        "run_id": run_id,
        "agent_exit_code": agent_exit,
        "agent_budget_exceeded": timed_out,
        "agent_process_tree_supervised": supervised,
        "attention_floor_claim_recorded": floor_recorded,
        "shutdown": shutdown,
        "gameplay_certified": False,
        "source_integrated": False,
    }, sort_keys=True))
    if (not shutdown.get("game_process_exited", False)
            or not shutdown.get("independent_new_save_proven", False)
            or not floor_recorded or not supervised):
        return 2 if agent_exit == 0 else agent_exit
    return agent_exit


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, default=ROOT)
    parser.add_argument("--print-handoff", action="store_true",
                        help="Read-only task/observations, no agent or game effects")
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
