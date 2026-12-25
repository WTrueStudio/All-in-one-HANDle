"""Proves de l'avaluació final (backend/evaluation/evaluate.py).

No fan l'avaluació sencera: comproven que cap dia d'avaluació s'usa per
entrenar, calibrar o fer llindars, que les comparacions són aparellades,
l'estadística de D2 i la validació de plantilles.
"""

import unittest

from backend.algorithms.reinforcement import GreedyPolicy, QLearningAgent
from backend.evaluation.baselines import (
    ConstantPolicy,
    RandomPolicy,
    ShiftSchedulePolicy,
    run_episode,
)
from backend.evaluation.evaluate import (
    build_evaluation_env,
    d2_check,
    day_can_be_staffed,
    mean_and_ci,
    simulate_policies,
    wait_per_client,
)
from backend.evaluation.train import build_env
from backend.simulation.casino_rl_env import ACTIONS
from backend.simulation.environment import CasinoParameters
from backend.simulation.forecast import (
    build_operating_days,
    compute_level_thresholds,
    load_hourly_entries,
)


class NoLeakTest(unittest.TestCase):
    def test_evaluation_days_never_used_before_evaluation(self):
        operating_days = build_operating_days(load_hourly_entries())
        for fold in range(3):
            for levels in [3, 5]:
                env, training, evaluation = build_evaluation_env("normal", fold, levels, True)
                # Cap dia d'avaluació a l'entrenament (ni, per tant, als llindars).
                self.assertEqual(set(training) & set(evaluation), set())
                self.assertEqual(len(training), 20)
                self.assertEqual(len(evaluation), 10)
                self.assertEqual(env.thresholds,
                                 compute_level_thresholds(operating_days, training, levels))
            # L'entrenament de l'agent i el calibratge de la regla de gerent
            # (train.build_env) fan servir els mateixos 20 dies.
            _, train_days = build_env("normal", fold)
            self.assertEqual(set(train_days), set(training))


class PairedSeedsTest(unittest.TestCase):
    def test_same_seed_same_arrivals_for_every_policy(self):
        env, _, evaluation = build_evaluation_env("high", 0, 3, True)
        full = len(ACTIONS) - 1   # (20, 25): cap 2 torns dins del pressupost
        policies = [ConstantPolicy(0), ShiftSchedulePolicy([full, full, 0, 0, 0]), RandomPolicy(5),
                    GreedyPolicy(QLearningAgent(seed=1))]
        arrivals = []
        for policy in policies:
            _, infos = run_episode(env, evaluation[0], 300_007, policy)
            day = []
            for info in infos:
                day = day + info["hourly_arrivals"]
            arrivals.append(day)
        for other in arrivals[1:]:
            self.assertEqual(other, arrivals[0])


class StatisticsTest(unittest.TestCase):
    def test_mean_and_ci(self):
        interval = mean_and_ci([1.0, 2.0, 3.0, 4.0, 5.0], 2.0)
        self.assertAlmostEqual(interval["mean"], 3.0)
        # s = arrel(2,5) = 1,5811; mig ample = 2 x 1,5811 / arrel(5) = 1,4142
        self.assertAlmostEqual(interval["low"], 3.0 - 1.41421, places=4)
        self.assertAlmostEqual(interval["high"], 3.0 + 1.41421, places=4)

    def test_wait_per_client_is_ratio_of_sums(self):
        days = [{"wait": 100.0, "arrivals": 10.0}, {"wait": 0.0, "arrivals": 90.0}]
        self.assertAlmostEqual(wait_per_client(days), 1.0)

    def test_d2_passes_only_with_both_conditions(self):
        agent = [{"wait": 150.0, "arrivals": 100.0}]
        quadrant = [{"wait": 100.0, "arrivals": 100.0}]
        positive = [10.0, 12.0, 11.0, 9.0, 13.0]
        self.assertTrue(d2_check(positive, agent, quadrant, 2.262)["passed"])
        # Espera +2 min per client: no passa encara que guanyi en recompensa.
        worse = [{"wait": 300.0, "arrivals": 100.0}]
        self.assertFalse(d2_check(positive, worse, quadrant, 2.262)["passed"])
        # IC que toca el 0: no passa.
        mixed = [10.0, -12.0, 11.0, -9.0, 1.0]
        self.assertFalse(d2_check(mixed, agent, quadrant, 2.262)["passed"])


class StaffingTest(unittest.TestCase):
    def test_day_within_budget_can_be_staffed(self):
        parameters = CasinoParameters()
        full = ACTIONS.index((20, 25))
        self.assertTrue(day_can_be_staffed([full, full, 0, 0, 0], parameters))
        self.assertTrue(day_can_be_staffed([0, 0, 0, 0, 0], parameters))

    def test_day_over_budget_cannot_be_staffed(self):
        parameters = CasinoParameters()
        full = ACTIONS.index((20, 25))
        self.assertFalse(day_can_be_staffed([full] * 5, parameters))


class SimulateTest(unittest.TestCase):
    def test_simulate_policies_no_trimming(self):
        env, _, evaluation = build_evaluation_env("normal", 1, 3, True)
        policies = {"constant": lambda seed: ConstantPolicy(ACTIONS.index((10, 13))),
                    "aleatoria": lambda seed: RandomPolicy(seed)}
        per_day, actions, trimmed = simulate_policies(env, evaluation[:2], policies,
                                                      repetitions=2)
        self.assertEqual(len(per_day["constant"]), 2)
        self.assertEqual(len(actions["aleatoria"]), 2)
        self.assertEqual(len(actions["aleatoria"][0]), 5)
        self.assertEqual(trimmed, {"constant": 0, "aleatoria": 0})
        # Mateixes seeds: les dues polítiques veuen les mateixes arribades.
        for index in range(2):
            self.assertEqual(per_day["constant"][index]["arrivals"],
                             per_day["aleatoria"][index]["arrivals"])


if __name__ == "__main__":
    unittest.main()
