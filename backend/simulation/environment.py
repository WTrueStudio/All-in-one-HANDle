"""Casino simulation environment for training and evaluating the agent.

The caller supplies arrivals and staffing decisions for each time slot.
The environment simulates queues and play one minute at a time and returns
the results needed to calculate rewards and compare policies.
"""

from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
from math import isfinite
from numbers import Integral, Real
from typing import NamedTuple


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

    See backend/algorithms/datasetCASINO/fuentes_environment/README.md for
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

    dealer_hourly_cost: float = 23.0
    slot_attendant_hourly_cost: float = 24.0
    security_hourly_cost: float = 25.0
    other_staff_hourly_cost: float = 25.0
    table_hourly_cost: float = 4.0
    machine_group_hourly_cost: float = 6.0

    def __post_init__(self) -> None:
        for name in (
            "seats_per_table",
            "machines_per_group",
            "groups_per_attendant",
            "table_session_minutes",
            "machine_session_minutes",
        ):
            _validate_count(name, getattr(self, name), minimum=1)
        _validate_count("minimum_security_staff", self.minimum_security_staff)

        for name in (
            "table_customer_share",
            "table_revenue_per_player_hour",
            "machine_revenue_per_player_hour",
            "revenue_multiplier",
            "dealer_hourly_cost",
            "slot_attendant_hourly_cost",
            "security_hourly_cost",
            "other_staff_hourly_cost",
            "table_hourly_cost",
            "machine_group_hourly_cost",
        ):
            value = getattr(self, name)
            if (
                isinstance(value, bool)
                or not isinstance(value, Real)
                or not isfinite(value)
                or value < 0
            ):
                raise ValueError(f"{name} must be a finite, non-negative number")
        if self.table_customer_share > 1:
            raise ValueError("table_customer_share must be between 0 and 1")


class _QueueUpdate(NamedTuple):
    served: int
    abandoned: int
    completed_wait_minutes: int


class _GamingArea:
    """Track FIFO arrivals and active sessions for one type of game."""

    def __init__(self, session_minutes: int) -> None:
        self.session_minutes = session_minutes
        # Each entry stores the minute and the number of customers in the group.
        self.queue: deque[tuple[int, int]] = deque()
        self.sessions: deque[tuple[int, int]] = deque()
        self.waiting = 0
        self.playing = 0

    def release_finished(self, minute: int) -> None:
        """Release seats whose sessions have ended by this minute."""
        while self.sessions and self.sessions[0][0] <= minute:
            _, finished = self.sessions.popleft()
            self.playing -= finished

    def update_queue(
        self, minute: int, arrivals: int, capacity: int, max_wait_minutes: int
    ) -> _QueueUpdate:
        """Seat customers in arrival order, then expire waits at minute end."""
        self.release_finished(minute)
        if arrivals:
            self.queue.append((minute, arrivals))
            self.waiting += arrivals

        # Fill the available seats with the customers who arrived first.
        free_seats = max(0, capacity - self.playing)
        served = min(self.waiting, free_seats)
        customers_to_seat = served
        completed_wait_minutes = 0
        while customers_to_seat:
            arrived_at, group_size = self.queue.popleft()
            admitted = min(customers_to_seat, group_size)
            completed_wait_minutes += (minute - arrived_at) * admitted
            customers_to_seat -= admitted
            if admitted < group_size:
                self.queue.appendleft((arrived_at, group_size - admitted))
        if served:
            self.sessions.append((minute + self.session_minutes, served))
            self.playing += served

        # At the end of the minute, remove any group that has waited long enough.
        latest_expired_arrival = minute + 1 - max_wait_minutes
        abandoned = 0
        while self.queue and self.queue[0][0] <= latest_expired_arrival:
            _, group_size = self.queue.popleft()
            abandoned += group_size

        self.waiting -= served + abandoned
        completed_wait_minutes += abandoned * max_wait_minutes
        return _QueueUpdate(served, abandoned, completed_wait_minutes)


