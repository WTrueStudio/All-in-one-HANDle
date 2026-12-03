"""Asignación de turnos por backtracking."""

from datetime import datetime, timedelta
from math import isfinite
from numbers import Real


def assign_shifts(workers, shifts):
    """Devuelve los trabajadores asignados por ID de turno o None.

    Usa HH:MM para un solo día o YYYY-MM-DDTHH:MM para varios días, tanto
    en los turnos como en la disponibilidad de los trabajadores.
    Cada trabajador puede indicar max_hours para el horario completo
    y min_rest_hours entre turnos. Por defecto, no hay límite y el descanso
    mínimo es cero.
    """
    assignments = {}
    if dfs_backtrack(0, workers, shifts, assignments):
        return assignments
    return None


def dfs_backtrack(current, workers, shifts, assignments):
    if current == len(shifts):
        return True

    shift = shifts[current]
    shift_id = shift["id"]
    previous_shifts = shifts[:current]
    for worker in workers:
        if not canWork(worker, shift, previous_shifts, assignments):
            continue

        assignments[shift_id] = worker["id"]
        if dfs_backtrack(current + 1, workers, shifts, assignments):
            return True

        # Deshacer la asignación antes de probar con otro trabajador.
        del assignments[shift_id]

    return False


def canWork(worker, shift, previous_shifts, assignments):
    if shift["role"] not in worker["roles"]:
        return False

    start = _parse_time(shift["start"])
    end = _parse_time(shift["end"])
    available_from, available_until = map(_parse_time, worker["available"])
    if not available_from <= start < end <= available_until:
        return False

    max_hours = worker.get("max_hours")
    min_rest = _hours(worker.get("min_rest_hours", 0), "min_rest_hours")
    total_work = end - start

    for previous_shift in previous_shifts:
        if assignments[previous_shift["id"]] != worker["id"]:
            continue

        previous_start = _parse_time(previous_shift["start"])
        previous_end = _parse_time(previous_shift["end"])

        # Este turno puede ir antes o después del anterior. Si se solapan,
        # ambas diferencias son negativas, incluso con un descanso mínimo de cero.
        rest = max(start - previous_end, previous_start - end)
        if rest < min_rest:
            return False

        total_work += previous_end - previous_start

    return max_hours is None or total_work <= _hours(max_hours, "max_hours")


def _parse_time(value):
    """Convierte una hora de un solo día o una fecha y hora ISO."""
    if len(value) == 5:
        value = f"2000-01-01T{value}"
    return datetime.fromisoformat(value)


def _hours(value, field):
    if isinstance(value, bool) or not isinstance(value, Real) or not isfinite(value) or value < 0:
        raise ValueError(f"{field} debe ser un número de horas no negativo.")
    return timedelta(hours=float(value))
