"""Tests de la validació interna de les millores (improvements.py).

No executen la validació sencera (dura hores): comproven la partició dels
dies, els 5 nivells, la regla d'adopció i que una variant curta funciona.
"""

import unittest

from backend.algorithms.reinforcement import GreedyPolicy, QLearningAgent, train
from backend.evaluation import improvements
from backend.evaluation.improvements import (
    build_inner_env,
    decide_variant,
    evaluate_by_day,
    inner_split,
    relative_improvement,
)
from backend.simulation.forecast import (
    build_operating_days,
    compute_level_thresholds,
    forecast_level,
    load_hourly_entries,
    make_folds,
    shift_totals,
    split_fold,
)
from backend.simulation.rewards import shift_reward


class InnerSplitTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.days = build_operating_days(load_hourly_entries())
        cls.training, cls.evaluation = split_fold(make_folds(cls.days), 0)

    def test_14_and_6_days_without_overlap(self):
        inner_training, inner_validation = inner_split(self.training)
        self.assertEqual(len(inner_training), 14)
        self.assertEqual(len(inner_validation), 6)
        self.assertEqual(set(inner_training) & set(inner_validation), set())

    def test_validation_days_are_the_last_ones(self):
        inner_training, inner_validation = inner_split(self.training)
        self.assertLess(max(inner_training), min(inner_validation))

    def test_no_evaluation_day_is_used(self):
        inner_training, inner_validation = inner_split(self.training)
        used = set(inner_training) | set(inner_validation)
        self.assertEqual(used & set(self.evaluation), set())

    def test_five_levels_split_days_evenly(self):
        thresholds = compute_level_thresholds(self.days, self.training, 5)
        for shift in range(5):
            self.assertEqual(len(thresholds[shift]), 4)
            counts = [0, 0, 0, 0, 0]
            for day in self.training:
                total = shift_totals(self.days[day])[shift]
                counts[forecast_level(total, thresholds[shift])] += 1
            # 20 dies / 5 nivells: 4 per nivell (els empats poden moure'n algun).
            for count in counts:
                self.assertGreaterEqual(count, 2)

    def test_default_is_still_three_levels(self):
        thresholds = compute_level_thresholds(self.days, self.training)
        self.assertEqual(len(thresholds[0]), 2)


class AdoptionRuleTest(unittest.TestCase):
    def rewards(self, actual, a, ab):
        mean_rewards = {}
        for scenario in ["low", "normal", "high"]:
            mean_rewards[scenario] = {"actual": actual, "A": a, "A+B": ab}
        return mean_rewards

    def test_relative_improvement(self):
        mean_rewards = {"low": {"actual": 100.0, "A": 110.0},
                        "high": {"actual": 200.0, "A": 200.0}}
        # (10 % + 0 %) / 2 = 5 %
        self.assertAlmostEqual(relative_improvement(mean_rewards, "A", "actual"), 0.05)

    def test_nothing_improves_enough_keeps_actual(self):
        adopted, _ = decide_variant(self.rewards(1000.0, 1009.0, 1009.9))
        self.assertEqual(adopted, "actual")

    def test_exactly_one_percent_is_not_enough(self):
        adopted, _ = decide_variant(self.rewards(1000.0, 1010.0, 1010.0))
        self.assertEqual(adopted, "actual")

    def test_a_adopted_and_ab_not_better_than_a(self):
        adopted, steps = decide_variant(self.rewards(1000.0, 1020.0, 1025.0))
        self.assertEqual(adopted, "A")
        self.assertEqual(steps[1]["compared_with"], "A")

    def test_ab_compared_with_actual_when_a_fails(self):
        adopted, steps = decide_variant(self.rewards(1000.0, 1005.0, 1020.0))
        self.assertEqual(adopted, "A+B")
        self.assertEqual(steps[1]["compared_with"], "actual")

    def test_variants_ordered_from_simple_to_complex(self):
        names = [variant["name"] for variant in improvements.VARIANTS]
        self.assertEqual(names, ["actual", "A", "A+B"])
        self.assertEqual(improvements.VARIANTS[2]["alpha_min"], 0.01)
        self.assertEqual(improvements.VARIANTS[2]["episodes"], 60000)


class ShortRunTest(unittest.TestCase):
    def test_five_level_agent_trains_and_evaluates(self):
        env, _, inner_training, inner_validation = build_inner_env("normal", 5)
        agent = QLearningAgent(seed=0)
        train(env, agent, inner_training, 20, shift_reward)
        result = evaluate_by_day(env, inner_validation, GreedyPolicy(agent), repetitions=1)
        self.assertEqual(len(result["per_day"]), 6)
        self.assertGreaterEqual(result["wait_per_client"], 0.0)
        levels = set()
        for (state, action) in agent.q:
            levels.add(state[1])
        self.assertTrue(levels <= {0, 1, 2, 3, 4})


if __name__ == "__main__":
    unittest.main()
