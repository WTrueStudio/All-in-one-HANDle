"""Casino simulation environment for training and evaluating the agent.

The caller supplies a demand forecast and a decision for each time slot.
The environment samples demand and gaming revenue, then advances between
events to measure queues and occupancy within the slot.
"""

from collections import deque
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import timedelta
from math import inf, isfinite
from numbers import Integral, Real
from random import Random
from typing import NamedTuple


_SCENARIOS = {
    # Multipliers for expected arrivals and expected gaming revenue.
    "low": (0.75, 0.75),
    "normal": (1.0, 1.0),
    "high": (1.25, 1.25),
}
_OPERATING_ROLES = ("dealer", "slot_attendant", "security", "supervisor")
_DEFAULT_MAX_STAFF_BY_ROLE = {
    "dealer": 30,
    "slot_attendant": 12,
    "security": 8,
    "supervisor": 8,
}
_MINUTES_PER_DAY = 24 * 60
_OPENING_MINUTE = 6 * 60
_OPEN_MINUTES = _MINUTES_PER_DAY + 2 * 60 - _OPENING_MINUTE
_HOUR = timedelta(hours=1)


def _operating_day(minute: int) -> int:
    return (minute - _OPENING_MINUTE) // _MINUTES_PER_DAY


def _validate_count(name: str, value: int, minimum: int = 0) -> None:
    if isinstance(value, bool) or not isinstance(value, Integral) or value < minimum:
        raise ValueError(f"{name} must be an integer greater than or equal to {minimum}")


def _units_needed(items: int, items_per_unit: int) -> int:
    """Count the units needed, including a partially used unit."""
    full_units, remainder = divmod(items, items_per_unit)
    return full_units + int(remainder > 0)


@dataclass(frozen=True)
class CasinoParameters:
    """Configurable operating assumptions. All monetary values are in USD.

    The revenue rates use Nevada gaming win per unit for the twelve months
    ending August 2026, adjusted for assumed occupancy of 35% across six
    table seats and 40% across slot machines.
    Payroll is estimated from U.S. BLS wage data plus employer costs.
    Session lengths, the demand split and unit operating costs are assumptions.

    See backend/dataset/fuentes_environment/README.md for
    the references, calculations and modeling assumptions.
    """

    seats_per_table: int = 6
    machines_per_group: int = 10
    groups_per_attendant: int = 5
    minimum_security_staff: int = 1

    table_session_minutes: int = 45
    machine_session_minutes: int = 30
    table_customer_share: float = 0.25

    table_revenue_per_player_hour: float = 35.0
    machine_revenue_per_player_hour: float = 25.0
    revenue_multiplier: float = 1.0
    revenue_variation: float = 0.20

    dealer_hourly_cost: float = 23.0
    slot_attendant_hourly_cost: float = 24.0
    security_hourly_cost: float = 25.0
    other_staff_hourly_cost: float = 25.0
    table_hourly_cost: float = 4.0
    machine_group_hourly_cost: float = 6.0
    staff_shift_slots: int = 4
    reserve_pay_fraction: float = 0.25
    reserve_callout_cost: float = 20.0
    reserve_arrival_minutes: int = 30
    max_staff_by_role: Mapping[str, int] = field(default_factory=dict, hash=False)
    max_tables: int = 20
    max_machine_groups: int = 25
    incidents_enabled: bool = False
    absence_probability: float = 0.02
    demand_spike_probability: float = 0.10
    demand_spike_multiplier: float = 1.5
    demand_spike_duration_minutes: int = 180
    tables_per_supervisor: int | None = 8
    supervisor_hourly_cost: float = 42.0
    units_per_security_guard: int = 10
    max_daily_hours_per_worker: float | None = 8

    def __post_init__(self) -> None:
        for name in (
            "seats_per_table",
            "machines_per_group",
            "groups_per_attendant",
            "table_session_minutes",
            "machine_session_minutes",
            "staff_shift_slots",
            "units_per_security_guard",
        ):
            _validate_count(name, getattr(self, name), minimum=1)
        if self.tables_per_supervisor is not None:
            _validate_count("tables_per_supervisor", self.tables_per_supervisor, minimum=1)
        _validate_count("minimum_security_staff", self.minimum_security_staff)
        _validate_count("reserve_arrival_minutes", self.reserve_arrival_minutes)
        _validate_count("max_tables", self.max_tables)
        _validate_count("max_machine_groups", self.max_machine_groups)
        if not isinstance(self.incidents_enabled, bool):
            raise ValueError("incidents_enabled must be a boolean")
        _validate_count("demand_spike_duration_minutes", self.demand_spike_duration_minutes, minimum=1)
        if self.demand_spike_duration_minutes > _OPEN_MINUTES:
            raise ValueError("demand_spike_duration_minutes must fit within the operating hours")
        if not isinstance(self.max_staff_by_role, Mapping):
            raise ValueError("max_staff_by_role must be a mapping of roles to staff counts")
        staff_limits = _DEFAULT_MAX_STAFF_BY_ROLE.copy()
        for role, limit in self.max_staff_by_role.items():
            _validate_count(f"max_staff_by_role[{role!r}]", limit)
            staff_limits[role] = int(limit)
        object.__setattr__(self, "max_staff_by_role", staff_limits)

        for name in (
            "table_customer_share",
            "table_revenue_per_player_hour",
            "machine_revenue_per_player_hour",
            "revenue_multiplier",
            "revenue_variation",
            "dealer_hourly_cost",
            "slot_attendant_hourly_cost",
            "security_hourly_cost",
            "supervisor_hourly_cost",
            "other_staff_hourly_cost",
            "table_hourly_cost",
            "machine_group_hourly_cost",
            "reserve_pay_fraction",
            "reserve_callout_cost",
            "absence_probability",
            "demand_spike_probability",
            "demand_spike_multiplier",
            "max_daily_hours_per_worker",
        ):
            value = getattr(self, name)
            if name == "max_daily_hours_per_worker" and value is None:
                continue
            if (
                isinstance(value, bool)
                or not isinstance(value, Real)
                or not isfinite(value)
                or value < 0
            ):
                raise ValueError(f"{name} must be a finite, non-negative number")
        for name in (
            "table_customer_share", "revenue_variation", "reserve_pay_fraction",
            "absence_probability", "demand_spike_probability",
        ):
            if getattr(self, name) > 1:
                raise ValueError(f"{name} must be between 0 and 1")
        if self.demand_spike_multiplier < 1:
            raise ValueError("demand_spike_multiplier must be at least 1")


