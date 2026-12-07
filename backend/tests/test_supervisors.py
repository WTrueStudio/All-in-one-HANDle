import unittest

from backend.simulation.environment import CasinoEnvironment, CasinoParameters


class SupervisorTests(unittest.TestCase):
    def test_one_supervisor_covers_eight_tables_and_two_cover_sixteen(self):
        staff = {"dealer": 20, "slot_attendant": 1, "security": 2}
        for supervisors, expected_tables in ((1, 8), (2, 16)):
            with self.subTest(supervisors=supervisors):
                env = CasinoEnvironment()
                result = env.step(0, {**staff, "supervisor": supervisors}, 20, 1)
                self.assertEqual(result["open_tables"], expected_tables)
                self.assertEqual(result["open_machine_groups"], 1)
                self.assertEqual(env.get_state(0)["supervisor_on_duty"], supervisors)
                self.assertAlmostEqual(result["labor_cost"], 20 * 23.0 + 24.0 + 2 * 25.0 + supervisors * 42.0)

    def test_omitted_and_zero_supervisors_both_close_tables(self):
        staff = {"dealer": 1, "slot_attendant": 1, "security": 2}
        env = CasinoEnvironment()
        omitted = env.step(0, staff, 1, 1)

        env.reset()
        result = env.step(0, {**staff, "supervisor": 0}, 1, 1)
        for key in ("open_tables", "open_machine_groups", "labor_cost"):
            self.assertEqual(omitted[key], result[key])
        self.assertEqual(result["open_tables"], 0)
        self.assertEqual(result["open_machine_groups"], 1)
        self.assertEqual(env.get_state(0)["supervisor_on_duty"], 0)

    def test_explicit_none_disables_the_supervisor_ratio(self):
        env = CasinoEnvironment(parameters=CasinoParameters(tables_per_supervisor=None))
        result = env.step(0, {"dealer": 20, "security": 2}, 20, 0)
        self.assertEqual(result["open_tables"], 20)
        self.assertAlmostEqual(result["labor_cost"], 20 * 23.0 + 2 * 25.0)

    def test_reserve_supervisor_opens_tables_at_arrival_with_the_configured_ratio(self):
        parameters = CasinoParameters(tables_per_supervisor=2)
        env = CasinoEnvironment(parameters=parameters)
        staff = {"dealer": 3, "security": 2}
        initial = env.step(0, staff, 3, 0, reserve_by_role={"supervisor": 1})
        self.assertEqual(initial["open_tables"], 0)
        self.assertEqual(env.get_state(0)["supervisor_on_call"], 1)
        self.assertAlmostEqual(initial["reserve_cost"], 10.5)

        result = env.step(0, {**staff, "supervisor": 1}, 3, 0)
        self.assertEqual(result["reserve_activated"], 1)
        self.assertEqual(result["open_tables"], 2)
        self.assertAlmostEqual(result["operating_cost"], 4.0)
        self.assertAlmostEqual(result["labor_cost"], 3 * 23.0 + 2 * 25.0 + 42.0 + 20.0)

    def test_occupied_table_keeps_supervision_until_the_session_ends(self):
        parameters = CasinoParameters(
            staff_shift_slots=1, table_session_minutes=130, table_customer_share=1,
        )
        env = CasinoEnvironment(parameters=parameters, seed=7)
        staff = {"dealer": 1, "security": 1}
        env.step(1, {**staff, "supervisor": 1}, 1, 0, use_actual_arrivals=True)

        result = env.step(0, staff, 1, 0)
        self.assertEqual(result["open_tables"], 0)
        self.assertEqual(result["table_players"], 1)
        self.assertAlmostEqual(result["labor_cost"], 23.0 + 25.0 + 42.0)

    def test_supervisor_ratio_and_cost_are_validated(self):
        for kwargs in (
            {"tables_per_supervisor": 0}, {"tables_per_supervisor": 1.5},
            {"supervisor_hourly_cost": -1}, {"supervisor_hourly_cost": float("inf")},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                CasinoParameters(**kwargs)
