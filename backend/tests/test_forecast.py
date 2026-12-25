"""Proves del mòdul de dades de previsió (backend/simulation/forecast.py)."""

import unittest
from datetime import date

from backend.simulation.forecast import (
    HOURS_PER_DAY,
    build_operating_days,
    compute_level_thresholds,
    forecast_level,
    load_hourly_entries,
    make_folds,
    shift_totals,
    split_fold,
)


class OperatingDayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = load_hourly_entries()
        cls.days = build_operating_days(cls.entries)

    def test_there_are_30_days_of_20_hours(self):
        self.assertEqual(len(self.days), 30)
        for forecast in self.days.values():
            self.assertEqual(len(forecast), HOURS_PER_DAY)

    def test_august_31_is_excluded_and_august_30_is_the_last_day(self):
        self.assertNotIn(date(2026, 8, 31), self.days)
        self.assertEqual(max(self.days), date(2026, 8, 30))
        self.assertEqual(min(self.days), date(2026, 8, 1))

    def test_hours_after_midnight_belong_to_the_previous_day(self):
        # Les hores 0 i 1 del 31 d'agost (60 i 24 entrades) tanquen el dia del 30.
        last_day = self.days[date(2026, 8, 30)]
        self.assertEqual(last_day[18], self.entries[(date(2026, 8, 31), 0)])
        self.assertEqual(last_day[19], self.entries[(date(2026, 8, 31), 1)])
        # La primera hora del dia operatiu són les 06:00 del mateix dia.
        self.assertEqual(last_day[0], self.entries[(date(2026, 8, 30), 6)])

    def test_total_matches_the_csv_without_the_hours_outside_the_month(self):
        csv_total = sum(self.entries.values())
        # Fora dels dies operatius queden les hores 0-1 de l'1 d'agost
        # (pertanyen al 31 de juliol) i les hores 2-23 del 31 d'agost.
        outside = self.entries[(date(2026, 8, 1), 0)] + self.entries[(date(2026, 8, 1), 1)]
        for hour in range(2, 24):
            outside += self.entries[(date(2026, 8, 31), hour)]
        days_total = sum(sum(forecast) for forecast in self.days.values())
        self.assertEqual(days_total, csv_total - outside)

    def test_shift_totals_add_up_to_the_day(self):
        for forecast in self.days.values():
            totals = shift_totals(forecast)
            self.assertEqual(len(totals), 5)
            self.assertEqual(sum(totals), sum(forecast))


class FoldTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.days = build_operating_days(load_hourly_entries())
        cls.folds = make_folds(cls.days)

    def test_three_consecutive_blocks_of_ten_days(self):
        self.assertEqual([len(fold) for fold in self.folds], [10, 10, 10])
        self.assertEqual(self.folds[0][0], date(2026, 8, 1))
        self.assertEqual(self.folds[0][-1], date(2026, 8, 10))
        self.assertEqual(self.folds[2][-1], date(2026, 8, 30))

    def test_training_and_evaluation_days_do_not_overlap(self):
        for index in range(3):
            training, evaluation = split_fold(self.folds, index)
            self.assertEqual(len(training), 20)
            self.assertEqual(len(evaluation), 10)
            self.assertEqual(set(training) & set(evaluation), set())
            self.assertEqual(set(training) | set(evaluation), set(self.days))


class LevelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.days = build_operating_days(load_hourly_entries())
        cls.folds = make_folds(cls.days)

    def test_levels_split_training_days_in_thirds(self):
        training, _ = split_fold(self.folds, 0)
        thresholds = compute_level_thresholds(self.days, training)
        for shift in range(5):
            counts = [0, 0, 0]
            for day in training:
                total = shift_totals(self.days[day])[shift]
                counts[forecast_level(total, thresholds[shift])] += 1
            # Amb 20 dies i sense empats esperem 6, 7 i 7.
            self.assertEqual(sum(counts), 20)
            self.assertGreaterEqual(min(counts), 5)

    def test_thresholds_ignore_evaluation_days(self):
        training, evaluation = split_fold(self.folds, 1)
        original = compute_level_thresholds(self.days, training)
        # Canviem molt un dia d'avaluació: els llindars no han de canviar.
        modified = dict(self.days)
        modified[evaluation[0]] = [100000] * HOURS_PER_DAY
        self.assertEqual(compute_level_thresholds(modified, training), original)

    def test_thresholds_depend_on_the_fold(self):
        all_thresholds = []
        for index in range(3):
            training, _ = split_fold(self.folds, index)
            all_thresholds.append(compute_level_thresholds(self.days, training))
        self.assertNotEqual(all_thresholds[0], all_thresholds[1])

    def test_level_boundaries(self):
        self.assertEqual(forecast_level(0, [100, 200]), 0)
        self.assertEqual(forecast_level(99, [100, 200]), 0)
        self.assertEqual(forecast_level(100, [100, 200]), 1)
        self.assertEqual(forecast_level(199, [100, 200]), 1)
        self.assertEqual(forecast_level(200, [100, 200]), 2)
        self.assertEqual(forecast_level(10**6, [100, 200]), 2)


if __name__ == "__main__":
    unittest.main()
