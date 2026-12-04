"""Asignación de turnos por backtracking."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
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
    day: date
    role: str
    is_reserve: bool
    candidates: tuple[int, ...]


def assign_shifts(workers, shifts, *, return_reason=False):
    """Devuelve los trabajadores asignados por ID de turno o None.

    Usa HH:MM o YYYY-MM-DDTHH:MM en los turnos y en la disponibilidad.
    Con HH:MM, si el final es anterior al inicio, acaba al día siguiente.
    Usa fechas para situar varios bloques a ambos lados de medianoche.
    La jornada operativa empieza a las 06:00 y dura hasta las 06:00 del
    día siguiente. El casino cierra de 02:00 a 06:00 y un bloque de 22:00
    a 02:00 pertenece a la jornada en la que empieza.

    Dentro de una jornada se permiten bloques seguidos o partidos sin
    solaparse. min_rest_hours se exige entre el último bloque de una
    jornada y el primero de la siguiente. max_hours limita las horas del
    horario completo. Por defecto, no hay límite y el descanso mínimo es
    cero. Un turno con worker_id conserva esa asignación.

    Con return_reason=True devuelve (asignación, None) o (None, motivo).
    """
    assigned, reason = _assign_shifts(workers, shifts, reserve_ids=(), return_reason=return_reason)
    return (assigned, reason) if return_reason else assigned


def _assign_shifts(workers, shifts, reserve_ids, *, return_reason):
    shifts = tuple(shifts)
    if not shifts:
        return {}, None

    workers = [_parse_worker(worker) for worker in workers]
    if len({worker.id for worker in workers}) != len(workers):
        raise ValueError("Los ID de trabajador deben ser únicos.")
    groups = _group_shifts(shifts, workers, reserve_ids)
    show_dates = any(len(shift["start"]) != 5 or len(shift["end"]) != 5 for shift in shifts)
    covered, reason = _has_initial_coverage(groups, workers, show_dates)
    if not covered:
        return None, reason

    search = _ShiftSearch(workers, groups, track_failure=return_reason)
    if search.dfs_backtrack(0):
        # Mantener el orden de entrada en la salida, aunque busquemos por fecha.
        return {shift["id"]: search.assignments[shift["id"]] for shift in shifts}, None
    if search.dead_end is None:
        return None, None

    index, available, blockers = search.dead_end
    shortage = _describe_block_shortage(groups[index], available, show_dates)
    details = ", ".join(f"{count} por {cause}" for cause, count in blockers.items())
    return None, (
        "No se encontró un horario completo. Una de las ramas que más avanzaron se bloqueó aquí. "
        f"{shortage} Candidatos descartados en esa rama ({details})."
    )


def assign_staff_blocks(workers, blocks, *, committed=None, return_reason=False):
    """Convierte una petición del agente en asignaciones por bloque y rol.

    Cada bloque tiene id, start, end, staff_by_role y reserve_by_role.
    Las dos plantillas reciben cantidades y devuelven listas de ID de
    trabajador. Si algún bloque no se puede cubrir, devuelve None.
    La guardia ocupa a la persona durante el bloque, pero no cuenta para
    max_hours ni para el descanso mínimo entre jornadas de servicio.

    Para añadir bloques a un horario en marcha, incluye también los
    bloques anteriores y pasa su plan en committed. Así se conservan
    sus asignaciones y se tienen en cuenta sus horas y descansos.

    Con return_reason=True devuelve (plan, None) o (None, motivo).
    """
    committed = {} if committed is None else committed
    plan = {}
    shifts = []
    reserve_ids = set()
    for block in blocks:
        block_id = block["id"]
        if block_id in plan:
            raise ValueError(f"El ID de bloque {block_id!r} está repetido.")
        start, end = _parse_interval(block["start"], block["end"])
        if start >= end:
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
                    shift_id = (block_id, duty, role, position)
                    shift = {
                        "id": shift_id,
                        "role": role,
                        "start": block["start"],
                        "end": block["end"],
                    }
                    if duty == "reserve_by_role":
                        reserve_ids.add(shift_id)
                    if fixed_people is not None:
                        shift["worker_id"] = fixed_people[position]
                    shifts.append(shift)

    if committed.keys() - plan.keys():
        raise ValueError("Incluye en blocks todos los bloques confirmados.")
    assigned, reason = _assign_shifts(workers, shifts, reserve_ids, return_reason=return_reason)
    if assigned is None:
        plan = None
    else:
        for (block_id, duty, role, _), worker_id in assigned.items():
            plan[block_id][duty][role].append(worker_id)
    return (plan, reason) if return_reason else plan


class _ShiftSearch:
    def __init__(self, workers, groups, *, track_failure):
        self.workers = workers
        self.groups = groups
        self.assignments = {}
        self.track_failure = track_failure
        self.dead_end = None
        # La guardia bloquea el tiempo, pero no cambia el último turno de servicio.
        self.booked_until = [None for _ in workers]
        self.last_work = [None for _ in workers]
        self.work_left = [worker.max_work for worker in workers]
        eligibility = [[] for _ in workers]
        for current, group in enumerate(groups):
            for worker in group.candidates:
                eligibility[worker].append(current)
        self.eligible_groups = [tuple(indices) for indices in eligibility]

    def dfs_backtrack(self, current):
        """Explora en profundidad las asignaciones a partir del grupo actual."""
        # Cada nivel asigna un grupo de puestos. Llegar al final significa
        # que los equipos elegidos en esta rama cubren todo el horario.
        if current == len(self.groups):
            return True

        group = self.groups[current]
        work = timedelta() if group.is_reserve else group.end - group.start
        equivalent_workers = defaultdict(list)
        blockers = defaultdict(int)
        for worker in group.candidates:
            booked_until = self.booked_until[worker]
            if booked_until is not None and booked_until > group.start:
                blockers["solapamiento"] += 1
                continue
            remaining = self.work_left[worker]
            if remaining is not None and remaining < work:
                blockers["horas restantes insuficientes"] += 1
                continue

            last_work = self.last_work[worker]
            min_rest = self.workers[worker].min_rest
            pending_rest = None
            if last_work is not None:
                rest_until = last_work.end + min_rest
                if rest_until > group.start:
                    different_day = last_work.day != group.day
                    if different_day and not group.is_reserve:
                        blockers["descanso mínimo"] += 1
                        continue
                    if different_day or group.day != self.groups[-1].day:
                        pending_rest = (last_work.day, rest_until)

            # Entre los candidatos libres, dos personas son intercambiables
            # si pueden cubrir los mismos grupos, tienen las mismas horas
            # restantes y coinciden en el descanso mínimo y el pendiente.
            # Una guardia puede dejar ese descanso pendiente para más adelante.
            profile = (self.eligible_groups[worker], remaining, min_rest, pending_rest)
            equivalent_workers[profile].append(worker)

        for crew in _crew_options(list(equivalent_workers.values()), len(group.ids)):
            # Guarda el estado que cambia al asignar este equipo para poder deshacerlo.
            previous = []
            for shift_id, worker in zip(group.ids, crew):
                previous.append((
                    worker, self.booked_until[worker], self.last_work[worker], self.work_left[worker],
                ))
                self.assignments[shift_id] = self.workers[worker].id
                self.booked_until[worker] = group.end
                if not group.is_reserve:
                    self.last_work[worker] = group
                if self.work_left[worker] is not None:
                    self.work_left[worker] -= work

            # Agota la rama de este equipo antes de probar otro. Así el DFS
            # explora en profundidad, un grupo tras otro.
            if self.dfs_backtrack(current + 1):
                return True

            # Si la rama falla, borra sus asignaciones y restaura el estado
            # anterior antes de probar el siguiente equipo del mismo nivel.
            for shift_id in group.ids:
                del self.assignments[shift_id]
            for worker, booked_until, last_work, remaining in previous:
                self.booked_until[worker] = booked_until
                self.last_work[worker] = last_work
                self.work_left[worker] = remaining

        if self.track_failure and (self.dead_end is None or current > self.dead_end[0]):
            available = len(group.candidates) - sum(blockers.values())
            if available < len(group.ids):
                self.dead_end = current, available, blockers
        return False


def _crew_options(buckets, required):
    """Genera un equipo por cada reparto válido de puestos entre perfiles.

    Cada lista reúne trabajadores intercambiables. Si se piden dos del
    mismo perfil, elegir los dos primeros representa cualquier pareja.
    """
    # capacity[index] cuenta los candidatos de este perfil y todos los siguientes.
    capacity = [0] * (len(buckets) + 1)
    for index in range(len(buckets) - 1, -1, -1):
        capacity[index] = len(buckets[index]) + capacity[index + 1]

    def choose(index, needed):
        if needed == 0:
            yield ()
            return

        bucket = buckets[index]
        # Cubre aquí las plazas que faltarían aun usando todos los perfiles
        # siguientes. El máximo lo marcan las plazas y el tamaño de esta lista.
        minimum = max(0, needed - capacity[index + 1])
        maximum = min(needed, len(bucket))
        for count in range(maximum, minimum - 1, -1):
            for rest in choose(index + 1, needed - count):
                yield (*bucket[:count], *rest)

    if capacity[0] >= required:
        yield from choose(0, required)


def _parse_worker(worker):
    available_from, available_until = _parse_interval(*worker["available"])
    max_hours = worker.get("max_hours")
    return _Worker(
        id=worker["id"],
        roles=frozenset(worker["roles"]),
        available_from=available_from,
        available_until=available_until,
        max_work=None if max_hours is None else _hours(max_hours, "max_hours"),
        min_rest=_hours(worker.get("min_rest_hours", 0), "min_rest_hours"),
    )


def _group_shifts(shifts, workers, reserve_ids):
    positions = defaultdict(list)
    seen = set()
    for shift in shifts:
        shift_id = shift["id"]
        if shift_id in seen:
            raise ValueError(f"El ID de turno {shift_id!r} está repetido.")
        seen.add(shift_id)
        start, end = _parse_interval(shift["start"], shift["end"])
        is_reserve = shift_id in reserve_ids
        positions[start, end, shift["role"], shift.get("worker_id"), is_reserve].append(shift_id)

    groups = []
    for (start, end, role, fixed_worker, is_reserve), ids in positions.items():
        work = timedelta() if is_reserve else end - start
        candidates = tuple(
            index for index, worker in enumerate(workers)
            if role in worker.roles
            and worker.available_from <= start < end <= worker.available_until
            and (worker.max_work is None or work <= worker.max_work)
            and (fixed_worker is None or worker.id == fixed_worker)
        )
        day = (start - timedelta(hours=6)).date()
        groups.append(_ShiftGroup(tuple(ids), start, end, day, role, is_reserve, candidates))
    return sorted(groups, key=lambda group: group.start)


def _has_initial_coverage(groups, workers, show_dates):
    """Comprueba condiciones necesarias antes de buscar una asignación.

    Devuelve un motivo si falla alguna comprobación. Si todas se cumplen,
    el DFS todavía tiene que comprobar que los puestos se pueden cubrir juntos.
    """
    demand = defaultdict(int)
    candidates = defaultdict(set)
    hours_by_role = defaultdict(timedelta)
    candidates_by_role = defaultdict(set)
    required_work = timedelta()
    for group in groups:
        # Cada grupo necesita tantos candidatos como puestos.
        if len(group.candidates) < len(group.ids):
            return False, _describe_block_shortage(group, len(group.candidates), show_dates)
        # Los grupos que empiezan a la vez compiten por las mismas personas.
        # La unión de candidatos cuenta a cada una una sola vez.
        demand[group.start] += len(group.ids)
        candidates[group.start].update(group.candidates)
        if group.is_reserve:
            continue
        work = (group.end - group.start) * len(group.ids)
        required_work += work
        hours_by_role[group.role] += work
        candidates_by_role[group.role].update(group.candidates)
    for start, count in demand.items():
        available = len(candidates[start])
        if count > available:
            time = _format_time(start, show_dates)
            return False, (
                f"A las {time} hay {count} puestos simultáneos. "
                f"Con los candidatos disponibles se pueden cubrir como máximo {available}."
            )

    # La ventana de disponibilidad y max_hours limitan las horas de servicio.
    work_by_worker = []
    available_work = timedelta()
    for worker in workers:
        window = max(timedelta(), worker.available_until - worker.available_from)
        worker_hours = window if worker.max_work is None else min(window, worker.max_work)
        work_by_worker.append(worker_hours)
        available_work += worker_hours
    hour = timedelta(hours=1)
    # Si alguien cubre varios roles, sus horas pueden figurar en varias
    # comprobaciones por rol. La suma de toda la plantilla las cuenta una vez.
    for role, required_hours in hours_by_role.items():
        available_hours = timedelta()
        for worker in candidates_by_role[role]:
            available_hours += work_by_worker[worker]
        if required_hours > available_hours:
            return False, (
                f"El rol {role!r} necesita {required_hours / hour:g} h de servicio "
                f"y sus candidatos disponen de {available_hours / hour:g} h."
            )
    if required_work > available_work:
        return False, (
            f"El plan necesita {required_work / hour:g} h de servicio "
            f"y la plantilla dispone de {available_work / hour:g} h."
        )
    return True, None


def _describe_block_shortage(group, available, show_dates):
    start = _format_time(group.start, show_dates)
    end = _format_time(group.end, show_dates)
    missing = len(group.ids) - available
    duty = "guardia" if group.is_reserve else "servicio"
    return (
        f"El bloque {start}–{end} queda con {missing} de {len(group.ids)} "
        f"puestos de {duty} sin cubrir para el rol {group.role!r}."
    )


def _format_time(value, show_dates):
    if show_dates:
        return value.isoformat(sep=" ", timespec="minutes")
    return value.strftime("%H:%M")


def _parse_interval(start, end):
    """Interpreta las horas sin fecha que cruzan medianoche."""
    first, last = _parse_time(start), _parse_time(end)
    if len(start) == len(end) == 5 and last < first:
        last += timedelta(days=1)
    return first, last


def _parse_time(value):
    """Convierte una hora de un solo día o una fecha y hora ISO."""
    if len(value) == 5:
        value = f"2000-01-01T{value}"
    return datetime.fromisoformat(value)


def _hours(value, field):
    if isinstance(value, bool) or not isinstance(value, Real) or not isfinite(value) or value < 0:
        raise ValueError(f"{field} debe ser un número de horas no negativo.")
    return timedelta(hours=float(value))