class _QueueUpdate(NamedTuple):
    served: int
    abandoned: int
    completed_wait_minutes: float


class _GamingArea:
    """Track FIFO arrivals and active sessions for one type of game."""

    def __init__(self, session_minutes: int) -> None:
        self.session_minutes = session_minutes
        self.queue: deque[float] = deque()  # Customer arrival times.
        self.sessions: deque[float] = deque()  # Session end times.

    def release_finished(self, minute: float) -> None:
        """Release seats whose sessions have ended by this minute."""
        while self.sessions and self.sessions[0] <= minute:
            self.sessions.popleft()

    def expire_waits(self, minute: float, max_wait_minutes: int) -> int:
        """Remove customers whose wait limit has passed."""
        abandoned = 0
        while self.queue and self.queue[0] + max_wait_minutes <= minute:
            self.queue.popleft()
            abandoned += 1
        return abandoned

    def process_events(
        self,
        minute: float,
        arrivals: deque[float],
        capacity: int,
        max_wait_minutes: int,
    ) -> _QueueUpdate:
        """Release seats, handle arrivals and admit the oldest waiting customers."""
        self.release_finished(minute)
        abandoned = self.expire_waits(minute, max_wait_minutes)
        while arrivals and arrivals[0] <= minute:
            self.queue.append(arrivals.popleft())

        served = min(len(self.queue), self._free_seats(capacity))
        completed_wait_minutes = abandoned * max_wait_minutes
        for _ in range(served):
            completed_wait_minutes += minute - self.queue.popleft()
        if served:
            self._start_sessions(minute, served)

        return _QueueUpdate(served, abandoned, completed_wait_minutes)

    def _free_seats(self, capacity: int) -> int:
        return max(0, capacity - len(self.sessions))

    def _start_sessions(self, minute: float, count: int) -> None:
        for _ in range(count):
            self.sessions.append(minute + self.session_minutes)

    def next_event(self, arrivals: deque[float], max_wait_minutes: int) -> float:
        return min(
            arrivals[0] if arrivals else inf,
            self.sessions[0] if self.sessions else inf,
            self.queue[0] + max_wait_minutes if self.queue else inf,
        )


