"""Proves de l'agent de Q-Learning (backend/algorithms/reinforcement.py)."""

import os
import tempfile
import unittest

from backend.algorithms.reinforcement import GreedyPolicy, QLearningAgent, train
from backend.simulation.casino_rl_env import CasinoRLEnv
from backend.simulation.forecast import (
    build_operating_days,
    compute_level_thresholds,
    load_hourly_entries,
    make_folds,
    split_fold,
)
from backend.simulation.rewards import shift_reward

S = (0, 1, 2)       # un estat qualsevol
S2 = (1, 1, 2)      # l'estat següent


class UpdateTests(unittest.TestCase):
    def test_first_update_at_the_end_of_the_day_copies_the_reward(self):
        agent = QLearningAgent()
        agent.update(S, 3, 100.0, None, [], done=True)
        # Primera visita: alfa = 1/1 = 1, per tant Q = recompensa.
        self.assertEqual(agent.get_q(S, 3), 100.0)

    def test_alpha_one_over_n_averages_the_first_samples(self):
        agent = QLearningAgent()
        agent.update(S, 3, 100.0, None, [], done=True)
        agent.update(S, 3, 200.0, None, [], done=True)
        # Segona visita: alfa = 1/2 -> mitjana de 100 i 200.
        self.assertAlmostEqual(agent.get_q(S, 3), 150.0)

    def test_alpha_never_goes_below_the_minimum(self):
        agent = QLearningAgent(alpha_min=0.02)
        for _ in range(100):
            agent.update(S, 3, 0.0, None, [], done=True)
        # Ara Q = 0. Una mostra de 1.000 amb alfa = 0,02 (no 1/101) -> 20.
        agent.update(S, 3, 1000.0, None, [], done=True)
        self.assertAlmostEqual(agent.get_q(S, 3), 20.0)

    def test_future_uses_the_best_allowed_action_only(self):
        agent = QLearningAgent(gamma=1.0)
        agent.q[(S2, 0)] = 50.0
        agent.q[(S2, 1)] = 500.0          # la millor, però no és permesa
        agent.update(S, 3, 10.0, S2, [0], done=False)
        self.assertAlmostEqual(agent.get_q(S, 3), 60.0)   # 10 + 1 x 50


class ChoiceTests(unittest.TestCase):
    def test_greedy_choice_takes_the_highest_q_among_allowed(self):
        agent = QLearningAgent()
        agent.q[(S, 5)] = 10.0
        agent.q[(S, 7)] = 30.0
        agent.q[(S, 9)] = 99.0
        self.assertEqual(agent.choose(S, [5, 7], explore=False), 7)

    def test_ties_are_broken_among_allowed_actions(self):
        agent = QLearningAgent(seed=1)
        seen = set()
        for _ in range(200):
            seen.add(agent.choose(S, [2, 4, 6], explore=False))
        self.assertEqual(seen, {2, 4, 6})

    def test_epsilon_decays_to_the_minimum_at_70_percent(self):
        agent = QLearningAgent(epsilon_start=1.0, epsilon_end=0.05)
        values = []
        for episode in [0, 350, 699, 700, 999]:
            agent.set_epsilon_for_episode(episode, 1000)
            values.append(agent.epsilon)
        self.assertAlmostEqual(values[0], 1.0)
        self.assertTrue(values[0] > values[1] > values[2] > 0.05)
        self.assertAlmostEqual(values[3], 0.05)
        self.assertAlmostEqual(values[4], 0.05)

    def test_save_and_load_keep_the_table(self):
        agent = QLearningAgent()
        agent.update(S, 3, 100.0, None, [], done=True)
        path = os.path.join(tempfile.mkdtemp(), "q.json")
        agent.save(path)
        other = QLearningAgent()
        other.load(path)
        self.assertEqual(other.q, agent.q)
        self.assertEqual(other.visits, agent.visits)


class TrainingTests(unittest.TestCase):
    def test_short_training_runs_and_returns_a_curve(self):
        days = build_operating_days(load_hourly_entries())
        training, _ = split_fold(make_folds(days), 0)
        env = CasinoRLEnv(days, compute_level_thresholds(days, training))
        agent = QLearningAgent(seed=0)
        curve = train(env, agent, training, 100, shift_reward, block=25)
        self.assertEqual(len(curve), 4)
        # Després d'entrenar, la política voraç només tria accions permeses.
        state = env.reset(training[0], 1)
        allowed = env.allowed_actions()
        self.assertIn(GreedyPolicy(agent).choose(state, allowed), allowed)


if __name__ == "__main__":
    unittest.main()
