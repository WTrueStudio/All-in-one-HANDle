"""Proves de train.py: nivells dels agents antics, espera per client i columnes del registre."""

import csv
import json
import os
import tempfile
import unittest

from backend.evaluation.baselines import ConstantPolicy
from backend.evaluation.train import (
    AGENTS_DIR,
    LEGACY_NUMBER_OF_LEVELS,
    LOG_COLUMNS,
    LOG_FILE,
    agent_number_of_levels,
    build_env,
    evaluate_policy,
)

class NumberOfLevelsTest(unittest.TestCase):
    def write_curve(self, data):
        handle, path = tempfile.mkstemp(suffix=".json")
        with os.fdopen(handle, "w", encoding="utf-8") as file:
            json.dump(data, file)
        self.addCleanup(os.remove, path)
        return path

    def test_curve_without_field_means_three_levels(self):
        path = self.write_curve({"block": 500, "curve": [1.0]})
        self.assertEqual(LEGACY_NUMBER_OF_LEVELS, 3)
        self.assertEqual(agent_number_of_levels(path), 3)

    def test_curve_with_field_is_respected(self):
        path = self.write_curve({"block": 500, "curve": [1.0], "number_of_levels": 5})
        self.assertEqual(agent_number_of_levels(path), 5)

    def test_phase_5_agents_are_three_levels(self):
        # Els 9 agents de la fase 5 no tenen el camp: es tracten com a 3 nivells.
        for scenario in ["low", "normal", "high"]:
            for fold in [1, 2, 3]:
                path = AGENTS_DIR / f"q_{scenario}_p{fold}_curve.json"
                self.assertEqual(agent_number_of_levels(path), 3)


class WaitPerClientTest(unittest.TestCase):
    def test_wait_per_client_is_total_wait_over_arrivals(self):
        env, training = build_env("normal", 0)
        result = evaluate_policy(env, training[:2], ConstantPolicy(0), repetitions=1)
        # Amb el casino tancat tothom espera: l'espera per client ha de ser positiva
        # i no pot ser més gran que l'espera per dia.
        self.assertGreater(result["wait_per_client"], 0.0)
        self.assertLess(result["wait_per_client"], result["wait"])


class LogColumnsTest(unittest.TestCase):
    def test_csv_header_matches_log_columns(self):
        with open(LOG_FILE, encoding="utf-8", newline="") as file:
            header = next(csv.reader(file))
        self.assertEqual(header, LOG_COLUMNS)
        self.assertIn("agent_espera_min_dia", header)
        self.assertIn("agent_espera_per_client", header)
        self.assertNotIn("agent_espera_min_client", header)
        self.assertIn("quadrant_espera_min_dia", header)
        self.assertIn("quadrant_espera_per_client", header)
        self.assertNotIn("quadrant_espera_min_client", header)

    def test_every_row_has_all_columns(self):
        # Cap fila barrejada: totes tenen exactament les columnes de la capçalera.
        with open(LOG_FILE, encoding="utf-8", newline="") as file:
            rows = list(csv.reader(file))
        for row in rows:
            self.assertEqual(len(row), len(LOG_COLUMNS), row[:2])


if __name__ == "__main__":
    unittest.main()
