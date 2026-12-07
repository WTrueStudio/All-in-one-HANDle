import unittest

from backend.simulation.environment import CasinoEnvironment, CasinoParameters


class StaffLimitTests(unittest.TestCase):
    def test_staff_and_reserves_fit_exactly_at_the_default_limits(self):
        env = CasinoEnvironment()
        staff = {"dealer": 29, "slot_attendant": 11, "security": 7, "supervisor": 7}
        reserves = {"dealer": 1, "slot_attendant": 1, "security": 1, "supervisor": 1}

        result = env.step(0, staff, 0, 0, reserve_by_role=reserves)

        self.assertEqual(result["staff_trimmed_by_role"], {})
        self.assertEqual(result["staff_on_duty"], 54)
        self.assertEqual(result["staff_on_call"], 4)

    def test_shift_limits_keep_service_first_and_report_trims_by_role(self):
        parameters = CasinoParameters(max_staff_by_role={"dealer": 2, "slot_attendant": 1})
        env = CasinoEnvironment(parameters=parameters)
        staff = {"dealer": 3, "security": 1, "supervisor": 1}
        reserves = {"dealer": 2, "slot_attendant": 3}

        result = env.step(0, staff, 3, 0, reserve_by_role=reserves)
        state = env.get_state(0)

        self.assertEqual(result["staff_trimmed_by_role"], {"dealer": 3, "slot_attendant": 2})
        self.assertEqual(result["open_tables"], 2)
        self.assertEqual(state["dealer_on_duty"], 2)
        self.assertEqual(state["dealer_on_call"], 0)
        self.assertEqual(state["slot_attendant_on_call"], 1)
        self.assertAlmostEqual(result["labor_cost"], 2 * 23.0 + 25.0 + 42.0 + 24.0 * 0.25)

    def test_mid_shift_limit_caps_callouts_and_uses_the_booked_reserve(self):
        parameters = CasinoParameters(max_staff_by_role={"dealer": 2}, reserve_arrival_minutes=0)
        env = CasinoEnvironment(parameters=parameters)
        staff = {"dealer": 1, "security": 1, "supervisor": 1}
        initial = env.step(0, staff, 2, 0, reserve_by_role={"dealer": 3})
        self.assertEqual(initial["staff_trimmed_by_role"], {"dealer": 2})

        result = env.step(0, {**staff, "dealer": 5}, 5, 0, reserve_by_role={"dealer": 8})

        self.assertEqual(result["staff_trimmed_by_role"], {"dealer": 3})
        self.assertEqual(result["reserve_activated"], 1)
        self.assertEqual(result["staff_on_call"], 0)
        self.assertEqual(result["open_tables"], 2)

    def test_zero_limit_and_unspecified_custom_roles(self):
        env = CasinoEnvironment(parameters=CasinoParameters(max_staff_by_role={"dealer": 0}))
        staff = {"dealer": 1, "security": 1, "bartender": 2, "supervisor": 1}
        result = env.step(0, staff, 1, 0, reserve_by_role={"dealer": 1})

        self.assertEqual(result["staff_trimmed_by_role"], {"dealer": 2})
        self.assertEqual(result["staff_on_duty"], 4)
        self.assertEqual(result["staff_on_call"], 0)
        self.assertEqual(result["open_tables"], 0)
        self.assertEqual(env.parameters.max_staff_by_role["supervisor"], 8)

    def test_staff_limits_must_be_non_negative_integers(self):
        for limits in ({"dealer": -1}, {"dealer": 1.5}, {"dealer": True}, [2]):
            with self.subTest(limits=limits), self.assertRaises(ValueError):
                CasinoParameters(max_staff_by_role=limits)
