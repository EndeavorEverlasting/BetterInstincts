"""Offline planners for LabLab Live portrait lifecycle monitoring.

Policy order: needs → work requirements → bills. This module never clicks.
Host input stays in scripts/lablab_live_portrait_monitor.py under screen_admit.
"""
from __future__ import annotations

from datetime import datetime
from typing import Mapping, Sequence
from zoneinfo import ZoneInfo

PRIORITY = ("needs", "work_requirements", "bills")


class LivePortraitMonitorError(ValueError):
    pass


def evaluate_needs_vs_queue(
    *,
    portrait_key: str,
    observed_needs: Mapping[str, float] | None,
    pending_queue: Sequence[str] | None,
    work_cue: str | None = None,
    bills_due: bool | None = None,
) -> dict:
    if not isinstance(portrait_key, str) or not portrait_key.strip() or len(portrait_key) > 32:
        raise LivePortraitMonitorError("PORTRAIT_KEY_INVALID")
    queue = list(pending_queue or ())
    if len(queue) > 16 or any(not isinstance(x, str) or not x.strip() or len(x) > 80 for x in queue):
        raise LivePortraitMonitorError("QUEUE_OBSERVATION_INVALID")

    critical_needs = []
    if isinstance(observed_needs, Mapping):
        for name, value in observed_needs.items():
            if not isinstance(name, str) or type(value) not in (int, float):
                raise LivePortraitMonitorError("NEED_OBSERVATION_INVALID")
            if float(value) < 0.35:
                critical_needs.append(name)

    adjustment = "HOLD_OBSERVE"
    quality = "OK"
    if critical_needs and not any(n.lower() in " ".join(queue).lower() for n in critical_needs):
        adjustment = "ENQUEUE_NEEDS_BEFORE_WORK_OR_BILLS"
        quality = "NEEDS_UNDER_SERVED"
    elif work_cue and "work" not in " ".join(queue).lower() and not critical_needs:
        adjustment = "ENQUEUE_WORK_AFTER_NEEDS"
        quality = "WORK_GAP"
    elif bills_due is True and "bill" not in " ".join(queue).lower() and not critical_needs:
        adjustment = "ENQUEUE_BILLS_AFTER_NEEDS_AND_WORK"
        quality = "BILLS_GAP"

    return {
        "schema": "betterinstincts.live-portrait-needs-eval/v1",
        "priority_order": list(PRIORITY),
        "portrait": portrait_key,
        "critical_needs": critical_needs,
        "pending_queue": queue,
        "work_cue": work_cue,
        "bills_due": bills_due,
        "quality": quality,
        "adjustment": adjustment,
        "proof_ceiling": "OFFLINE_ADVISORY_NOT_LIVE_INPUT_OR_CERTIFICATION",
    }


def plan_cycle(
    *,
    portrait_index: int,
    portrait_xy: Sequence[Sequence[int]],
    cadence_sec: int = 120,
) -> dict:
    if type(portrait_index) is not int or portrait_index < 0:
        raise LivePortraitMonitorError("PORTRAIT_INDEX_INVALID")
    if not isinstance(portrait_xy, (list, tuple)) or not 1 <= len(portrait_xy) <= 8:
        raise LivePortraitMonitorError("PORTRAIT_STRIP_INVALID")
    coords = []
    for row in portrait_xy:
        if not isinstance(row, (list, tuple)) or len(row) != 2:
            raise LivePortraitMonitorError("PORTRAIT_XY_INVALID")
        x, y = int(row[0]), int(row[1])
        if not (0 <= x <= 10000 and 0 <= y <= 10000):
            raise LivePortraitMonitorError("PORTRAIT_XY_OUT_OF_RANGE")
        coords.append([x, y])
    if type(cadence_sec) is not int or not 20 <= cadence_sec <= 600:
        raise LivePortraitMonitorError("CADENCE_INVALID")
    slot = portrait_index % len(coords)
    return {
        "schema": "betterinstincts.live-portrait-cycle-plan/v1",
        "priority_order": list(PRIORITY),
        "forbidden": ["Create A Sim", "CAS checkmark", "Resume", "Delete", "purchases"],
        "steps": [
            {"op": "TAP_SPEED_1X"},
            {"op": "CLICK_PORTRAIT", "xy": coords[slot], "slot": slot},
            {"op": "TAP_SPACE_NEXT_PORTRAIT"},
            {"op": "EVALUATE_NEEDS_VS_QUEUE"},
            {"op": "SLEEP_CADENCE", "sec": cadence_sec},
        ],
        "proof_ceiling": "PLAN_ONLY_NOT_LIVE_INPUT",
    }


def midnight_closeout_plan(*, timezone: str = "America/New_York") -> dict:
    ZoneInfo(timezone)  # validate
    return {
        "schema": "betterinstincts.live-portrait-midnight-closeout/v1",
        "timezone": timezone,
        "steps": ["PAUSE", "ESC_MENU", "SAVE_AS", "ADD_NEW_SAVE", "OK", "WRITE_EVALUATION"],
        "forbidden": ["Resume", "Delete", "CAS"],
        "proof_ceiling": "PLAN_ONLY_NOT_SAVE_PROOF",
        "planned_at": datetime.now(ZoneInfo(timezone)).isoformat(),
    }
