"""Mecanismo interno de b?squeda por backtracking para asignaciones."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta


@dataclass
class _ShiftGroup:
    ids: tuple
    start: datetime
    end: datetime
    day: date
    role: str
    is_reserve: bool
    candidates: tuple[int, ...]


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


