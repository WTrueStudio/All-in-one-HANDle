"""Proves dels estats assolibles i de la cobertura de l'entrenament.

reachable_states() (casino_rl_env.py) calcula sense simular quins estats es
pot trobar l'agent; state_coverage() (train.py) els compara amb els visitats.
"""

import unittest
from random import Random

from backend.algorithms.reinforcement import QLearningAgent
from backend.evaluation.train import state_coverage
from backend.simulation.casino_rl_env import CasinoRLEnv, reachable_states
from backend.simulation.environment import CasinoParameters
from backend.simulation.forecast import (
    build_operating_days,
    compute_level_thresholds,
    load_hourly_entries,
    make_folds,
    split_fold,
)


def make_env(number_of_levels=3):
    """Entorn amb els dies d'entrenament de la partició 1 i imprevistos activats."""
    days = build_operating_days(load_hourly_entries())
    training, _ = split_fold(make_folds(days), 0)
    thresholds = compute_level_thresholds(days, training, number_of_levels)
    parameters = CasinoParameters(incidents_enabled=True)
    return CasinoRLEnv(days, thresholds, scenario="normal", parameters=parameters), training


class ReachableStatesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env, cls.training = make_env()
        cls.reachable = reachable_states(cls.env, cls.training)

    def test_first_shift_always_has_all_hours(self):
        # Al torn 0 no s'ha gastat res: el nivell d'hores sempre és 2.
        for (shift, level, hours) in self.reachable:
            if shift == 0:
                self.assertEqual(hours, 2)

    def test_states_are_within_bounds(self):
        for (shift, level, hours) in self.reachable:
            self.assertIn(shift, range(5))
            self.assertIn(level, range(3))
            self.assertIn(hours, range(3))

    def test_random_play_only_finds_reachable_states(self):
        # Juguem a l'atzar (amb imprevistos): tot estat vist ha de ser assolible.
        rng = Random(7)
        seen = set()
        for episode in range(60):
            day = self.training[episode % len(self.training)]
            state = self.env.reset(day, 900 + episode)
            done = False
            while not done:
                seen.add(state)
                state, info, done = self.env.step(rng.choice(self.env.allowed_actions()))
        self.assertTrue(seen <= self.reachable, seen - self.reachable)

    def test_five_levels_give_more_states(self):
        env5, training = make_env(5)
        reachable5 = reachable_states(env5, training)
        self.assertGreater(len(reachable5), len(self.reachable))
        for (shift, level, hours) in reachable5:
            self.assertIn(level, range(5))


class CoverageTest(unittest.TestCase):
    def test_coverage_lists_missing_states(self):
        env, training = make_env()
        reachable = reachable_states(env, training)
        agent = QLearningAgent(seed=0)
        # Un agent que només ha vist un estat assolible.
        first = sorted(reachable)[0]
        agent.visits[(first, 0)] = 1
        coverage = state_coverage(agent, env, training)
        self.assertEqual(coverage["reachable"], len(reachable))
        self.assertEqual(coverage["visited_reachable"], 1)
        self.assertEqual(len(coverage["missing"]), len(reachable) - 1)
        self.assertNotIn(list(first), coverage["missing"])


if __name__ == "__main__":
    unittest.main()