class _MachineArea(_GamingArea):
    """Keep a shared queue and assign each session to a machine group."""

    def __init__(self, session_minutes: int, machines_per_group: int) -> None:
        super().__init__(session_minutes)
        self.machines_per_group = machines_per_group
        self._open_groups: dict[int, None] = {}
        self._group_occupancy: dict[int, int] = {}
        self._session_groups: deque[int] = deque()
        self._use_group_capacity = False

    def set_open_groups(self, group_ids: Sequence[int], *, by_id: bool) -> None:
        self._open_groups = dict.fromkeys(group_ids)
        # A run that has only used counts retains its pooled capacity and costs.
        self._use_group_capacity = self._use_group_capacity or by_id

    @property
    def open_group_ids(self) -> tuple[int, ...]:
        return tuple(self._open_groups)

    @property
    def closing_group_ids(self) -> tuple[int, ...]:
        return tuple(sorted(self._group_occupancy.keys() - self._open_groups.keys()))

    @property
    def running_group_count(self) -> int:
        if self._use_group_capacity:
            closing_groups = self._group_occupancy.keys() - self._open_groups.keys()
            return len(self._open_groups) + len(closing_groups)
        occupied_groups = _units_needed(len(self.sessions), self.machines_per_group)
        return max(len(self._open_groups), occupied_groups)

    def release_finished(self, minute: float) -> None:
        previous_count = len(self.sessions)
        super().release_finished(minute)
        for _ in range(previous_count - len(self.sessions)):
            group_id = self._session_groups.popleft()
            remaining = self._group_occupancy[group_id] - 1
            if remaining:
                self._group_occupancy[group_id] = remaining
            else:
                del self._group_occupancy[group_id]

    def _free_seats(self, capacity: int) -> int:
        if self._use_group_capacity:
            occupied_open_seats = sum(
                self._group_occupancy.get(group_id, 0) for group_id in self._open_groups
            )
            return capacity - occupied_open_seats
        return super()._free_seats(capacity)

    def _start_sessions(self, minute: float, count: int) -> None:
        super()._start_sessions(minute, count)
        for group_id in self._open_groups:
            occupied = self._group_occupancy.get(group_id, 0)
            admitted = min(count, self.machines_per_group - occupied)
            if admitted:
                self._group_occupancy[group_id] = occupied + admitted
                self._session_groups.extend([group_id] * admitted)
                count -= admitted
            if count == 0:
                break


