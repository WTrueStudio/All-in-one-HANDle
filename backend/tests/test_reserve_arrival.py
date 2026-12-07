import unittest

from backend.algorithms.backtracking import assign_staff_blocks
from backend.simulation.environment import CasinoEnvironment, CasinoParameters


class ReserveArrivalTests(unittest.TestCase):
    def test_planned_reserve_opens_a_second_table_after_arrival(self):
        workers = [
            {"id": worker_id, "roles": [role], "available": ("18:00", "22:00")}
            for worker_id, role in (
                ("luis", "dealer"), ("marta", "dealer"), ("ana", "security"),
                ("eva", "supervisor"),
            )
        ]
        block = {
            "id": "evening",
            "start": "18:00",
            "end": "22:00",
            "staff_by_role": {"dealer": 1, "security": 1, "supervisor": 1},
            "reserve_by_role": {"dealer": 1},
        }
        plan = assign_staff_blocks(workers, [block])
        self.assertIsNotNone(plan)
        assignment = plan["evening"]
        service = assignment["staff_by_role"]
        reserve = assignment["reserve_by_role"]
        self.assertEqual(len(service["dealer"]), 1)
        self.assertEqual(len(reserve["dealer"]), 1)
        self.assertCountEqual(service["dealer"] + reserve["dealer"], ["luis", "marta"])

        staff_counts = {role: len(people) for role, people in service.items()}
        reserve_counts = {role: len(people) for role, people in reserve.items()}
        env = CasinoEnvironment()
        env.reset(start_slot=18)
        initial = env.step(0, staff_counts, 2, 0, reserve_by_role=reserve_counts)
        self.assertEqual(initial["open_tables"], 1)
        self.assertEqual(initial["staff_on_call"], 1)

        requested = {**staff_counts, "dealer": 2}
        result = env.step(0, requested, 2, 0)
        self.assertEqual(result["reserve_activated"], 1)
        self.assertEqual(result["open_tables"], 2)
        self.assertEqual(result["staff_on_call"], 0)
        # One table runs for the full hour and the second opens after 30 minutes.
        self.assertAlmostEqual(result["operating_cost"], 1.5 * env.parameters.table_hourly_cost)

    def test_default_delay_opens_a_table_mid_slot_and_pays_from_callout(self):
        env = CasinoEnvironment(parameters=CasinoParameters(table_customer_share=1), seed=7)
        staff = {"security": 1, "supervisor": 1}
        initial = env.step(0, staff, 1, 0, reserve_by_role={"dealer": 1})
        self.assertEqual(initial["open_tables"], 0)
        self.assertAlmostEqual(initial["reserve_cost"], 5.75)

        result = env.step(1, {**staff, "dealer": 1}, 1, 0, use_actual_arrivals=True)
        self.assertEqual(result["reserve_activated"], 1)
        self.assertEqual(result["open_tables"], 1)
        self.assertEqual(result["served_customers"], 1)
        self.assertGreater(result["average_wait_minutes"], 0)
        self.assertAlmostEqual(result["operating_cost"], 2.0)
        self.assertAlmostEqual(result["reserve_cost"], 0.0)
        self.assertAlmostEqual(result["callout_cost"], 20.0)
        self.assertAlmostEqual(result["labor_cost"], 25.0 + 42.0 + 23.0 + 20.0)

    def test_zero_delay_makes_the_table_available_for_the_entire_slot(self):
        parameters = CasinoParameters(reserve_arrival_minutes=0, table_customer_share=1)
        env = CasinoEnvironment(parameters=parameters, seed=7)
        staff = {"security": 1, "supervisor": 1}
        env.step(0, staff, 1, 0, reserve_by_role={"dealer": 1})

        result = env.step(1, {**staff, "dealer": 1}, 1, 0, use_actual_arrivals=True)
        self.assertEqual(result["reserve_activated"], 1)
        self.assertEqual(result["served_customers"], 1)
        self.assertEqual(result["average_wait_minutes"], 0)
        self.assertAlmostEqual(result["operating_cost"], 4.0)
        self.assertAlmostEqual(result["labor_cost"], 25.0 + 42.0 + 23.0 + 20.0)

    def test_pending_staff_is_paid_without_calling_again_across_slots(self):
        parameters = CasinoParameters(staff_shift_slots=5, groups_per_attendant=1)
        env = CasinoEnvironment(slot_duration_minutes=10, parameters=parameters)
        env.step(0, {"security": 1}, 0, [8, 3], reserve_by_role={"slot_attendant": 2})
        requested = {"security": 1, "slot_attendant": 1}
        callout = env.step(0, requested, 0, [8, 3])
        self.assertEqual(callout["reserve_activated"], 1)
        self.assertEqual(callout["open_machine_group_ids"], ())
        self.assertEqual(callout["staff_on_duty"], 1)

        for _ in range(2):
            pending = env.step(0, requested, 0, [8, 3])
            self.assertEqual(pending["staff_on_call"], 1)
            self.assertEqual(pending["reserve_activated"], 0)
            self.assertEqual(pending["open_machine_group_ids"], ())
            self.assertAlmostEqual(pending["reserve_cost"], 1.0)
            self.assertAlmostEqual(pending["labor_cost"], (25.0 + 24.0) / 6 + 1.0)

        self.assertEqual(env.get_state(0)["slot_attendant_on_duty"], 0)
        arrived = env.step(0, requested, 0, [8, 3])
        self.assertEqual(arrived["reserve_activated"], 0)
        self.assertEqual(arrived["open_machine_group_ids"], (8,))
        self.assertEqual(env.get_state(0)["slot_attendant_on_duty"], 1)

    def test_pending_staff_does_not_carry_over_to_the_next_shift(self):
        for delay in (10, 30):
            with self.subTest(delay=delay):
                parameters = CasinoParameters(staff_shift_slots=2, reserve_arrival_minutes=delay)
                env = CasinoEnvironment(slot_duration_minutes=10, parameters=parameters)
                staff = {"security": 1, "supervisor": 1}
                env.step(0, staff, 1, 0, reserve_by_role={"dealer": 1})
                called = env.step(0, {**staff, "dealer": 1}, 1, 0)
                self.assertEqual(called["open_tables"], 0)
                self.assertAlmostEqual(called["labor_cost"], (25.0 + 42.0 + 23.0) / 6 + 20.0)

                for _ in range(3):
                    result = env.step(0, staff, 1, 0)
                    self.assertEqual(result["open_tables"], 0)
                    self.assertAlmostEqual(result["labor_cost"], (25.0 + 42.0) / 6)

    def test_reserve_arrival_delay_must_be_a_non_negative_integer(self):
        for delay in (-1, 1.5, True):
            with self.subTest(delay=delay), self.assertRaises(ValueError):
                CasinoParameters(reserve_arrival_minutes=delay)
