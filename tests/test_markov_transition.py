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
