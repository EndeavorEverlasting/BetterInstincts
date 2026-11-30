import unittest
from copy import deepcopy
from betterinstincts.markov_transition import compile_transitions, SCHEMA, MAX_ROWS

CAPTURE = 'cap-1'

def state(**kw):
    return dict(capture_ref=CAPTURE, sim_ref='sim-1', selected_sim_ref='sim-1',
                household_ref='house-1', game_build='1.121.361.1020',
                installation_profile='profile-1', markov_state_ref='rest',
                markov_state_capture_ref=CAPTURE, markov_state_evidence_ref='current-proof',
                observed_at_ms=100, **kw)

def packet():
    return dict(schema=SCHEMA, capture_ref=CAPTURE, sim_ref='sim-1', household_ref='house-1',
                game_build='1.121.361.1020', installation_profile='profile-1',
                producer_ref='producer', reviewer_ref='reviewer', training_ref='train',
                holdout_ref='holdout', independent_reviewed=True,
                training_end_ms=10, holdout_start_ms=11, holdout_end_ms=20,
                rows=[dict(previous='rest', action='garden', successes=2, failures=18,
                           holdout_successes=1, holdout_failures=9)])

def compile(p, s=None, baseline=None):
    return compile_transitions(p, state() if s is None else s, capture_ref=CAPTURE,
                               baselines={'garden': 0.9} if baseline is None else baseline)

class MarkovTests(unittest.TestCase):
    def test_qualified_probability_and_no_mutation(self):
        p = packet(); before = deepcopy(p)
        rows, receipt = compile(p)
        self.assertAlmostEqual(rows['rest','garden'].probability, 3/22)
        self.assertLess(rows['rest','garden'].markov_brier, rows['rest','garden'].baseline_brier)
        self.assertEqual(receipt['rows_qualified'], 1)
        self.assertFalse(receipt['execute_allowed'])
        self.assertIsNone(receipt['control_permit'])
        self.assertEqual(p, before)
    def test_no_packet(self):
        self.assertEqual(compile(None)[0], {})
    def test_sparse(self):
        p = packet(); p['rows'][0]['failures'] = 1
        self.assertEqual(compile(p)[0], {})
    def test_holdout_regression(self):
        p = packet(); p['rows'][0].update(holdout_successes=9, holdout_failures=1)
        self.assertEqual(compile(p)[0], {})
    def test_current_baseline_wins(self):
        self.assertEqual(compile(packet(), baseline={'garden':0.1})[0], {})
    def test_duplicate_and_bound(self):
        p = packet(); p['rows'] *= 2
        self.assertEqual(compile(p)[1]['reason'], 'MARKOV_DUPLICATE_ROW')
        p['rows'] *= MAX_ROWS
        self.assertEqual(compile(p)[1]['reason'], 'MARKOV_ROW_BOUND_OR_BASELINE_INVALID')
    def test_scope(self):
        for key, value in [('sim_ref','sim-2'),('household_ref','house-2'),('game_build','2.0.0.0'),
                           ('installation_profile','profile-2'),('capture_ref','cap-2')]:
            p = packet(); p[key] = value
            self.assertEqual(compile(p)[0], {}, key)
        for key, value in [('markov_state_capture_ref','cap-2'),('markov_state_evidence_ref',None),
                           ('selected_sim_ref','sim-2')]:
            s = state(); s[key] = value
            self.assertEqual(compile(packet(), s)[0], {}, key)
    def test_review_and_chronology(self):
        for key,value in [('reviewer_ref','producer'),('holdout_ref','train'),('independent_reviewed',False),
                          ('holdout_start_ms',10),('holdout_end_ms',100)]:
            p = packet(); p[key] = value
            self.assertEqual(compile(p)[0], {}, key)
    def test_invalid_counts(self):
        for n in [-1, True, float('inf'), 100001, 2.5]:
            p = packet(); p['rows'][0]['successes'] = n
            self.assertEqual(compile(p)[0], {})
    def test_unseen_action_and_previous(self):
        rows, _ = compile(packet()); self.assertNotIn(('sleep','garden'), rows)
        self.assertEqual(compile(packet(), baseline={'sleep':0.5})[0], {})
    def test_multiple_conditioned_rows(self):
        p = packet(); p['rows'].append(dict(previous='eat',action='garden',successes=18,failures=2,
                                           holdout_successes=10,holdout_failures=0))
        rows, _ = compile(p, baseline={'garden':0.5})
        self.assertAlmostEqual(rows['rest','garden'].probability,3/22)
        self.assertAlmostEqual(rows['eat','garden'].probability,19/22)
    def test_overflow_baseline_falls_back(self):
        self.assertEqual(compile(packet(), baseline={'garden':10**1000})[0], {})


