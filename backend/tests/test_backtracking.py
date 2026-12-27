import unittest
from collections import Counter
from unittest.mock import patch

from backend.algorithms.scheduler import assign_shifts, assign_staff_blocks


def _worker(worker_id, start, end, *, role="dealer", max_hours=8):
    return {
        "id": worker_id,
        "roles": [role],
        "available": (start, end),
        "max_hours": max_hours,
        "min_rest_hours": 11,
    }


def _shift(shift_id, start, end):
    return {"id": shift_id, "role": "dealer", "start": start, "end": end}


def _block(block_id, start, end, *, duty="staff_by_role"):
    return {"id": block_id, "start": start, "end": end, duty: {"dealer": 1}}


class BacktrackingTests(unittest.TestCase):
    def test_same_day_blocks_can_be_consecutive_or_split(self):
        workers = [_worker("ana", "06:00", "22:00")]
        first = _shift("first", "10:00", "14:00")
        for start, end in (("14:00", "18:00"), ("18:00", "22:00")):
            with self.subTest(start=start):
                second = _shift("second", start, end)
                self.assertEqual(assign_shifts(workers, [first, second]), {
                    "first": "ana", "second": "ana",
                })

    def test_same_day_blocks_cannot_overlap_or_exceed_the_hour_limit(self):
        workers = [_worker("ana", "06:00", "22:00")]
        first = _shift("first", "10:00", "14:00")
        overlapping = _shift("second", "13:59", "17:59")
        too_long = _shift("second", "14:00", "18:01")
        self.assertIsNone(assign_shifts(workers, [first, overlapping]))
        self.assertIsNone(assign_shifts(workers, [first, too_long]))

    def test_overnight_block_with_times_and_a_committed_assignment(self):
        workers = [_worker("ana", "18:00", "02:00")]
        evening = {"id": "evening", "start": "18:00", "end": "22:00",
                   "staff_by_role": {"dealer": 1}}
        night = {**evening, "id": "night", "start": "22:00", "end": "02:00"}
        committed = assign_staff_blocks(workers, [evening])
        plan = assign_staff_blocks(workers, [evening, night], committed=committed)
        self.assertEqual(plan["evening"], committed["evening"])
        self.assertEqual(plan["night"]["staff_by_role"], {"dealer": ["ana"]})

    def test_night_shift_requires_eleven_hours_before_the_next_jornada(self):
        workers = [_worker("ana", "2026-12-03T22:00", "2026-12-04T18:00")]
        night = _shift("night", "2026-12-03T22:00", "2026-12-04T02:00")
        exact = _shift("next", "2026-12-04T13:00", "2026-12-04T17:00")
        too_early = _shift("next", "2026-12-04T12:59", "2026-12-04T16:59")
        self.assertEqual(assign_shifts(workers, [exact, night]), {"next": "ana", "night": "ana"})
        self.assertIsNone(assign_shifts(workers, [night, too_early]))

    def test_last_block_can_change_who_is_available_on_the_next_day(self):
        workers = []
        for worker_id in ("ana", "luis"):
            workers.append(_worker(worker_id, "2026-12-03T13:00", "2026-12-04T10:00"))
        shifts = [
            _shift("first", "2026-12-03T13:00", "2026-12-03T17:00"),
            _shift("second", "2026-12-03T16:00", "2026-12-03T20:00"),
            _shift("night", "2026-12-03T20:00", "2026-12-04T00:00"),
            _shift("next", "2026-12-04T06:00", "2026-12-04T10:00"),
        ]
        plan = assign_shifts(workers, shifts)
        self.assertEqual(plan["first"], plan["next"])
        self.assertEqual(plan["second"], plan["night"])
        self.assertNotEqual(plan["first"], plan["second"])

    def test_four_blocks_use_all_dealer_hours_and_allow_dealer_reserves(self):
        workers = []
        for role, count in (("dealer", 30), ("slot_attendant", 12), ("security", 8), ("supervisor", 8)):
            for index in range(count):
                workers.append(_worker(f"{role}-{index}", "06:00", "22:00", role=role))

        blocks = []
        for start, end, dealers in (("06:00", "10:00", 15), ("10:00", "14:00", 19),
                                    ("14:00", "18:00", 14), ("18:00", "22:00", 12)):
            blocks.append({
                "id": start, "start": start, "end": end,
                "staff_by_role": {"dealer": dealers}, "reserve_by_role": {"dealer": 1},
            })

        plan = assign_staff_blocks(workers, blocks)
        self.assertIsNotNone(plan)
        dealer_blocks = Counter()
        for block in blocks:
            assignment = plan[block["id"]]
            dealers = assignment["staff_by_role"]["dealer"]
            self.assertEqual(len(set(dealers)), block["staff_by_role"]["dealer"])
            reserves = assignment["reserve_by_role"]["dealer"]
            self.assertEqual(len(reserves), 1)
            self.assertNotIn(reserves[0], dealers)
            dealer_blocks.update(dealers)
        self.assertEqual(len(dealer_blocks), 30)
        self.assertEqual(set(dealer_blocks.values()), {2})

        blocks[1]["staff_by_role"]["dealer"] += 1
        with patch("backend.algorithms.backtracking._ShiftSearch.dfs_backtrack") as search:
            self.assertIsNone(assign_staff_blocks(workers, blocks))
            search.assert_not_called()

    def test_reserve_can_be_longer_than_the_workers_hour_limit(self):
        reserve = _block("reserve", "06:00", "14:00", duty="reserve_by_role")
        shift = _block("shift", "14:00", "18:00")
        workers = [_worker("ana", "06:00", "18:00", max_hours=4)]
        plan = assign_staff_blocks(workers, [reserve, shift])
        self.assertEqual(plan["reserve"]["reserve_by_role"], {"dealer": ["ana"]})
        self.assertEqual(plan["shift"]["staff_by_role"], {"dealer": ["ana"]})

        workers[0]["max_hours"] = 0
        self.assertEqual(assign_staff_blocks(workers, [reserve]), {"reserve": plan["reserve"]})
        self.assertIsNone(assign_staff_blocks(workers, [reserve, shift]))

    def test_reserves_do_not_change_rest_between_work_shifts(self):
        workers = [_worker("ana", "2026-12-03T18:00", "2026-12-04T13:00")]
        previous = [
            _block("evening", "2026-12-03T18:00", "2026-12-03T22:00"),
            _block("night", "2026-12-03T22:00", "2026-12-04T02:00", duty="reserve_by_role"),
            _block("morning", "2026-12-04T06:00", "2026-12-04T08:00", duty="reserve_by_role"),
        ]
        exact = _block("next", "2026-12-04T09:00", "2026-12-04T13:00")
        too_early = _block("next", "2026-12-04T08:59", "2026-12-04T12:59")
        self.assertIsNotNone(assign_staff_blocks(workers, [*previous, exact]))
        self.assertIsNone(assign_staff_blocks(workers, [*previous, too_early]))

    def test_committed_reserve_blocks_overlapping_work_and_reserves(self):
        workers = [_worker("ana", "10:00", "18:00", max_hours=4)]
        reserve = _block("reserve", "10:00", "14:00", duty="reserve_by_role")
        committed = assign_staff_blocks(workers, [reserve])
        for duty in ("staff_by_role", "reserve_by_role"):
            with self.subTest(duty=duty):
                overlapping = _block("overlap", "13:59", "17:59", duty=duty)
                self.assertIsNone(assign_staff_blocks(workers, [reserve, overlapping], committed=committed))

        shift = _block("shift", "14:00", "18:00")
        plan = assign_staff_blocks(workers, [reserve, shift], committed=committed)
        self.assertEqual(plan["reserve"], committed["reserve"])
        self.assertEqual(plan["shift"]["staff_by_role"], {"dealer": ["ana"]})

    def test_reserve_selection_preserves_the_rest_due_from_previous_work(self):
        workers = []
        for worker_id in ("ana", "luis"):
            workers.append(_worker(worker_id, "2026-12-03T13:00", "2026-12-04T11:00"))
        blocks = [
            _block("early", "2026-12-03T13:00", "2026-12-03T17:00"),
            _block("late", "2026-12-03T16:00", "2026-12-03T20:00"),
            _block("reserve", "2026-12-04T06:00", "2026-12-04T10:00", duty="reserve_by_role"),
            _block("next", "2026-12-04T06:30", "2026-12-04T10:30"),
        ]
        plan = assign_staff_blocks(workers, blocks)
        self.assertEqual(plan["next"]["staff_by_role"], plan["early"]["staff_by_role"])
        self.assertEqual(plan["reserve"]["reserve_by_role"], plan["late"]["staff_by_role"])

    def test_return_reason_preserves_solutions_and_supports_empty_plans(self):
        workers = [_worker("ana", "06:00", "22:00")]
        for assign, requests in (
            (assign_shifts, [_shift("first", "10:00", "14:00")]),
            (assign_staff_blocks, [_block("first", "10:00", "14:00")]),
        ):
            with self.subTest(assign=assign.__name__):
                plan = assign(workers, requests)
                self.assertIsNotNone(plan)
                self.assertEqual(assign(workers, requests, return_reason=True), (plan, None))
                self.assertEqual(assign(workers, [], return_reason=True), ({}, None))

    def test_reason_reports_the_role_and_missing_workers_for_a_block(self):
        workers = [_worker("ana", "06:00", "22:00")]
        block = _block("first", "10:00", "14:00")
        block["staff_by_role"]["dealer"] = 3
        self.assertIsNone(assign_staff_blocks(workers, [block]))
        with patch("backend.algorithms.backtracking._ShiftSearch.dfs_backtrack") as search:
            plan, reason = assign_staff_blocks(workers, [block], return_reason=True)
            search.assert_not_called()
        self.assertIsNone(plan)
        self.assertIn("10:00â€“14:00", reason)
        self.assertIn("2 de 3 puestos de servicio", reason)
        self.assertIn("'dealer'", reason)

    def test_reason_reports_competition_for_simultaneous_assignments(self):
        workers = [_worker("ana", "06:00", "22:00")]
        block = _block("first", "10:00", "14:00")
        block["reserve_by_role"] = {"dealer": 1}
        plan, reason = assign_staff_blocks(workers, [block], return_reason=True)
        self.assertIsNone(plan)
        self.assertIn("10:00", reason)
        self.assertIn("2 puestos simultÃ¡neos", reason)
        self.assertIn("como mÃ¡ximo 1", reason)

    def test_reason_reports_insufficient_hours_for_one_role(self):
        workers = [_worker("ana", "06:00", "22:00", max_hours=4),
                   _worker("luis", "06:00", "22:00", role="security")]
        shifts = [_shift("first", "10:00", "14:00"), _shift("second", "14:00", "18:00")]
        self.assertIsNone(assign_shifts(workers, shifts))
        plan, reason = assign_shifts(workers, shifts, return_reason=True)
        self.assertIsNone(plan)
        self.assertIn("El rol 'dealer' necesita 8 h", reason)
        self.assertIn("4 h", reason)

    def test_reason_reports_insufficient_hours_shared_between_roles(self):
        worker = _worker("ana", "06:00", "22:00")
        worker["roles"].append("security")
        shifts = [
            _shift("first", "06:00", "10:00"),
            _shift("second", "10:00", "14:00"),
            {**_shift("third", "14:00", "18:00"), "role": "security"},
        ]
        plan, reason = assign_shifts([worker], shifts, return_reason=True)
        self.assertIsNone(plan)
        self.assertIn("El plan necesita 12 h", reason)
        self.assertIn("la plantilla dispone de 8 h", reason)

    def test_reason_identifies_a_dead_end_from_the_search(self):
        workers = [_worker("ana", "2026-12-03T22:00", "2026-12-04T18:00")]
        night = _shift("night", "2026-12-03T22:00", "2026-12-04T02:00")
        too_early = _shift("next", "2026-12-04T12:59", "2026-12-04T16:59")
        plan, reason = assign_shifts(workers, [night, too_early], return_reason=True)
        self.assertIsNone(plan)
        self.assertIn("rama", reason)
        self.assertIn("2026-12-04 12:59", reason)
        self.assertIn("1 por descanso mÃ­nimo", reason)

    def test_search_retries_the_first_group_after_a_later_group_fails(self):
        ana = _worker("ana", "10:00", "18:00", max_hours=4)
        ana["roles"].append("security")
        luis = _worker("luis", "10:00", "18:00", max_hours=4)
        table = _shift("table", "10:00", "14:00")
        door = {**_shift("door", "14:00", "18:00"), "role": "security"}

        first_choice = {**table, "worker_id": "ana"}
        self.assertIsNone(assign_shifts([ana, luis], [first_choice, door]))
        self.assertEqual(assign_shifts([ana, luis], [table, door]), {"table": "luis", "door": "ana"})

    def test_search_exhausts_both_crews_after_initial_coverage_passes(self):
        ana = _worker("ana", "10:00", "16:00")
        ana["roles"].append("security")
        luis = _worker("luis", "10:00", "16:00")
        luis["roles"].append("supervisor")
        shifts = [
            _shift("table", "10:00", "14:00"),
            {**_shift("door", "11:00", "15:00"), "role": "security"},
            {**_shift("floor", "12:00", "16:00"), "role": "supervisor"},
        ]

        plan, reason = assign_shifts([ana, luis], shifts, return_reason=True)
        self.assertIsNone(plan)
        self.assertIn("rama", reason)
        self.assertIn("12:00â€“16:00", reason)
        self.assertIn("solapamiento", reason)
