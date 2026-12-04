import unittest

from backend.simulation.environment import CasinoEnvironment, CasinoParameters


class MachineGroupTests(unittest.TestCase):
    def test_closed_group_finishes_sessions_while_another_group_admits(self):
        parameters = CasinoParameters(
            machines_per_group=1, machine_session_minutes=25, table_customer_share=0
        )
        env = CasinoEnvironment(slot_duration_minutes=10, parameters=parameters, seed=7)
        staff = {"slot_attendant": 1, "security": 1}

        first = env.step(1, staff, 0, [9], use_actual_arrivals=True)
        self.assertEqual(first["open_machine_group_ids"], (9,))
        self.assertEqual(first["machine_players"], 1)

        switched = env.step(1, staff, 0, [4], use_actual_arrivals=True)
        self.assertEqual(switched["open_machine_group_ids"], (4,))
        self.assertEqual(switched["closing_machine_group_ids"], (9,))
        self.assertEqual(switched["served_customers"], 1)
        self.assertEqual(switched["machine_players"], 2)
        self.assertAlmostEqual(switched["operating_cost"], 2.0)
        self.assertEqual(env.get_state(0)["closing_machine_group_ids"], (9,))

        closed = env.step(0, staff, 0, [])
        self.assertEqual(closed["open_machine_group_ids"], ())
        self.assertEqual(closed["closing_machine_group_ids"], (4,))
        for _ in range(2):
            closed = env.step(0, staff, 0, [])
        self.assertEqual(closed["closing_machine_group_ids"], ())
        self.assertEqual(closed["machine_players"], 0)

    def test_staffing_limits_open_ids_in_request_order(self):
        parameters = CasinoParameters(groups_per_attendant=2)
        env = CasinoEnvironment(parameters=parameters)
        staff = {"slot_attendant": 1, "security": 1}
        result = env.step(0, staff, 0, [8, 3, 5])
        self.assertEqual(result["open_machine_groups"], 2)
        self.assertEqual(result["open_machine_group_ids"], (8, 3))

        env.reset()
        self.assertEqual(env.get_state(0)["open_machine_group_ids"], ())
        self.assertEqual(env.step(0, staff, 0, 3)["open_machine_group_ids"], (1, 2))

    def test_invalid_ids_do_not_advance_the_simulation(self):
        env = CasinoEnvironment()
        before = env.get_state(0)
        for group_ids in ([2, 2], [0], [-1], [True], [2.5], "12"):
            with self.subTest(group_ids=group_ids), self.assertRaises(ValueError):
                env.step(0, {}, 0, group_ids)
        self.assertEqual(env.get_state(0), before)
