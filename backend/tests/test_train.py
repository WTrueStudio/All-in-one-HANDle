"""Proves de train.py: espera per client."""

import unittest

from backend.evaluation.baselines import ConstantPolicy
from backend.evaluation.train import build_env, evaluate_policy


class WaitPerClientTest(unittest.TestCase):
    def test_wait_per_client_is_total_wait_over_arrivals(self):
        env, training = build_env("normal", 0)
        result = evaluate_policy(env, training[:2], ConstantPolicy(0), repetitions=1)
        # Amb el casino tancat tothom espera: l'espera per client ha de ser positiva
        # i no pot ser més gran que l'espera per dia.
        self.assertGreater(result["wait_per_client"], 0.0)
        self.assertLess(result["wait_per_client"], result["wait"])


if __name__ == "__main__":
    unittest.main()
