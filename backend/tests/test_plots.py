"""Proves del gràfic de la diferència agent - quadrant (plots.py).

Fan servir dades inventades: cap número d'aquí és un resultat de l'agent.
"""

import tempfile
import unittest
from pathlib import Path

try:
    import matplotlib
except ImportError:
    matplotlib = None   # matplotlib només cal per als gràfics

from backend.evaluation.baselines import SCENARIOS
from backend.evaluation.evaluate import MAIN_CONDITION, count_passed


def fake_check(mean, half_width):
    """Un resultat de D2 inventat: passa si l'IC és tot per sobre de 0."""
    return {"reward_difference": {"mean": mean, "low": mean - half_width,
                                  "high": mean + half_width},
            "passed": mean - half_width > 0}


def fake_results():
    cases = []
    by_scenario = {}
    for scenario in SCENARIOS:
        for fold in range(3):
            cases.append({"scenario": scenario, "fold": fold,
                          "d2": fake_check(300 * fold - 200, 250)})
        by_scenario[scenario] = fake_check(100, 150)
    return {"conditions": {MAIN_CONDITION: {"cases": cases, "by_scenario": by_scenario}}}


class CountPassedTest(unittest.TestCase):
    def test_count_passed(self):
        # Per escenari: -200, 100 i 400 amb +-250 -> només passa el tercer cas.
        cases = fake_results()["conditions"][MAIN_CONDITION]["cases"]
        self.assertEqual(count_passed(cases), 3)
        self.assertEqual(count_passed([]), 0)


@unittest.skipIf(matplotlib is None, "cal matplotlib")
class DifferencePlotTest(unittest.TestCase):
    def test_plot_is_saved(self):
        from backend.evaluation.plots import plot_difference
        with tempfile.TemporaryDirectory() as folder:
            plot_difference(fake_results(), "Dades inventades", "prova.png", Path(folder))
            self.assertGreater((Path(folder) / "prova.png").stat().st_size, 0)


if __name__ == "__main__":
    unittest.main()
