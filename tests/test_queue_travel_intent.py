import copy
import unittest
from betterinstincts.queue_travel_intent import plan, QueueTravelError


def sample(duration=3.01, *, teleport=True):
    return {"source_ref": "capture:example", "game_build": "patch:example", "scene": "LIVE",
            "actor_ref": "actor:sample", "queue_owner": "AGENT", "player_present": False,
            "source_status": "FRESH_NATIVE_OBSERVATION", "time_basis": "WALL_SECONDS", "tasks": [
                {"task_ref": "task:a", "target_ref": "room:a", "route_from_previous": None},
                {"task_ref": "task:b", "target_ref": "room:b", "route_from_previous": {
                    "traversal_seconds": duration, "basis": "CALIBRATED_VOI_SLAM", "clock_basis": "WALL_SECONDS",
                    "evidence_ref": "route:a-b", "evidence_age_seconds": 0.5,
                    "game_build": "patch:example", "teleport_affordance_ref": "ea:teleport" if teleport else None,
                    "teleport_exact_build_verified": teleport}},
                {"task_ref": "task:c", "target_ref": "room:c", "route_from_previous": {
                    "traversal_seconds": 5.0, "basis": "CALIBRATED_VOI_SLAM", "clock_basis": "WALL_SECONDS",
                    "evidence_ref": "route:b-c", "evidence_age_seconds": 1.0,
                    "game_build": "patch:example", "teleport_affordance_ref": "ea:teleport",
                    "teleport_exact_build_verified": True}}]}


class TravelPolicyTests(unittest.TestCase):
    def test_alternate_above_three_seconds(self):
        result = plan(sample())
        self.assertEqual([x["kind"] for x in result["steps"]],
                         ["TASK", "TELEPORT", "TASK", "TELEPORT", "TASK"])
        self.assertFalse(result["execute_allowed"])
        self.assertFalse(result["native_event_feed_certified"])

    def test_exact_threshold_does_not_teleport(self):
        result = plan(sample(3.0))
        self.assertEqual([x["kind"] for x in result["steps"]],
                         ["TASK", "TASK", "TELEPORT", "TASK"])

    def test_unknown_or_unsafe_routes_hold_without_partial_steps(self):
        for change in ({"basis": "GUESSED"}, {"evidence_age_seconds": 10.0},
                       {"game_build": "other"}, {"teleport_exact_build_verified": False},
                       {"traversal_seconds": float("nan"), "clock_basis": "ACTIVE_SIM_SECONDS"}):
            with self.subTest(change=change):
                o = sample()
                o["tasks"][1]["route_from_previous"].update(change)
                result = plan(o)
                self.assertEqual(result["state"], "HOLD")
                self.assertEqual(result["steps"], [])

    def test_player_and_scene_safety(self):
        for patch in ({"player_present": True}, {"queue_owner": "PLAYER"},
                      {"scene": "BUILD"}, {"source_status": "STALE"}):
            self.assertEqual(plan(dict(sample(), **patch))["state"], "HOLD")

    def test_time_basis_is_explicit_and_matches_all_routes(self):
        o = sample()
        o["time_basis"] = "ACTIVE_SIM_SECONDS"
        self.assertEqual(plan(o)["state"], "HOLD")
        for task in o["tasks"][1:]:
            task["route_from_previous"]["clock_basis"] = "ACTIVE_SIM_SECONDS"
        self.assertEqual(plan(o)["state"], "PLAN_REVIEW_ONLY")

    def test_missing_native_and_missing_route(self):
        self.assertEqual(plan(sample(10, teleport=False))["state"], "HOLD")
        o = sample()
        o["tasks"][1]["route_from_previous"] = None
        self.assertEqual(plan(o)["state"], "HOLD")

    def test_malformed_replayed_or_overfull(self):
        for mutate in (lambda o: o["tasks"][1].update(task_ref="task:a"),
                       lambda o: o["tasks"].append({"task_ref": "task:d"}),
                       lambda o: o.update(untrusted_field=True)):
            o = copy.deepcopy(sample())
            mutate(o)
            with self.assertRaises(QueueTravelError):
                plan(o)


if __name__ == "__main__":
    unittest.main()
