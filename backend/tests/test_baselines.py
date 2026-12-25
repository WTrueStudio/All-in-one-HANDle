"""Proves de les polítiques de referència (backend/evaluation/baselines.py)."""

import unittest

from backend.evaluation.baselines import (
    ConstantPolicy,
    ShiftSchedulePolicy,
    best_schedules_by_table,
    fits_budget,
    hours_per_action,
    insert_if_among_best,
    run_episode,
)
from backend.simulation.casino_rl_env import ACTIONS, CLOSED_ACTION, CasinoRLEnv
from backend.simulation.environment import CasinoParameters
from backend.simulation.forecast import (
    build_operating_days,
    compute_level_thresholds,
    load_hourly_entries,
    make_folds,
    split_fold,
)

BUDGET = {"dealer": 240, "supervisor": 64, "slot_attendant": 96, "security": 64}
FULL = len(ACTIONS) - 1   # 20 taules i 25 grups


class BudgetTests(unittest.TestCase):
    def setUp(self):
        self.usage = hours_per_action(CasinoParameters())

    def test_opening_everything_all_day_does_not_fit(self):
        self.assertFalse(fits_budget([FULL] * 5, self.usage, BUDGET))
        self.assertTrue(fits_budget([CLOSED_ACTION] * 5, self.usage, BUDGET))
        # Tres torns al màxim sí que hi caben (seguretat: 3 x 5 x 4 = 60 <= 64 h).
        self.assertTrue(fits_budget([FULL] * 3, self.usage, BUDGET))

    def test_unlimited_budget_accepts_everything(self):
        unlimited = {"dealer": None, "supervisor": None, "slot_attendant": None, "security": None}
        self.assertTrue(fits_budget([FULL] * 5, self.usage, unlimited))


class EnumerationTests(unittest.TestCase):
    def setUp(self):
        self.usage = hours_per_action(CasinoParameters())

    def test_keeps_the_best_values_in_order(self):
        best = []
        for value in [3, 9, 1, 7, 5, 8]:
            insert_if_among_best(best, value, [value], 3)
        self.assertEqual([item[0] for item in best], [9, 8, 7])

    def test_bigger_is_better_table_respects_the_budget(self):
        # Si cada acció val tant com unitats obre, el millor seria obrir-ho tot,
        # però no hi cap: el resultat ha de respectar el pressupost.
        table = []
        for shift in range(5):
            row = []
            for tables, groups in ACTIONS:
                row.append(tables + groups)
            table.append(row)
        best = best_schedules_by_table(table, self.usage, BUDGET, how_many=3)
        self.assertEqual(len(best), 3)
        for value, schedule in best:
            self.assertTrue(fits_budget(schedule, self.usage, BUDGET))
        self.assertNotEqual(best[0][1], [FULL] * 5)

    def test_without_budget_each_shift_takes_its_best_action(self):
        unlimited = {"dealer": None, "supervisor": None, "slot_attendant": None, "security": None}
        table = []
        for shift in range(5):
            row = [0.0] * len(ACTIONS)
            row[shift + 3] = 10.0   # cada torn té una acció preferida diferent
            table.append(row)
        best = best_schedules_by_table(table, self.usage, unlimited, how_many=1)
        self.assertEqual(best[0][1], [3, 4, 5, 6, 7])
        self.assertEqual(best[0][0], 50.0)


class PolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        days = build_operating_days(load_hourly_entries())
        training, _ = split_fold(make_folds(days), 0)
        cls.training = training
        cls.env = CasinoRLEnv(days, compute_level_thresholds(days, training))

    def test_schedule_policy_follows_the_shift(self):
        policy = ShiftSchedulePolicy([1, 2, 3, 4, 5])
        _, infos = run_episode(self.env, self.training[0], 1, policy)
        self.assertEqual([info["action"] for info in infos], [1, 2, 3, 4, 5])

    def test_closed_all_day_earns_nothing(self):
        reward, infos = run_episode(self.env, self.training[0], 1, ConstantPolicy(CLOSED_ACTION))
        self.assertEqual(len(infos), 5)
        # Sense unitats obertes no hi ha costos ni ingressos, però sí espera.
        for info in infos:
            self.assertEqual(info["profit"], 0.0)
        self.assertLessEqual(reward, 0.0)


if __name__ == "__main__":
    unittest.main()