class CasinoEnvironment:
    """Simulate customer service across consecutive casino time slots."""

    def __init__(
        self,
        slot_duration_minutes: int = 60,
        max_wait_minutes: int = 30,
        *,
        parameters: CasinoParameters | None = None,
        scenario: str = "normal",
        seed: int | None = None,
    ) -> None:
        """Configure the casino and optionally seed the simulation."""
        _validate_count("slot_duration_minutes", slot_duration_minutes, minimum=1)
        _validate_count("max_wait_minutes", max_wait_minutes, minimum=1)
        if scenario not in _SCENARIOS:
            raise ValueError(f"Unknown scenario {scenario!r}. Choose low, normal or high.")
        self.slot_duration_minutes = int(slot_duration_minutes)
        self.max_wait_minutes = int(max_wait_minutes)
        self.parameters = parameters if parameters is not None else CasinoParameters()
        self.scenario = scenario
        self._demand_factor, self._revenue_factor = _SCENARIOS[scenario]
        self._random = Random(seed)
        self.reset()

    def reset(self, start_slot: int = 0, *, seed: int | None = None) -> None:
        """Clear the casino and start a staffing shift at the given slot.

        Supply a seed to replay a run. Otherwise the random stream continues.
        """
        _validate_count("start_slot", start_slot)
        if seed is not None:
            self._random.seed(seed)
        self._time_slot = int(start_slot)
        self._open_tables = 0
        self._open_machine_groups = 0
        self._slots_until_staff_change = 0
        self._on_duty: dict[str, int] = {}
        self._on_call: dict[str, int] = {}
        daily_hours = self.parameters.max_daily_hours_per_worker
        self._daily_staff_budget: dict[str, timedelta] = {}
        if daily_hours is not None:
            worker_budget = timedelta(hours=float(daily_hours))
            self._daily_staff_budget = {
                role: limit * worker_budget
                for role, limit in self.parameters.max_staff_by_role.items()
            }
        self._staff_budget_day = _operating_day(self._time_slot * self.slot_duration_minutes)
        self._staff_time_left = self._daily_staff_budget.copy()
        self._incoming_staff: deque[tuple[int, dict[str, int]]] = deque()
        self._absent_staff: dict[str, int] = {}
        self._shift_has_absences = False
        self._spike_day: int | None = None
        self._spike_start: int | None = None
        self._tables = _GamingArea(self.parameters.table_session_minutes)
        self._machines = _MachineArea(
            self.parameters.machine_session_minutes, self.parameters.machines_per_group
        )

    def get_state(self, expected_arrivals: int) -> dict[str, int | tuple[int, ...]]:
        """Return the observable state, including fractional or unlimited daily hours."""
        _validate_count("expected_arrivals", expected_arrivals)
        state = {
            "time_slot": self._time_slot,
            "expected_arrivals": int(expected_arrivals),
            "queued_customers": len(self._tables.queue) + len(self._machines.queue),
            "open_tables": self._open_tables,
            "open_machine_groups": self._open_machine_groups,
            "open_machine_group_ids": self._machines.open_group_ids,
            "closing_machine_group_ids": self._machines.closing_group_ids,
            "table_players": len(self._tables.sessions),
            "machine_players": len(self._machines.sessions),
            "slots_until_staff_change": self._slots_until_staff_change,
            "staff_on_duty": sum(self._on_duty.values()),
            "staff_on_call": sum(self._on_call.values()),
        }
        for role in _OPERATING_ROLES:
            state[f"{role}_on_duty"] = self._on_duty.get(role, 0)
            state[f"{role}_on_call"] = self._on_call.get(role, 0)
        # A shift that crosses 06:00 still debits the day in which it started.
        day = _operating_day(self._time_slot * self.slot_duration_minutes)
        remaining = self._staff_time_left if day == self._staff_budget_day else self._daily_staff_budget
        for role in self.parameters.max_staff_by_role:
            time_left = remaining.get(role)
            state[f"{role}_hours_left"] = None if time_left is None else time_left / _HOUR
        return state

    def step(
        self,
        arrivals: int,
        staff_by_role: Mapping[str, int],
        open_tables: int,
        open_machine_groups: int | Sequence[int],
        *,
        reserve_by_role: Mapping[str, int] | None = None,
        use_actual_arrivals: bool = False,
    ) -> dict[str, int | float | tuple[int, ...] | tuple[str, ...] | dict[str, int]
                | list[dict[str, float | str]]]:
        """Apply one decision for the entire slot and return its results.

        Treat `arrivals` as a forecast. Use `use_actual_arrivals=True` to
        replay a known count with sampled arrival times. Use `dealer`,
        `slot_attendant`, `security` and `supervisor` for operating roles.

        Tables require on-duty supervisors unless `tables_per_supervisor`
        is configured as None. An omitted role has a count of zero.

        Set active staff and reserves at the start of a shift. During the
        shift, an increase activates available reserves in the requested
        roles. Activated staff earn full pay from the call, add capacity
        when they arrive, and stay until the end of the shift. The open
        unit counts in the result reflect the end of the slot.

        Each role's staff limit covers both active staff and reserves.
        Active staff take priority when booking the shift. Requests above
        the limit are reported by role in `staff_trimmed_by_role`.
        The daily service budget charges the scheduled shift and the remainder
        of the shift for each callout. Extra cuts are reported by role in
        `staff_trimmed_by_daily_hours`.

        Table and group counts are capped at the configured unit limits.
        Security covers tables and groups together, with tables taking
        priority when coverage is limited.
        Pass a count to request groups starting at ID 1, or a sequence of
        unique IDs between 1 and `max_machine_groups`. The first IDs take
        priority if staffing is limited. An empty sequence closes all groups
        to new players. After selecting by ID, each group's existing sessions
        keep that group running until they finish.

        With incidents enabled, `incidents` reports absence draws for the
        shift and demand spikes in the slot. `absences_by_role` counts only
        scheduled staff who are absent. Spikes adjust forecast demand.
        """
        _validate_count("arrivals", arrivals)
        _validate_count("open_tables", open_tables)
        parameters = self.parameters
        group_ids = None
        if isinstance(open_machine_groups, Sequence) and not isinstance(
            open_machine_groups, (str, bytes, bytearray)
        ):
            group_ids = tuple(open_machine_groups)
            for group_id in group_ids:
                _validate_count("machine group ID", group_id, minimum=1)
                if group_id > parameters.max_machine_groups:
                    raise ValueError(
                        f"Machine group ID {group_id} exceeds max_machine_groups "
                        f"({parameters.max_machine_groups})"
                    )
            group_ids = tuple(int(group_id) for group_id in group_ids)
            if len(set(group_ids)) != len(group_ids):
                raise ValueError("Machine group IDs must be unique")
            requested_groups = len(group_ids)
        else:
            _validate_count("open_machine_groups", open_machine_groups)
            requested_groups = min(int(open_machine_groups), int(parameters.max_machine_groups))
        reserves = reserve_by_role if reserve_by_role is not None else {}
        for argument, counts in (("staff_by_role", staff_by_role), ("reserve_by_role", reserves)):
            for role, count in counts.items():
                _validate_count(f"{argument}[{role!r}]", count)

        arrivals = int(arrivals)
        duration = self.slot_duration_minutes
        start_minute = self._time_slot * duration
        end_minute = start_minute + duration
        staff, reserves, staff_trimmed = self._limit_staff_requests(staff_by_role, reserves)
        reserve_activated, paid_staff, daily_trimmed = self._update_staff(staff, reserves, start_minute)
        requested_tables = min(int(open_tables), int(parameters.max_tables))
        spike_periods = self._demand_spikes_for_slot(start_minute, end_minute)
        table_arrivals, machine_arrivals = self._arrivals_for_slot(
            arrivals, start_minute, use_actual_arrivals, spike_periods
        )
        actual_arrivals = len(table_arrivals) + len(machine_arrivals)
        customer_arrivals = [
            {"minute": minute, "type": "table"} for minute in table_arrivals
        ] + [
            {"minute": minute, "type": "machine"} for minute in machine_arrivals
        ]
        customer_arrivals.sort(key=lambda customer: customer["minute"])
        areas = (
            (self._tables, table_arrivals),
            (self._machines, machine_arrivals),
        )
        scheduled_hourly_cost = self._hourly_payroll(paid_staff)
        reserve_hourly = self._hourly_payroll(self._on_call) * parameters.reserve_pay_fraction
        reserve_cost = reserve_hourly * duration / 60
        callout_cost = reserve_activated * parameters.reserve_callout_cost

        served = 0
        abandoned = 0
        completed_wait_minutes = 0.0
        waiting_customer_minutes = 0.0
        table_player_minutes = 0.0
        machine_player_minutes = 0.0
        labor_cost = reserve_cost + callout_cost
        operating_cost = 0.0

        minute = start_minute
        while minute < end_minute:
            # Staff who arrive at this minute can serve the waiting queue immediately.
            staff_arrived = self._process_staff_arrivals(minute)
            if minute == start_minute or staff_arrived:
                self._set_open_units(requested_tables, requested_groups, group_ids)
            next_minute = end_minute
            if self._incoming_staff:
                next_minute = min(next_minute, self._incoming_staff[0][0])
            capacities = (
                self._open_tables * parameters.seats_per_table,
                self._open_machine_groups * parameters.machines_per_group,
            )
            for (area, incoming), seats in zip(areas, capacities):
                update = area.process_events(minute, incoming, seats, self.max_wait_minutes)
                served += update.served
                abandoned += update.abandoned
                completed_wait_minutes += update.completed_wait_minutes
                next_minute = min(next_minute, area.next_event(incoming, self.max_wait_minutes))

            # Occupancy and costs are constant until the next event.
            elapsed = next_minute - minute
            waiting_customer_minutes += (
                len(self._tables.queue) + len(self._machines.queue)
            ) * elapsed
            table_player_minutes += len(self._tables.sessions) * elapsed
            machine_player_minutes += len(self._machines.sessions) * elapsed
            labor_hourly, operating_hourly = self._hourly_costs(
                self._on_duty, scheduled_hourly_cost
            )
            labor_cost += labor_hourly * elapsed / 60
            operating_cost += operating_hourly * elapsed / 60
            minute = next_minute

        for area, _ in areas:
            area.release_finished(end_minute)
            expired = area.expire_waits(end_minute, self.max_wait_minutes)
            abandoned += expired
            completed_wait_minutes += expired * self.max_wait_minutes
        self._time_slot += 1
        self._slots_until_staff_change -= 1

        # Draw even in empty slots so different staffing policies see the same demand.
        variation = parameters.revenue_variation
        win_factor = self._random.uniform(1 - variation, 1 + variation)
        revenue_factor = parameters.revenue_multiplier * self._revenue_factor * win_factor
        revenue = revenue_factor * (
            table_player_minutes * parameters.table_revenue_per_player_hour
            + machine_player_minutes * parameters.machine_revenue_per_player_hour
        ) / 60
        costs = labor_cost + operating_cost
        completed_waits = served + abandoned
        average_wait = completed_wait_minutes / completed_waits if completed_waits else 0.0
        incidents = []
        if self._shift_has_absences:
            incidents.append("absence")
        if spike_periods:
            incidents.append("demand_spike")
        return {
            "time_slot": self._time_slot - 1,
            "expected_arrivals": arrivals,
            "arrivals": actual_arrivals,
            "customer_arrivals": customer_arrivals,
            "served_customers": served,
            "abandoned_customers": abandoned,
            "queued_customers": len(self._tables.queue) + len(self._machines.queue),
            "table_players": len(self._tables.sessions),
            "machine_players": len(self._machines.sessions),
            "open_tables": self._open_tables,
            "open_machine_groups": self._open_machine_groups,
            "open_machine_group_ids": self._machines.open_group_ids,
            "closing_machine_group_ids": self._machines.closing_group_ids,
            "staff_on_duty": sum(self._on_duty.values()),
            "staff_on_call": sum(self._on_call.values()),
            "staff_trimmed_by_role": staff_trimmed,
            "staff_trimmed_by_daily_hours": daily_trimmed,
            "incidents": tuple(incidents),
            "absences_by_role": self._absent_staff.copy(),
            "reserve_activated": reserve_activated,
            "slots_until_staff_change": self._slots_until_staff_change,
            # Customer-minutes spent waiting in this slot, including pending waits.
            "waiting_customer_minutes": waiting_customer_minutes,
            # Full waits for customers who were seated or left in this slot.
            "average_wait_minutes": average_wait,
            "revenue": revenue,
            "labor_cost": labor_cost,
            "reserve_cost": reserve_cost,
            "callout_cost": callout_cost,
            "operating_cost": operating_cost,
            "costs": costs,
            "profit": revenue - costs,
        }

    def _demand_spikes_for_slot(self, start_minute: int, end_minute: int) -> list[tuple[int, int]]:
        """Return the parts of this slot affected by a spike, in slot minutes."""
        parameters = self.parameters
        if not parameters.incidents_enabled:
            return []

        first_day = _operating_day(start_minute)
        last_day = _operating_day(end_minute - 1)
        duration = int(parameters.demand_spike_duration_minutes)
        periods = []
        for day in range(first_day, last_day + 1):
            if day != self._spike_day:
                # Draw a start time even on days without a spike.
                occurs = self._random.random() < parameters.demand_spike_probability
                offset = self._random.randrange(_OPEN_MINUTES - duration + 1)
                opening = day * _MINUTES_PER_DAY + _OPENING_MINUTE
                self._spike_day = day
                self._spike_start = opening + offset if occurs else None
            if self._spike_start is not None:
                start = max(start_minute, self._spike_start)
                end = min(end_minute, self._spike_start + duration)
                if start < end:
                    periods.append((start - start_minute, end - start_minute))
        return periods

    def _arrivals_for_slot(
        self, expected: int, start_minute: int, use_actual_arrivals: bool,
        spike_periods: Sequence[tuple[int, int]],
    ) -> tuple[deque[float], deque[float]]:
        """Sample arrival times and each customer's preferred type of game."""
        duration = self.slot_duration_minutes
        if use_actual_arrivals:
            # Given a known count, uniform arrival times can be sorted in FIFO order.
            offsets = sorted(self._random.random() * duration for _ in range(expected))
        else:
            offsets = []
            arrivals_per_minute = expected * self._demand_factor / duration
            if arrivals_per_minute:
                period_start = 0
                for start, end in spike_periods:
                    self._sample_arrival_offsets(offsets, period_start, start, arrivals_per_minute)
                    self._sample_arrival_offsets(
                        offsets, start, end, arrivals_per_minute * self.parameters.demand_spike_multiplier
                    )
                    period_start = end
                self._sample_arrival_offsets(offsets, period_start, duration, arrivals_per_minute)

        table_arrivals: deque[float] = deque()
        machine_arrivals: deque[float] = deque()
        for offset in offsets:
            minute = start_minute + offset
            if self._random.random() < self.parameters.table_customer_share:
                table_arrivals.append(minute)
            else:
                machine_arrivals.append(minute)
        return table_arrivals, machine_arrivals

    def _sample_arrival_offsets(
        self, offsets: list[float], start: int, end: int, arrivals_per_minute: float
    ) -> None:
        """Use exponential gaps within a period of constant demand."""
        if start >= end:
            return
        duration = end - start
        offset = self._random.expovariate(arrivals_per_minute)
        while offset < duration:
            offsets.append(start + offset)
            offset += self._random.expovariate(arrivals_per_minute)

    def _sample_absences(self, scheduled: Mapping[str, int]) -> tuple[dict[str, int], bool]:
        """Draw for every configured staff position, then count scheduled absences."""
        parameters = self.parameters
        absent_staff = {}
        has_absences = False
        if parameters.incidents_enabled:
            # The roster and its order depend on configuration, not the action.
            for role in sorted(parameters.max_staff_by_role, key=str):
                scheduled_count = scheduled.get(role, 0)
                absent_count = 0
                for position in range(parameters.max_staff_by_role[role]):
                    if self._random.random() < parameters.absence_probability:
                        has_absences = True
                        if position < scheduled_count:
                            absent_count += 1
                if absent_count:
                    absent_staff[role] = absent_count
        return absent_staff, has_absences

    def _limit_staff_requests(
        self, requested: Mapping[str, int], reserves: Mapping[str, int]
    ) -> tuple[dict[str, int], dict[str, int], dict[str, int]]:
        """Apply each role's limit to service first, then to newly booked reserves."""
        remaining = dict(self.parameters.max_staff_by_role)
        active_staff = {}
        reserve_staff = {}
        trimmed = {}
        if self._slots_until_staff_change != 0:
            reserves = {}  # Reserves are booked once at the start of the shift.

        for counts, accepted in ((requested, active_staff), (reserves, reserve_staff)):
            for role, count in counts.items():
                count = int(count)
                limit = remaining.get(role)
                if limit is None:
                    accepted[role] = count
                    continue
                accepted[role] = min(count, limit)
                remaining[role] -= accepted[role]
                if count > limit:
                    trimmed[role] = trimmed.get(role, 0) + count - limit
        return active_staff, reserve_staff, trimmed

    def _charge_staff_time(self, staff: dict[str, int]) -> dict[str, int]:
        """Trim staff in place, debit the accepted hours, and return the cuts."""
        if not self._staff_time_left or not staff:
            return {}
        duration = timedelta(minutes=self._slots_until_staff_change * self.slot_duration_minutes)
        trimmed = {}
        for role, count in staff.items():
            remaining = self._staff_time_left.get(role)
            if remaining is None:
                continue
            accepted = min(count, remaining // duration)
            if accepted < count:
                staff[role] = accepted
                trimmed[role] = count - accepted
            self._staff_time_left[role] -= accepted * duration
        return trimmed

    def _update_staff(
        self, requested: dict[str, int], reserves: Mapping[str, int], start_minute: int
    ) -> tuple[int, dict[str, int], dict[str, int]]:
        """Return callouts, staff paid at full rate this slot, and daily trims."""
        if self._slots_until_staff_change == 0:
            day = _operating_day(start_minute)
            if day != self._staff_budget_day:
                self._staff_budget_day = day
                self._staff_time_left = self._daily_staff_budget.copy()
            self._slots_until_staff_change = int(self.parameters.staff_shift_slots)
            # Absences still occupy a scheduled service block.
            daily_trimmed = self._charge_staff_time(requested)
            self._absent_staff, self._shift_has_absences = self._sample_absences(requested)
            self._on_duty = {
                role: count - self._absent_staff.get(role, 0) for role, count in requested.items()
            }
            self._on_call = {role: int(count) for role, count in reserves.items()}
            # Callouts from the previous shift ended even if nobody arrived yet.
            self._incoming_staff.clear()
            return 0, requested, daily_trimmed

        # Count staff already on the way when deciding how many more to call.
        expected_staff = self._on_duty.copy()
        for _, incoming in self._incoming_staff:
            for role, count in incoming.items():
                expected_staff[role] = expected_staff.get(role, 0) + count

        activated = {}
        for role, target in requested.items():
            expected = expected_staff.get(role, 0)
            available = self._on_call.get(role, 0)
            callouts = min(max(0, int(target) - expected), available)
            if callouts:
                activated[role] = callouts
        daily_trimmed = self._charge_staff_time(activated)
        activated = {role: count for role, count in activated.items() if count}
        for role, count in activated.items():
            expected_staff[role] = expected_staff.get(role, 0) + count
            self._on_call[role] -= count
        if activated:
            arrival = start_minute + int(self.parameters.reserve_arrival_minutes)
            self._incoming_staff.append((arrival, activated))
        paid_staff = expected_staff.copy()
        for role, count in self._absent_staff.items():
            paid_staff[role] += count
        return sum(activated.values()), paid_staff, daily_trimmed

    def _process_staff_arrivals(self, minute: float) -> bool:
        """Move called reserves to on-duty staff once they reach the casino."""
        arrived = False
        while self._incoming_staff and self._incoming_staff[0][0] <= minute:
            _, incoming = self._incoming_staff.popleft()
            for role, count in incoming.items():
                self._on_duty[role] = self._on_duty.get(role, 0) + count
            arrived = True
        return arrived

    def _hourly_payroll(self, staff: Mapping[str, int]) -> float:
        parameters = self.parameters
        rates = {
            "dealer": parameters.dealer_hourly_cost,
            "slot_attendant": parameters.slot_attendant_hourly_cost,
            "security": parameters.security_hourly_cost,
            "supervisor": parameters.supervisor_hourly_cost,
        }
        return sum(
            count * rates.get(role, parameters.other_staff_hourly_cost)
            for role, count in staff.items()
        )

    def _calculate_capacity(
        self, staff: Mapping[str, int], open_tables: int, open_machine_groups: int
    ) -> tuple[int, int]:
        """Return the staffed table and machine group counts for new admissions."""
        parameters = self.parameters
        guards = staff.get("security", 0)
        if guards < parameters.minimum_security_staff:
            return 0, 0
        staffed_tables = staff.get("dealer", 0)
        if parameters.tables_per_supervisor is not None:
            supervised_tables = staff.get("supervisor", 0) * parameters.tables_per_supervisor
            staffed_tables = min(staffed_tables, supervised_tables)
        staffed_groups = staff.get("slot_attendant", 0) * parameters.groups_per_attendant
        # Tables use the shared security coverage first, up to their staffed count.
        security_capacity = guards * parameters.units_per_security_guard
        tables = min(open_tables, staffed_tables, security_capacity)
        groups = min(open_machine_groups, staffed_groups, security_capacity - tables)
        return tables, groups

    def _set_open_units(
        self, requested_tables: int, requested_groups: int, group_ids: tuple[int, ...] | None
    ) -> None:
        self._open_tables, self._open_machine_groups = self._calculate_capacity(
            self._on_duty, requested_tables, requested_groups
        )
        staffed_groups = self._open_machine_groups
        if group_ids is None:
            self._machines.set_open_groups(range(1, staffed_groups + 1), by_id=False)
        else:
            self._machines.set_open_groups(group_ids[:staffed_groups], by_id=True)

    def _hourly_costs(
        self, staff: Mapping[str, int], scheduled_hourly_cost: float
    ) -> tuple[float, float]:
        """Charge assigned staff and keep occupied units staffed until sessions end."""
        parameters = self.parameters
        occupied_tables = _units_needed(len(self._tables.sessions), parameters.seats_per_table)
        running_tables = max(self._open_tables, occupied_tables)
        running_groups = self._machines.running_group_count
        required_attendants = _units_needed(running_groups, parameters.groups_per_attendant)
        running_units = running_tables + running_groups
        required_security = 0
        if running_units:
            required_security = max(
                parameters.minimum_security_staff,
                _units_needed(running_units, parameters.units_per_security_guard),
            )
        required_supervisors = 0
        if parameters.tables_per_supervisor is not None:
            required_supervisors = _units_needed(running_tables, parameters.tables_per_supervisor)
        extra_dealers = max(0, running_tables - staff.get("dealer", 0))
        extra_attendants = max(0, required_attendants - staff.get("slot_attendant", 0))
        extra_security = max(0, required_security - staff.get("security", 0))
        extra_supervisors = max(0, required_supervisors - staff.get("supervisor", 0))
        labor_hourly = (
            scheduled_hourly_cost
            + extra_dealers * parameters.dealer_hourly_cost
            + extra_attendants * parameters.slot_attendant_hourly_cost
            + extra_security * parameters.security_hourly_cost
            + extra_supervisors * parameters.supervisor_hourly_cost
        )
        operating_hourly = (
            running_tables * parameters.table_hourly_cost
            + running_groups * parameters.machine_group_hourly_cost
        )
        return labor_hourly, operating_hourly