class MarkovPlannerIntegrationTests(unittest.TestCase):
    def planner_snapshot(self, **changes):
        data = {
            **state(), "schema": "betterinstincts.activity-chain/v1",
            "mode": "PLANNING", "location": "home", "scene_verified": True,
            "queue_verified": True, "player_directed": False, "player_active": False,
            "queue_owner": "AUTONOMY", "queue_depth": 0, "queue_capacity": 2,
            "needs_safe": True, "needs": {"energy": 75, "hunger": 85},
            "need_rates": {"energy": -0.1, "hunger": -0.1},
            "need_floors": {"energy": 20, "hunger": 30},
            "skills": {"gardening": 1}, "inventory": {},
            "minutes_until_work": 60, "minutes_until_need_floor": 60,
            "reserve_minutes": 0, "available_funds": 1_000_100,
            "blocked_resources": [], "completed": [], "teleport_unlocked": False,
        }
        return {**data, **changes}

    def step(self, identity, value, probability, after=(), **changes):
        return {
            "id": identity, "markov_action_ref": identity, "domain": "gardening",
            "kind": "ACTIVITY", "location": "home", "evidence_ref": "proof-" + identity,
            "after": list(after), "resources": [], "upper_minutes": 1,
            "deadline_minutes": 50, "value": value, "cost": 0, "effects": {},
            "success_probability": probability, **changes,
        }

    def plan(self, steps, markov=None, minutes=1, **changes):
        from betterinstincts.decision_horizon import optimize_activity_plan
        return optimize_activity_plan(self.planner_snapshot(**changes), steps,
                                      capture_ref=CAPTURE, horizon_minutes=minutes,
                                      markov=markov)

    def test_conditioned_probability_changes_ranking(self):
        actions = [self.step("garden", 20, .9), self.step("safe", 10, 1)]
        base = self.plan(actions)
        candidate = self.plan(actions, packet())
        self.assertEqual(base["next_step"]["step_id"], "garden")
        self.assertEqual(candidate["next_step"]["step_id"], "safe")
        self.assertEqual(candidate["markov"]["rows_qualified"], 1)
        self.assertEqual(candidate["markov"]["forecast_qualified_steps"], 0)
        self.assertFalse(candidate["execute_allowed"])

    def test_successor_conditions_follow_forecast_path(self):
        actions = [self.step("first", 5, 1), self.step("garden", 30, .5, ["first"])]
        p = packet()
        p["rows"] = [dict(previous="first", action="garden", successes=18, failures=2,
                          holdout_successes=10, holdout_failures=0)]
        candidate = self.plan(actions, p, minutes=2)
        self.assertEqual([x["step_id"] for x in candidate["forecast_steps"]],
                         ["first", "garden"])
        last = candidate["forecast_steps"][-1]
        self.assertAlmostEqual(last["success_probability"], 19 / 22)
        self.assertEqual(last["markov_previous_state"], "first")
        self.assertTrue(last["failure_requires_reconciliation"])
        self.assertEqual(candidate["markov"]["forecast_qualified_steps"], 1)

    def test_hard_gates_and_bad_scope_preserve_baseline(self):
        actions = [self.step("garden", 20, .9)]
        p = packet()
        p["sim_ref"] = "other"
        base = self.plan(actions)
        stale = self.plan(actions, p)
        self.assertEqual(base["expected_net_utility"], stale["expected_net_utility"])
        self.assertEqual(stale["markov"]["state"], "BASELINE")
        self.assertIsNone(self.plan(actions, packet(), player_active=True)["next_step"])
        self.assertIsNone(self.plan(actions, packet(), needs_safe=False)["next_step"])
        self.assertIsNone(self.plan(actions, packet(), available_funds=0,
                                    interrupted=True)["next_step"])

    def test_adapter_preserves_kkt_and_gp_and_reports_markov(self):
        from betterinstincts.microsystem_math import evaluate_microsystem_math
        actions = [self.step("garden", 20, .9), self.step("safe", 10, 1)]
        p = {
            "schema": "betterinstincts.microsystem-math-packet/v1",
            "capture_ref": CAPTURE, "microsystem_id": "career", "sim_ref": "sim-1",
            "game_build": "1.121.361.1020", "provenance_ref": "observed",
            "bellman": {"snapshot": self.planner_snapshot(), "steps": actions,
                        "routes": [], "horizon_minutes": 1, "markov": packet()},
            "kkt": {"budget_minutes": 9,
                    "activities": {"recovery": {"weight": 3, "max_minutes": 8}}},
            "gaussian": {"samples": [], "game_build": "1.121.361.1020",
                         "action_id": "garden", "context": .5,
                         "baseline_upper_sim_minutes": 5.0},
        }
        r = {"domain": "career", "gate": "CAREER_IDLE"}
        out = evaluate_microsystem_math(r, capture_ref=CAPTURE, packet=p)
        self.assertEqual(out["next_step_id"], "safe")
        self.assertEqual(out["markov"]["rows_qualified"], 1)
        self.assertIsNotNone(out["lagrange_kkt"])
        self.assertIsNotNone(out["gaussian"])
        self.assertFalse(out["execute_allowed"])
        self.assertIsNone(out["control_permit"])

    def test_invalid_action_ref_does_not_poison_other_estimates(self):
        for bad in ("_x", ".x", "éclair"):
            with self.subTest(bad=bad):
                actions = [self.step("garden", 20, .9),
                           self.step("safe", 10, 1, markov_action_ref=bad)]
                candidate = self.plan(actions, packet())
                self.assertEqual(candidate["next_step"]["step_id"], "safe")
                self.assertEqual(candidate["markov"]["rows_qualified"], 1)
                self.assertEqual(candidate["next_step"]["probability_source"], "BASELINE")
        actions = [self.step("garden", 20, .9, markov_action_ref="garden_1"),
                   self.step("safe", 10, 1)]
        p = packet()
        p["rows"][0]["action"] = "garden_1"
        self.assertEqual(self.plan(actions, p)["markov"]["rows_qualified"], 1)
