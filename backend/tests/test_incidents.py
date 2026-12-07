import unittest
from unittest.mock import patch

from backend.simulation.environment import CasinoEnvironment, CasinoParameters


class IncidentTests(unittest.TestCase):
    def test_incidents_are_disabled_by_default_even_with_certain_probabilities(self):
        configured = CasinoParameters(absence_probability=1, demand_spike_probability=1)
        first = CasinoEnvironment(parameters=configured, seed=7)
        second = CasinoEnvironment(seed=7)
        staff = {"dealer": 2, "security": 1, "supervisor": 1}
        for _ in range(8):
            result = first.step(20, staff, 2, 0)
            self.assertEqual(result, second.step(20, staff, 2, 0))
            self.assertEqual(result["incidents"], ())
            self.assertEqual(result["absences_by_role"], {})

    def test_seed_replays_the_same_events_across_staffing_and_opening_policies(self):
        parameters = CasinoParameters(
            incidents_enabled=True, absence_probability=0.25, demand_spike_probability=1,
        )
        closed = CasinoEnvironment(parameters=parameters, seed=7)
        open_casino = CasinoEnvironment(parameters=parameters, seed=7)
        staff = {"dealer": 6, "security": 2, "slot_attendant": 3, "supervisor": 1}
        seen_incidents = set()
        scheduled_absence = False
        for _ in range(72):
            closed_result = closed.step(20, {}, 0, [])
            open_result = open_casino.step(20, staff, 6, [2, 1], reserve_by_role={"dealer": 2})
            self.assertEqual(open_result["incidents"], closed_result["incidents"])
            self.assertEqual(open_result["arrivals"], closed_result["arrivals"])
            self.assertEqual(closed_result["absences_by_role"], {})
            seen_incidents.update(open_result["incidents"])
            if open_result["absences_by_role"]:
                scheduled_absence = True
        self.assertEqual(seen_incidents, {"absence", "demand_spike"})
        self.assertTrue(scheduled_absence)

    def test_incident_draws_run_even_for_zero_probabilities_and_empty_staff(self):
        parameters = CasinoParameters(
            incidents_enabled=True, absence_probability=0, demand_spike_probability=0,
        )
        env = CasinoEnvironment(parameters=parameters, seed=7)
        env.reset(start_slot=6, seed=7)
        with (
            patch.object(env._random, "random", wraps=env._random.random) as draw,
            patch.object(env._random, "randrange", wraps=env._random.randrange) as draw_start,
        ):
            first = env.step(0, {}, 0, 0)
            self.assertEqual(first["incidents"], ())
            # One draw per roster position, one for the spike, one for revenue.
            self.assertEqual(draw.call_count, sum(parameters.max_staff_by_role.values()) + 2)
            draw_start.assert_called_once()
            draw.reset_mock()

            env.step(0, {}, 0, 0)
            self.assertEqual(draw.call_count, 1)
            draw_start.assert_called_once()

    def test_scheduled_absence_reduces_capacity_and_reserve_can_cover_it(self):
        parameters = CasinoParameters(
            incidents_enabled=True, absence_probability=0.5, demand_spike_probability=0,
            max_staff_by_role={"dealer": 2, "security": 1, "slot_attendant": 0, "supervisor": 0},
            reserve_arrival_minutes=0, tables_per_supervisor=None,
        )
        env = CasinoEnvironment(parameters=parameters, seed=1)
        staff = {"dealer": 1, "security": 1}
        initial = env.step(0, staff, 1, 0, reserve_by_role={"dealer": 1})
        self.assertEqual(initial["incidents"], ("absence",))
        self.assertEqual(initial["absences_by_role"], {"dealer": 1})
        self.assertEqual(initial["open_tables"], 0)
        self.assertAlmostEqual(initial["labor_cost"], 23.0 + 25.0 + 5.75)

        covered = env.step(0, staff, 1, 0)
        self.assertEqual(covered["absences_by_role"], {"dealer": 1})
        self.assertEqual(covered["reserve_activated"], 1)
        self.assertEqual(covered["open_tables"], 1)
        self.assertAlmostEqual(covered["labor_cost"], 2 * 23.0 + 25.0 + 20.0)

    def test_spike_changes_only_the_rate_during_its_three_hour_window(self):
        parameters = CasinoParameters(incidents_enabled=True, demand_spike_probability=1, absence_probability=0)
        env = CasinoEnvironment(parameters=parameters, seed=7)
        env.reset(start_slot=6, seed=7)
        with (
            patch.object(env._random, "randrange", return_value=30) as draw_start,
            patch.object(env._random, "expovariate", return_value=1_000) as gap,
        ):
            result = []
            for _ in range(5):
                result.append(env.step(60, {}, 0, 0)["incidents"])

        self.assertEqual(result, [("demand_spike",)] * 4 + [()])
        self.assertEqual([call.args[0] for call in gap.call_args_list], [1, 1.5, 1.5, 1.5, 1.5, 1, 1])
        draw_start.assert_called_once()

    def test_late_spike_crosses_midnight_and_preserves_known_arrivals(self):
        parameters = CasinoParameters(incidents_enabled=True, demand_spike_probability=1, absence_probability=0)
        env = CasinoEnvironment(parameters=parameters, seed=7)
        env.reset(start_slot=23, seed=7)
        with patch.object(env._random, "randrange", side_effect=lambda stop: stop - 1) as draw_start:
            for _ in range(3):
                result = env.step(5, {}, 0, 0, use_actual_arrivals=True)
                self.assertEqual(result["incidents"], ("demand_spike",))
                self.assertEqual(result["arrivals"], 5)
            self.assertEqual(env.step(5, {}, 0, 0, use_actual_arrivals=True)["incidents"], ())
            draw_start.assert_called_once()

    def test_reset_with_seed_replays_incident_draws(self):
        parameters = CasinoParameters(incidents_enabled=True, demand_spike_probability=1)
        env = CasinoEnvironment(parameters=parameters)
        staff = {"dealer": 1, "security": 1, "supervisor": 1}
        env.reset(start_slot=18, seed=7)
        initial = [env.step(20, staff, 1, 0) for _ in range(24)]

        env.reset(start_slot=18, seed=7)
        self.assertEqual([env.step(20, staff, 1, 0) for _ in range(24)], initial)

    def test_incident_assumptions_are_validated(self):
        for kwargs in (
            {"incidents_enabled": 1}, {"absence_probability": -0.1},
            {"demand_spike_probability": 1.1}, {"demand_spike_multiplier": 0.9},
            {"demand_spike_duration_minutes": 0}, {"demand_spike_duration_minutes": 1_201},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                CasinoParameters(**kwargs)
