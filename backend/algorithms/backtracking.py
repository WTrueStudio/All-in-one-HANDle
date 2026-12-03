"""Asignación de turnos por backtracking."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from math import isfinite
from numbers import Integral, Real


@dataclass(frozen=True)
class _Worker:
    id: str
    roles: frozenset[str]
    available_from: datetime
    available_until: datetime
    max_work: timedelta | None
    min_rest: timedelta


@dataclass(frozen=True)
class _ShiftGroup:
    ids: tuple
    start: datetime
    end: datetime
    candidates: tuple[int, ...]


def assign_shifts(workers, shifts):
    """Devuelve los trabajadores asignados por ID de turno o None.

    Usa HH:MM para un solo día o YYYY-MM-DDTHH:MM para varios días, tanto
    en los turnos como en la disponibilidad de los trabajadores.
    Cada trabajador puede indicar max_hours para el horario completo
    y min_rest_hours entre turnos. Por defecto, no hay límite y el descanso
    mínimo es cero. Un turno con worker_id conserva esa asignación.
    """
    shifts = tuple(shifts)
    if not shifts:
        return {}

    workers = [_parse_worker(worker) for worker in workers]
    if len({worker.id for worker in workers}) != len(workers):
        raise ValueError("Los ID de trabajador deben ser únicos.")
    groups = _group_shifts(shifts, workers)
    if not _has_initial_coverage(groups, workers):
        return None

    search = _ShiftSearch(workers, groups)
    if search.dfs_backtrack(0):
        # Mantener el orden de entrada en la salida, aunque busquemos por fecha.
        return {shift["id"]: search.assignments[shift["id"]] for shift in shifts}
    return None


def assign_staff_blocks(workers, blocks, *, committed=None):
    """Convierte una petición del agente en asignaciones por bloque y rol.

    Cada bloque tiene id, start, end, staff_by_role y reserve_by_role.
    Las dos plantillas reciben cantidades y devuelven listas de ID de
    trabajador. Si algún bloque no se puede cubrir, devuelve None.

    Para añadir bloques a un horario en marcha, incluye también los
    bloques anteriores y pasa su plan en committed. Así se conservan
    sus asignaciones y se tienen en cuenta sus horas y descansos.
    """
    committed = {} if committed is None else committed
    plan = {}
    shifts = []
    for block in blocks:
        block_id = block["id"]
        if block_id in plan:
            raise ValueError(f"El ID de bloque {block_id!r} está repetido.")
        if _parse_time(block["start"]) >= _parse_time(block["end"]):
            raise ValueError(f"El bloque {block_id!r} debe acabar después de su inicio.")

        block_plan = {"staff_by_role": {}, "reserve_by_role": {}}
        plan[block_id] = block_plan
        for duty, assignments in block_plan.items():
            requested = block.get(duty, {})
            fixed_staff = committed[block_id][duty] if block_id in committed else None
            if fixed_staff is not None and fixed_staff.keys() != requested.keys():
                raise ValueError(f"El bloque confirmado {block_id!r} no coincide con {duty}.")
            for role, count in requested.items():
                if isinstance(count, bool) or not isinstance(count, Integral) or count < 0:
                    raise ValueError(f"La cantidad de {role!r} en {duty} debe ser un entero no negativo.")
                fixed_people = fixed_staff[role] if fixed_staff is not None else None
                if fixed_people is not None and len(fixed_people) != count:
                    raise ValueError(f"El bloque confirmado {block_id!r} no cubre {count} puestos de {role!r}.")
                assignments[role] = []
                for position in range(count):
                    shift = {
                        "id": (block_id, duty, role, position),
                        "role": role,
                        "start": block["start"],
                        "end": block["end"],
                    }
                    if fixed_people is not None:
                        shift["worker_id"] = fixed_people[position]
                    shifts.append(shift)

    if committed.keys() - plan.keys():
        raise ValueError("Incluye en blocks todos los bloques confirmados.")
    assigned = assign_shifts(workers, shifts)
    if assigned is None:
        return None
    for (block_id, duty, role, _), worker_id in assigned.items():
        plan[block_id][duty][role].append(worker_id)
    return plan


class _ShiftSearch:
    def __init__(self, workers, groups):
        self.workers = workers
        self.groups = groups
        self.assignments = {}
        self.ready_at = [None for _ in workers]
        self.work_left = [worker.max_work for worker in workers]
        eligibility = [[] for _ in workers]
        for current, group in enumerate(groups):
            for worker in group.candidates:
                eligibility[worker].append(current)
        self.eligible_groups = [tuple(indices) for indices in eligibility]

    def dfs_backtrack(self, current):
        if current == len(self.groups):
            return True

        group = self.groups[current]
        duration = group.end - group.start
        equivalent_workers = defaultdict(list)
        for worker in group.candidates:
            resumes_at = self.ready_at[worker]
            remaining = self.work_left[worker]
            if resumes_at is not None and resumes_at > group.start:
                continue
            if remaining is not None and remaining < duration:
                continue

            # Los dos ya están disponibles ahora. Para los bloques futuros
            # importa si cubren los mismos turnos, horas y descanso.
            profile = (self.eligible_groups[worker], remaining, self.workers[worker].min_rest)
            equivalent_workers[profile].append(worker)

        for crew in _crew_options(list(equivalent_workers.values()), len(group.ids)):
            previous = []
            for shift_id, worker in zip(group.ids, crew):
                previous.append((worker, self.ready_at[worker], self.work_left[worker]))
                self.assignments[shift_id] = self.workers[worker].id
                self.ready_at[worker] = group.end + self.workers[worker].min_rest
                if self.work_left[worker] is not None:
                    self.work_left[worker] -= duration

            if self.dfs_backtrack(current + 1):
                return True

            for shift_id in group.ids:
                del self.assignments[shift_id]
            for worker, resumes_at, remaining in previous:
                self.ready_at[worker] = resumes_at
                self.work_left[worker] = remaining
        return False


def _crew_options(buckets, required):
    """Elige cantidades por perfil y evita permutar puestos equivalentes."""
    capacity = [0] * (len(buckets) + 1)
    for index in range(len(buckets) - 1, -1, -1):
        capacity[index] = len(buckets[index]) + capacity[index + 1]

    def choose(index, needed):
        if needed == 0:
            yield ()
            return

        bucket = buckets[index]
        minimum = max(0, needed - capacity[index + 1])
        maximum = min(needed, len(bucket))
        for count in range(maximum, minimum - 1, -1):
            for rest in choose(index + 1, needed - count):
                yield (*bucket[:count], *rest)

    if capacity[0] >= required:
        yield from choose(0, required)


def _parse_worker(worker):
    available_from, available_until = map(_parse_time, worker["available"])
    max_hours = worker.get("max_hours")
    return _Worker(
        id=worker["id"],
        roles=frozenset(worker["roles"]),
        available_from=available_from,
        available_until=available_until,
        max_work=None if max_hours is None else _hours(max_hours, "max_hours"),
        min_rest=_hours(worker.get("min_rest_hours", 0), "min_rest_hours"),
    )


def _group_shifts(shifts, workers):
    positions = defaultdict(list)
    seen = set()
    for shift in shifts:
        shift_id = shift["id"]
        if shift_id in seen:
            raise ValueError(f"El ID de turno {shift_id!r} está repetido.")
        seen.add(shift_id)
        start, end = _parse_time(shift["start"]), _parse_time(shift["end"])
        positions[start, end, shift["role"], shift.get("worker_id")].append(shift_id)

    groups = []
    for (start, end, role, fixed_worker), ids in positions.items():
        duration = end - start
        candidates = tuple(
            index for index, worker in enumerate(workers)
            if role in worker.roles
            and worker.available_from <= start < end <= worker.available_until
            and (worker.max_work is None or duration <= worker.max_work)
            and (fixed_worker is None or worker.id == fixed_worker)
        )
        groups.append(_ShiftGroup(tuple(ids), start, end, candidates))
    # Al avanzar por fecha basta con recordar cuándo vuelve a estar libre cada persona.
    return sorted(groups, key=lambda group: group.start)


def _has_initial_coverage(groups, workers):
    """Descarta faltas de personal antes de empezar a asignar puestos."""
    demand = defaultdict(int)
    candidates = defaultdict(set)
    for group in groups:
        if len(group.candidates) < len(group.ids):
            return False
        demand[group.start] += len(group.ids)
        candidates[group.start].update(group.candidates)
    if any(count > len(candidates[start]) for start, count in demand.items()):
        return False

    required_work = sum(((group.end - group.start) * len(group.ids) for group in groups), timedelta())
    available_work = timedelta()
    for worker in workers:
        window = max(timedelta(), worker.available_until - worker.available_from)
        available_work += window if worker.max_work is None else min(window, worker.max_work)
    return required_work <= available_work


def _parse_time(value):
    """Convierte una hora de un solo día o una fecha y hora ISO."""
    if len(value) == 5:
        value = f"2000-01-01T{value}"
    return datetime.fromisoformat(value)


def _hours(value, field):
    if isinstance(value, bool) or not isinstance(value, Real) or not isfinite(value) or value < 0:
        raise ValueError(f"{field} debe ser un número de horas no negativo.")
    return timedelta(hours=float(value))
