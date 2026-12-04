"""Casino simulation environment for training and evaluating the agent.

The caller supplies a demand forecast and a decision for each time slot.
The environment samples demand and gaming revenue, then advances between
events to measure queues and occupancy within the slot.
"""

from collections import deque
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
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
_OPERATING_ROLES = ("dealer", "slot_attendant", "security")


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

    def __post_init__(self) -> None:
        for name in (
            "seats_per_table",
            "machines_per_group",
            "groups_per_attendant",
            "table_session_minutes",
            "machine_session_minutes",
            "staff_shift_slots",
        ):
            _validate_count(name, getattr(self, name), minimum=1)
        _validate_count("minimum_security_staff", self.minimum_security_staff)

        for name in (
            "table_customer_share",
            "table_revenue_per_player_hour",
            "machine_revenue_per_player_hour",
            "revenue_multiplier",
            "revenue_variation",
            "dealer_hourly_cost",
            "slot_attendant_hourly_cost",
            "security_hourly_cost",
            "other_staff_hourly_cost",
            "table_hourly_cost",
            "machine_group_hourly_cost",
            "reserve_pay_fraction",
            "reserve_callout_cost",
        ):
            value = getattr(self, name)
            if (
                isinstance(value, bool)
                or not isinstance(value, Real)
                or not isfinite(value)
                or value < 0
            ):
                raise ValueError(f"{name} must be a finite, non-negative number")
        for name in ("table_customer_share", "revenue_variation", "reserve_pay_fraction"):
            if getattr(self, name) > 1:
                raise ValueError(f"{name} must be between 0 and 1")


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
        self._tables = _GamingArea(self.parameters.table_session_minutes)
        self._machines = _MachineArea(
            self.parameters.machine_session_minutes, self.parameters.machines_per_group
        )

    def get_state(self, expected_arrivals: int) -> dict[str, int | tuple[int, ...]]:
        """Return the state the agent can observe before making a decision."""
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
    ) -> dict[str, int | float | tuple[int, ...]]:
        """Apply one decision for the entire slot and return its results.

        Treat `arrivals` as a forecast. Use `use_actual_arrivals=True` to
        replay a known count with sampled arrival times. Use `dealer`,
        `slot_attendant` and `security` for operating roles.

        Set active staff and reserves at the start of a shift. During the
        shift, an increase activates available reserves in the requested
        roles. Activated staff stay on duty until the next shift.

        Pass a count to request groups starting at ID 1, or a sequence of
        unique positive group IDs to select specific groups. The first IDs
        take priority if staffing is limited. An empty sequence closes all
        groups to new players. After selecting by ID, each group's existing
        sessions keep that group running until they finish.
        """
        _validate_count("arrivals", arrivals)
        _validate_count("open_tables", open_tables)
        group_ids = None
        if isinstance(open_machine_groups, Sequence) and not isinstance(
            open_machine_groups, (str, bytes, bytearray)
        ):
            group_ids = tuple(open_machine_groups)
            for group_id in group_ids:
                _validate_count("machine group ID", group_id, minimum=1)
            group_ids = tuple(int(group_id) for group_id in group_ids)
            if len(set(group_ids)) != len(group_ids):
                raise ValueError("Machine group IDs must be unique")
            requested_groups = len(group_ids)
        else:
            _validate_count("open_machine_groups", open_machine_groups)
            requested_groups = int(open_machine_groups)
        reserves = reserve_by_role if reserve_by_role is not None else {}
        for argument, counts in (("staff_by_role", staff_by_role), ("reserve_by_role", reserves)):
            for role, count in counts.items():
                _validate_count(f"{argument}[{role!r}]", count)

        arrivals = int(arrivals)
        parameters = self.parameters
        reserve_activated = self._update_staff(staff_by_role, reserves)
        self._open_tables, self._open_machine_groups = self._calculate_capacity(
            self._on_duty, int(open_tables), requested_groups
        )
        staffed_groups = self._open_machine_groups
        if group_ids is None:
            self._machines.set_open_groups(range(1, staffed_groups + 1), by_id=False)
        else:
            self._machines.set_open_groups(group_ids[:staffed_groups], by_id=True)
        table_seats = self._open_tables * parameters.seats_per_table
        machine_seats = staffed_groups * parameters.machines_per_group

        duration = self.slot_duration_minutes
        start_minute = self._time_slot * duration
        end_minute = start_minute + duration
        table_arrivals, machine_arrivals = self._arrivals_for_slot(
            arrivals, start_minute, use_actual_arrivals
        )
        actual_arrivals = len(table_arrivals) + len(machine_arrivals)
        areas = (
            (self._tables, table_arrivals, table_seats),
            (self._machines, machine_arrivals, machine_seats),
        )
        scheduled_hourly_cost = self._hourly_payroll(self._on_duty)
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
            next_minute = end_minute
            for area, incoming, seats in areas:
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

        for area, _, _ in areas:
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
        return {
            "time_slot": self._time_slot - 1,
            "expected_arrivals": arrivals,
            "arrivals": actual_arrivals,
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

    def _arrivals_for_slot(
        self, expected: int, start_minute: int, use_actual_arrivals: bool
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
                # Exponential gaps give a Poisson count for the adjusted forecast.
                offset = self._random.expovariate(arrivals_per_minute)
                while offset < duration:
                    offsets.append(offset)
                    offset += self._random.expovariate(arrivals_per_minute)

        table_arrivals: deque[float] = deque()
        machine_arrivals: deque[float] = deque()
        for offset in offsets:
            minute = start_minute + offset
            if self._random.random() < self.parameters.table_customer_share:
                table_arrivals.append(minute)
            else:
                machine_arrivals.append(minute)
        return table_arrivals, machine_arrivals

    def _update_staff(
        self, requested: Mapping[str, int], reserves: Mapping[str, int]
    ) -> int:
        """Book a shift or activate existing reserves for the rest of the shift."""
        if self._slots_until_staff_change == 0:
            self._on_duty = {role: int(count) for role, count in requested.items()}
            self._on_call = {role: int(count) for role, count in reserves.items()}
            self._slots_until_staff_change = int(self.parameters.staff_shift_slots)
            return 0

        activated = 0
        for role, target in requested.items():
            on_duty = self._on_duty.get(role, 0)
            available = self._on_call.get(role, 0)
            callouts = min(max(0, int(target) - on_duty), available)
            if callouts:
                self._on_duty[role] = on_duty + callouts
                self._on_call[role] = available - callouts
                activated += callouts
        return activated

    def _hourly_payroll(self, staff: Mapping[str, int]) -> float:
        parameters = self.parameters
        rates = {
            "dealer": parameters.dealer_hourly_cost,
            "slot_attendant": parameters.slot_attendant_hourly_cost,
            "security": parameters.security_hourly_cost,
        }
        return sum(
            count * rates.get(role, parameters.other_staff_hourly_cost)
            for role, count in staff.items()
        )

    def _calculate_capacity(
        self, staff: Mapping[str, int], open_tables: int, open_machine_groups: int
    ) -> tuple[int, int]:
        """Return the staffed table and machine group counts for new admissions."""
        if staff.get("security", 0) < self.parameters.minimum_security_staff:
            return 0, 0
        staffed_tables = staff.get("dealer", 0)
        staffed_groups = staff.get("slot_attendant", 0) * self.parameters.groups_per_attendant
        return min(open_tables, staffed_tables), min(open_machine_groups, staffed_groups)

    def _hourly_costs(
        self, staff: Mapping[str, int], scheduled_hourly_cost: float
    ) -> tuple[float, float]:
        """Charge assigned staff and keep occupied units staffed until sessions end."""
        parameters = self.parameters
        occupied_tables = _units_needed(len(self._tables.sessions), parameters.seats_per_table)
        running_tables = max(self._open_tables, occupied_tables)
        running_groups = self._machines.running_group_count
        required_attendants = _units_needed(running_groups, parameters.groups_per_attendant)
        required_security = (
            parameters.minimum_security_staff if running_tables or running_groups else 0
        )
        extra_dealers = max(0, running_tables - staff.get("dealer", 0))
        extra_attendants = max(0, required_attendants - staff.get("slot_attendant", 0))
        extra_security = max(0, required_security - staff.get("security", 0))
        labor_hourly = (
            scheduled_hourly_cost
            + extra_dealers * parameters.dealer_hourly_cost
            + extra_attendants * parameters.slot_attendant_hourly_cost
            + extra_security * parameters.security_hourly_cost
        )
        operating_hourly = (
            running_tables * parameters.table_hourly_cost
            + running_groups * parameters.machine_group_hourly_cost
        )
        return labor_hourly, operating_hourly