class CasinoEnvironment:
    """Simulate customer service across consecutive casino time slots."""

    def __init__(
        self,
        slot_duration_minutes: int = 60,
        max_wait_minutes: int = 30,
        *,
        parameters: CasinoParameters | None = None,
    ) -> None:
        """Configure the slot duration, patience limit and operating rates."""
        _validate_count("slot_duration_minutes", slot_duration_minutes, minimum=1)
        _validate_count("max_wait_minutes", max_wait_minutes, minimum=1)
        self.slot_duration_minutes = int(slot_duration_minutes)
        self.max_wait_minutes = int(max_wait_minutes)
        self.parameters = parameters if parameters is not None else CasinoParameters()
        self._table_share = Fraction(str(self.parameters.table_customer_share))
        self.reset()

    def reset(self, start_slot: int = 0) -> None:
        """Start a new run at the given slot with empty queues and seats."""
        _validate_count("start_slot", start_slot)
        self._time_slot = int(start_slot)
        self._arrivals_seen = 0
        self._open_tables = 0
        self._open_machine_groups = 0
        self._tables = _GamingArea(self.parameters.table_session_minutes)
        self._machines = _GamingArea(self.parameters.machine_session_minutes)

    def get_state(self, expected_arrivals: int) -> dict[str, int]:
        """Return the next slot, forecast, queue counts and last staffed openings."""
        _validate_count("expected_arrivals", expected_arrivals)
        return {
            "time_slot": self._time_slot,
            "expected_arrivals": int(expected_arrivals),
            "queued_customers": self._tables.waiting + self._machines.waiting,
            "open_tables": self._open_tables,
            "open_machine_groups": self._open_machine_groups,
            "table_players": self._tables.playing,
            "machine_players": self._machines.playing,
        }

    def step(
        self,
        arrivals: int,
        staff_by_role: Mapping[str, int],
        open_tables: int,
        open_machine_groups: int,
    ) -> dict[str, int | float]:
        """Simulate one slot with the supplied arrivals and assigned staff.

        Use `dealer`, `slot_attendant` and `security` for operating roles.
        Other roles contribute payroll at the general staff rate. Opening
        requests are capped by staff. Active sessions finish even after a
        reduction in openings, with required staff and units still charged.
        Arrivals are spread evenly for reproducible comparisons. Served
        customers count when seated and revenue accrues while they play.
        """
        _validate_count("arrivals", arrivals)
        _validate_count("open_tables", open_tables)
        _validate_count("open_machine_groups", open_machine_groups)
        for role, count in staff_by_role.items():
            _validate_count(f"staff_by_role[{role!r}]", count)

        arrivals = int(arrivals)
        staff = {role: int(count) for role, count in staff_by_role.items()}
        parameters = self.parameters
        self._open_tables, self._open_machine_groups = self._calculate_capacity(
            staff, int(open_tables), int(open_machine_groups)
        )
        table_seats = self._open_tables * parameters.seats_per_table
        machine_seats = self._open_machine_groups * parameters.machines_per_group

        hourly_rates = {
            "dealer": parameters.dealer_hourly_cost,
            "slot_attendant": parameters.slot_attendant_hourly_cost,
            "security": parameters.security_hourly_cost,
        }
        scheduled_hourly_cost = sum(
            count * hourly_rates.get(role, parameters.other_staff_hourly_cost)
            for role, count in staff.items()
        )

        served = 0
        abandoned = 0
        completed_wait_minutes = 0
        waiting_customer_minutes = 0
        table_player_minutes = 0
        machine_player_minutes = 0
        labor_cost = 0.0
        operating_cost = 0.0

        minutes_in_slot = self.slot_duration_minutes
        start_minute = self._time_slot * minutes_in_slot
        end_minute = start_minute + minutes_in_slot
        arrivals_so_far = 0
        for minute in range(start_minute, end_minute):
            # Spread the exact arrival count across the slot without random draws.
            minutes_elapsed = minute - start_minute + 1
            arrivals_by_now = (
                minutes_elapsed * arrivals + minutes_in_slot // 2
            ) // minutes_in_slot
            new_arrivals = arrivals_by_now - arrivals_so_far
            arrivals_so_far = arrivals_by_now
            table_arrivals, machine_arrivals = self._split_arrivals(new_arrivals)

            for area, area_arrivals, seats in (
                (self._tables, table_arrivals, table_seats),
                (self._machines, machine_arrivals, machine_seats),
            ):
                update = area.update_queue(minute, area_arrivals, seats, self.max_wait_minutes)
                served += update.served
                abandoned += update.abandoned
                completed_wait_minutes += update.completed_wait_minutes
                waiting_customer_minutes += area.waiting + update.abandoned

            table_player_minutes += self._tables.playing
            machine_player_minutes += self._machines.playing
            minute_labor_cost, minute_operating_cost = self._minute_costs(
                staff, scheduled_hourly_cost
            )
            labor_cost += minute_labor_cost
            operating_cost += minute_operating_cost

        self._time_slot += 1
        self._tables.release_finished(end_minute)
        self._machines.release_finished(end_minute)
        revenue = parameters.revenue_multiplier * (
            table_player_minutes * parameters.table_revenue_per_player_hour
            + machine_player_minutes * parameters.machine_revenue_per_player_hour
        ) / 60
        costs = labor_cost + operating_cost
        completed_waits = served + abandoned
        average_wait = completed_wait_minutes / completed_waits if completed_waits else 0.0
        return {
            "time_slot": self._time_slot - 1,
            "arrivals": arrivals,
            "served_customers": served,
            "abandoned_customers": abandoned,
            "queued_customers": self._tables.waiting + self._machines.waiting,
            "table_players": self._tables.playing,
            "machine_players": self._machines.playing,
            "open_tables": self._open_tables,
            "open_machine_groups": self._open_machine_groups,
            # Customer-minutes spent waiting in this slot, including pending waits.
            "waiting_customer_minutes": waiting_customer_minutes,
            # Full waits for customers who were seated or left in this slot.
            "average_wait_minutes": average_wait,
            "revenue": revenue,
            "labor_cost": labor_cost,
            "operating_cost": operating_cost,
            "costs": costs,
            "profit": revenue - costs,
        }

    def _split_arrivals(self, new_arrivals: int) -> tuple[int, int]:
        """Split arrivals between games using the run's cumulative demand."""
        # Round over the whole run so small groups do not always pick one game.
        previous_table_arrivals = round(self._arrivals_seen * self._table_share)
        self._arrivals_seen += new_arrivals
        total_table_arrivals = round(self._arrivals_seen * self._table_share)
        table_arrivals = total_table_arrivals - previous_table_arrivals
        return table_arrivals, new_arrivals - table_arrivals

    def _calculate_capacity(
        self, staff: Mapping[str, int], open_tables: int, open_machine_groups: int
    ) -> tuple[int, int]:
        """Return the staffed table and machine group counts for new admissions."""
        if staff.get("security", 0) < self.parameters.minimum_security_staff:
            return 0, 0
        staffed_tables = staff.get("dealer", 0)
        staffed_groups = staff.get("slot_attendant", 0) * self.parameters.groups_per_attendant
        return min(open_tables, staffed_tables), min(open_machine_groups, staffed_groups)

    def _minute_costs(
        self, staff: Mapping[str, int], scheduled_hourly_cost: float
    ) -> tuple[float, float]:
        """Charge assigned staff and keep occupied units staffed until sessions end."""
        parameters = self.parameters
        occupied_tables = _units_needed(self._tables.playing, parameters.seats_per_table)
        occupied_groups = _units_needed(self._machines.playing, parameters.machines_per_group)
        running_tables = max(self._open_tables, occupied_tables)
        running_groups = max(self._open_machine_groups, occupied_groups)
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
        return labor_hourly / 60, operating_hourly / 60
