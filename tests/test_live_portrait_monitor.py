"""Offline falsifiers for LabLab Live portrait monitor planners."""
import unittest

from betterinstincts.live_portrait_monitor import (
    LivePortraitMonitorError,
    evaluate_needs_vs_queue,
    midnight_closeout_plan,
    plan_cycle,
    PRIORITY,
)


class LivePortraitMonitorTests(unittest.TestCase):
    def test_priority_order_is_needs_work_bills(self):
        self.assertEqual(PRIORITY, ("needs", "work_requirements", "bills"))

    def test_needs_under_served_when_critical_need_missing_from_queue(self):
        row = evaluate_needs_vs_queue(
            portrait_key="P0",
            observed_needs={"hunger": 0.2, "energy": 0.8},
            pending_queue=["Browse web"],
            work_cue="Get Promoted",
        )
        self.assertEqual(row["quality"], "NEEDS_UNDER_SERVED")
        self.assertEqual(row["adjustment"], "ENQUEUE_NEEDS_BEFORE_WORK_OR_BILLS")
        self.assertIn("hunger", row["critical_needs"])

    def test_plan_cycle_rotates_slots(self):
        strip = [[354, 1055], [404, 1055], [454, 1055]]
        p0 = plan_cycle(portrait_index=0, portrait_xy=strip, cadence_sec=120)
        p1 = plan_cycle(portrait_index=1, portrait_xy=strip, cadence_sec=120)
        self.assertEqual(p0["steps"][1]["slot"], 0)
        self.assertEqual(p1["steps"][1]["slot"], 1)
        self.assertIn("Create A Sim", p0["forbidden"])

    def test_rejects_bad_cadence(self):
        with self.assertRaises(LivePortraitMonitorError):
            plan_cycle(portrait_index=0, portrait_xy=[[1, 2]], cadence_sec=5)

    def test_midnight_closeout_forbids_resume_delete(self):
        plan = midnight_closeout_plan()
        self.assertEqual(plan["steps"][0], "PAUSE")
        self.assertIn("Resume", plan["forbidden"])
        self.assertIn("Delete", plan["forbidden"])


if __name__ == "__main__":
    unittest.main()
