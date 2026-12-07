import unittest
from collections import Counter

from backend.algorithms.backtracking import assign_staff_blocks
from backend.simulation.environment import CasinoEnvironment, CasinoParameters


class DailyStaffHoursTests(unittest.TestCase):
    def test_full_dealer_roster_is_trimmed_from_the_third_shift(self):
        env = CasinoEnvironment()
        env.reset(start_slot=6)

        for shift in range(5):
            with self.subTest(shift=shift):
                result = env.step(0, {"dealer": 30}, 0, 0)
                self.assertEqual(result["staff_on_duty"], 30 if shift < 2 else 0)
                self.assertEqual(result["staff_trimmed_by_role"], {})
                self.assertEqual(
                    result["staff_trimmed_by_daily_hours"], {} if shift < 2 else {"dealer": 30}
                )
                self.assertEqual(env.get_state(0)["dealer_hours_left"], 120 if shift == 0 else 0)
                for _ in range(3):
                    env.step(0, {}, 0, 0)

    def test_new_operating_day_and_reset_replenish_the_budget(self):
        env = CasinoEnvironment()
        env.reset(start_slot=18)
        for slot in range(18, 30):
            result = env.step(0, {"dealer": 30} if slot < 26 else {}, 0, 0)
            self.assertEqual(result["staff_trimmed_by_daily_hours"], {})
            if slot in (22, 23, 24, 25, 28):
                self.assertEqual(env.get_state(0)["dealer_hours_left"], 0)

        self.assertEqual(env.get_state(0)["dealer_hours_left"], 240)
        self.assertEqual(env.step(0, {"dealer": 30}, 0, 0)["staff_on_duty"], 30)
        self.assertEqual(env.get_state(0)["dealer_hours_left"], 120)
        env.reset(start_slot=30)
        self.assertEqual(env.get_state(0)["dealer_hours_left"], 240)

    def test_waiting_reserve_is_free_and_activation_uses_remaining_shift(self):
        env = CasinoEnvironment(parameters=CasinoParameters(
            max_daily_hours_per_worker=3.25, max_staff_by_role={"dealer": 2},
        ))
        env.reset(start_slot=6)
        env.step(0, {"dealer": 1}, 0, 0, reserve_by_role={"dealer": 1})
        self.assertEqual(env.get_state(0)["dealer_hours_left"], 2.5)

        too_early = env.step(0, {"dealer": 2}, 0, 0)
        self.assertEqual(too_early["staff_trimmed_by_daily_hours"], {"dealer": 1})
        self.assertEqual(too_early["reserve_activated"], 0)
        self.assertEqual(too_early["staff_on_call"], 1)
        self.assertEqual(env.get_state(0)["dealer_hours_left"], 2.5)

        called = env.step(0, {"dealer": 2}, 0, 0)
        self.assertEqual(called["staff_trimmed_by_daily_hours"], {})
        self.assertEqual(called["reserve_activated"], 1)
        self.assertEqual(env.get_state(0)["dealer_hours_left"], 0.5)
        repeated = env.step(0, {"dealer": 2}, 0, 0)
        self.assertEqual(repeated["reserve_activated"], 0)
        self.assertEqual(env.get_state(0)["dealer_hours_left"], 0.5)

    def test_scheduled_absence_uses_budget_even_when_service_is_unavailable(self):
        env = CasinoEnvironment(parameters=CasinoParameters(
            incidents_enabled=True, absence_probability=1,
        ))
        result = env.step(0, {"dealer": 1}, 0, 0)
        self.assertEqual(result["absences_by_role"], {"dealer": 1})
        self.assertEqual(result["staff_on_duty"], 0)
        self.assertEqual(env.get_state(0)["dealer_hours_left"], 236)

    def test_disabled_daily_budget_keeps_the_shift_limit(self):
        env = CasinoEnvironment(parameters=CasinoParameters(max_daily_hours_per_worker=None))
        env.reset(start_slot=6)
        for _ in range(20):
            result = env.step(0, {"dealer": 31}, 0, 0)
            self.assertEqual(result["staff_on_duty"], 30)
            self.assertEqual(result["staff_trimmed_by_role"], {"dealer": 1})
            self.assertEqual(result["staff_trimmed_by_daily_hours"], {})
        self.assertIsNone(env.get_state(0)["dealer_hours_left"])

    def test_exact_daily_limits_are_assignable_with_58_employees(self):
        roster = {"dealer": 30, "slot_attendant": 12, "security": 8, "supervisor": 8}
        workers = [
            {"id": f"{role}-{index}", "roles": [role], "max_hours": 8, "available": ("06:00", "02:00")}
            for role, count in roster.items()
            for index in range(count)
        ]
        env = CasinoEnvironment()
        env.reset(start_slot=6)
        blocks = []
        for start, machines, security in zip(range(6, 26, 4), (4, 4, 4, 6, 6), (3, 3, 3, 3, 4)):
            requested = {"dealer": 12, "slot_attendant": machines, "security": security, "supervisor": security}
            result = env.step(0, requested, 0, 0)
            self.assertEqual(result["staff_trimmed_by_role"], {})
            self.assertEqual(result["staff_trimmed_by_daily_hours"], {})
            state = env.get_state(0)
            blocks.append({
                "id": start,
                "start": f"{start:02}:00",
                "end": f"{(start + 4) % 24:02}:00",
                "staff_by_role": {role: state[f"{role}_on_duty"] for role in roster},
            })
            for _ in range(3):
                env.step(0, {}, 0, 0)

        for role in roster:
            self.assertEqual(env.get_state(0)[f"{role}_hours_left"], 0)
        plan = assign_staff_blocks(workers, blocks)
        self.assertIsNotNone(plan)
        assignments = Counter()
        for block in blocks:
            scheduled = plan[block["id"]]["staff_by_role"]
            self.assertEqual({role: len(crew) for role, crew in scheduled.items()}, block["staff_by_role"])
            for crew in scheduled.values():
                assignments.update(crew)
        self.assertEqual(assignments, {worker["id"]: 2 for worker in workers})
