"""Proves de la regla de gerent (backend/evaluation/manager_rule.py)."""

import unittest

from backend.evaluation.baselines import run_episode
from backend.evaluation.manager_rule import (
    OPEN_GROUP_LEVELS,
    OPEN_TABLE_LEVELS,
    SCENARIO_DEMAND_FACTORS,
    U_VALUES,
    ManagerRulePolicy,
    clients_per_unit,
    closest_allowed_action,
    nearest_level,
    requested_action,
    requested_units,
)
from backend.evaluation.train import build_env
from backend.simulation.casino_rl_env import ACTIONS
from backend.simulation.environment import _SCENARIOS, CasinoParameters


class FactorsTest(unittest.TestCase):
    def test_factors_match_simulator_scenarios(self):
        for scenario in _SCENARIOS:
            demand_factor = _SCENARIOS[scenario][0]
            self.assertEqual(SCENARIO_DEMAND_FACTORS[scenario], demand_factor)
        self.assertEqual(set(SCENARIO_DEMAND_FACTORS), set(_SCENARIOS))

    def test_u_values(self):
        self.assertEqual(U_VALUES[0], 0.30)
        self.assertEqual(U_VALUES[-1], 1.00)
        self.assertEqual(len(U_VALUES), 15)


class FormulaTest(unittest.TestCase):
    def test_clients_per_unit(self):
        # 6 seients x 240/45 = 32; 10 màquines x 240/30 = 80.
        self.assertEqual(clients_per_unit(CasinoParameters()), (32.0, 80.0))

    def test_requested_units(self):
        parameters = CasinoParameters()
        # 1.280 clients a normal amb u = 1: 1280 x 0,25 / 32 = 10 i 1280 x 0,75 / 80 = 12.
        tables, groups = requested_units(1280, "normal", 1.0, parameters)
        self.assertAlmostEqual(tables, 10.0)
        self.assertAlmostEqual(groups, 12.0)
        # Amb u = 0,5 es demana el doble.
        tables, groups = requested_units(1280, "normal", 0.5, parameters)
        self.assertAlmostEqual(tables, 20.0)
        self.assertAlmostEqual(groups, 24.0)
        # A high la previsió es multiplica per 1,25.
        tables, groups = requested_units(1280, "high", 1.0, parameters)
        self.assertAlmostEqual(tables, 12.5)
        self.assertAlmostEqual(groups, 15.0)


class RoundingTest(unittest.TestCase):
    def test_nearest_level(self):
        self.assertEqual(nearest_level(11, OPEN_TABLE_LEVELS), 10)
        self.assertEqual(nearest_level(12, OPEN_GROUP_LEVELS), 13)
        self.assertEqual(nearest_level(17, OPEN_GROUP_LEVELS), 19)

    def test_ties_go_up(self):
        self.assertEqual(nearest_level(7.5, OPEN_TABLE_LEVELS), 10)
        self.assertEqual(nearest_level(9.5, OPEN_GROUP_LEVELS), 13)
        self.assertEqual(nearest_level(12.5, OPEN_TABLE_LEVELS), 15)

    def test_minimum_when_open_and_maximum(self):
        self.assertEqual(nearest_level(0.0, OPEN_TABLE_LEVELS), 5)
        self.assertEqual(nearest_level(0.0, OPEN_GROUP_LEVELS), 6)
        self.assertEqual(nearest_level(100.0, OPEN_TABLE_LEVELS), 20)
        self.assertEqual(nearest_level(100.0, OPEN_GROUP_LEVELS), 25)

    def test_requested_action(self):
        parameters = CasinoParameters()
        self.assertEqual(ACTIONS[requested_action(1280, "normal", 1.0, parameters)], (10, 13))
        self.assertEqual(ACTIONS[requested_action(0, "normal", 1.0, parameters)], (5, 6))


class BudgetTest(unittest.TestCase):
    def test_closest_allowed_action(self):
        wanted = ACTIONS.index((20, 25))
        allowed = [0, ACTIONS.index((10, 13)), ACTIONS.index((15, 6))]
        # (10,13): 10 + 12 = 22; (15,6): 5 + 19 = 24; (0,0): 45.
        self.assertEqual(ACTIONS[closest_allowed_action(wanted, allowed)], (10, 13))

    def test_tie_prefers_more_tables(self):
        wanted = ACTIONS.index((10, 13))
        allowed = [0, ACTIONS.index((5, 13)), ACTIONS.index((15, 13))]
        self.assertEqual(ACTIONS[closest_allowed_action(wanted, allowed)], (15, 13))

    def test_can_go_below_minimum(self):
        wanted = ACTIONS.index((5, 6))
        allowed = [0, ACTIONS.index((0, 6))]
        self.assertEqual(ACTIONS[closest_allowed_action(wanted, allowed)], (0, 6))

    def test_policy_counts_adjustments(self):
        class FakeEnv:
            forecast = [320] * 20          # 1.280 per torn -> (10, 13) a normal amb u = 1
            shift = 0
            parameters = CasinoParameters()

        policy = ManagerRulePolicy(FakeEnv(), "normal", 1.0)
        allowed_all = list(range(len(ACTIONS)))
        self.assertEqual(ACTIONS[policy.choose((0, 1, 2), allowed_all)], (10, 13))
        self.assertEqual(policy.adjusted, 0)
        allowed_few = [0, ACTIONS.index((5, 13))]
        self.assertEqual(ACTIONS[policy.choose((0, 1, 2), allowed_few)], (5, 13))
        self.assertEqual(policy.adjusted, 1)
        self.assertEqual(policy.decisions, 2)

    def test_real_day_never_breaks_budget(self):
        # u petit a high: demana molt i el pressupost s'acaba. Cap acció no permesa
        # (run_episode fallaria) i cap persona retallada.
        env, training = build_env("high", 0)
        policy = ManagerRulePolicy(env, "high", 0.30)
        reward, infos = run_episode(env, training[0], 123, policy)
        self.assertEqual(len(infos), 5)
        for info in infos:
            self.assertEqual(info["staff_trimmed"], 0)
        self.assertEqual(policy.decisions, 5)
        self.assertGreater(policy.adjusted, 0)


if __name__ == "__main__":
    unittest.main()
