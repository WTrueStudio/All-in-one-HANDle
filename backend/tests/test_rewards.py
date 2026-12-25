"""Proves de la recompensa (backend/simulation/rewards.py)."""

import unittest

from backend.simulation.rewards import WAIT_PENALTY, shift_reward


class RewardTests(unittest.TestCase):
    def test_default_penalty_is_the_declared_assumption(self):
        self.assertEqual(WAIT_PENALTY, 0.42)

    def test_hand_calculation(self):
        # 1.000 $ de benefici i 100 minuts-client d'espera:
        # 1.000 - 0,42 x 100 = 958 $.
        info = {"profit": 1000.0, "waiting_customer_minutes": 100.0}
        self.assertAlmostEqual(shift_reward(info), 958.0)

    def test_without_waiting_the_reward_is_the_profit(self):
        info = {"profit": -250.0, "waiting_customer_minutes": 0.0}
        self.assertAlmostEqual(shift_reward(info), -250.0)

    def test_zero_penalty_ignores_waiting(self):
        info = {"profit": 500.0, "waiting_customer_minutes": 1000.0}
        self.assertAlmostEqual(shift_reward(info, wait_penalty=0.0), 500.0)
        self.assertAlmostEqual(shift_reward(info, wait_penalty=1.0), -500.0)


if __name__ == "__main__":
    unittest.main()
