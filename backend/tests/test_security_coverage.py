import unittest

from backend.simulation.environment import CasinoEnvironment, CasinoParameters


class SecurityCoverageTests(unittest.TestCase):
    def test_tables_and_groups_share_the_default_ten_unit_limit(self):
        staff = {"dealer": 6, "slot_attendant": 1, "security": 1, "supervisor": 1}
        group_ids = [9, 4, 8, 2, 7]
        env = CasinoEnvironment()

        exact = env.step(0, staff, 6, group_ids[:4])
        self.assertEqual(exact["open_tables"], 6)
        self.assertEqual(exact["open_machine_group_ids"], (9, 4, 8, 2))

        extra = env.step(0, staff, 6, group_ids)
        self.assertEqual(extra["open_tables"], 6)
        self.assertEqual(extra["open_machine_group_ids"], (9, 4, 8, 2))

        env.reset()
        covered = env.step(0, {**staff, "security": 2}, 6, group_ids)
        self.assertEqual(covered["open_tables"], 6)
        self.assertEqual(covered["open_machine_group_ids"], tuple(group_ids))

    def test_custom_security_ratio_uses_the_staffed_table_count(self):
        parameters = CasinoParameters(units_per_security_guard=3)
        group_ids = [9, 4, 8]
        for dealers, expected_ids in ((1, (9, 4)), (3, ())):
            with self.subTest(dealers=dealers):
                env = CasinoEnvironment(parameters=parameters)
                staff = {"dealer": dealers, "slot_attendant": 1, "security": 1, "supervisor": 1}
                result = env.step(0, staff, 3, group_ids)
                self.assertEqual(result["open_tables"], dealers)
                self.assertEqual(result["open_machine_group_ids"], expected_ids)

    def test_open_units_require_a_guard_and_respect_a_higher_minimum(self):
        for minimum, guards in ((1, 0), (0, 0), (2, 1)):
            with self.subTest(minimum=minimum, guards=guards):
                parameters = CasinoParameters(minimum_security_staff=minimum)
                env = CasinoEnvironment(parameters=parameters)
                staff = {"dealer": 1, "slot_attendant": 1, "security": guards, "supervisor": 1}
                result = env.step(0, staff, 1, 1)
                self.assertEqual(result["open_tables"], 0)
                self.assertEqual(result["open_machine_groups"], 0)

    def test_reserve_guard_increases_unit_coverage_when_they_arrive(self):
        parameters = CasinoParameters(units_per_security_guard=2)
        env = CasinoEnvironment(parameters=parameters)
        staff = {"dealer": 1, "slot_attendant": 1, "security": 1, "supervisor": 1}
        initial = env.step(0, staff, 1, [4, 2, 8], reserve_by_role={"security": 1})
        self.assertEqual(initial["open_machine_group_ids"], (4,))

        reinforced = env.step(0, {**staff, "security": 2}, 1, [4, 2, 8])
        self.assertEqual(reinforced["reserve_activated"], 1)
        self.assertEqual(reinforced["open_machine_group_ids"], (4, 2, 8))
        self.assertAlmostEqual(reinforced["operating_cost"], 4.0 + 1 * 6.0 / 2 + 3 * 6.0 / 2)

    def test_security_cost_covers_occupied_groups_while_they_close(self):
        parameters = CasinoParameters(
            units_per_security_guard=1, staff_shift_slots=1, machine_session_minutes=130,
            table_customer_share=0,
        )
        env = CasinoEnvironment(parameters=parameters, seed=7)
        staff = {"dealer": 1, "slot_attendant": 1, "security": 2, "supervisor": 1}
        env.step(1, staff, 1, [4], use_actual_arrivals=True)

        result = env.step(0, {**staff, "security": 1}, 1, [4])
        self.assertEqual(result["open_tables"], 1)
        self.assertEqual(result["open_machine_group_ids"], ())
        self.assertEqual(result["closing_machine_group_ids"], (4,))
        self.assertEqual(result["machine_players"], 1)
        self.assertAlmostEqual(result["labor_cost"], 23.0 + 24.0 + 2 * 25.0 + 42.0)

    def test_units_per_guard_must_be_a_positive_integer(self):
        for units in (0, -1, 1.5, True):
            with self.subTest(units=units), self.assertRaises(ValueError):
                CasinoParameters(units_per_security_guard=units)
