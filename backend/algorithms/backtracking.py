"""Asignación de turnos por backtracking."""


def assign_shifts(workers, shifts):
    """Devuelve los trabajadores asignados por ID de turno o None.

    Los turnos y la disponibilidad son del mismo día, en formato HH:MM.
    """
    assignments = {}
    if _dfs_backtrack(0, workers, shifts, assignments):
        return assignments
    return None


def _dfs_backtrack(current, workers, shifts, assignments):
    if current == len(shifts):
        return True

    shift = shifts[current]
    shift_id = shift["id"]
    previous_shifts = shifts[:current]
    for worker in workers:
        if not canWork(worker, shift, previous_shifts, assignments):
            continue

        assignments[shift_id] = worker["id"]
        if _dfs_backtrack(current + 1, workers, shifts, assignments):
            return True

        # Deshacer la asignación antes de probar con otro trabajador.
        del assignments[shift_id]

    return False


def canWork(worker, shift, previous_shifts, assignments):
    if shift["role"] not in worker["roles"]:
        return False

    start = shift["start"]
    end = shift["end"]
    available_from, available_until = worker["available"]
    if not available_from <= start < end <= available_until:
        return False

    for previous_shift in previous_shifts:
        if assignments[previous_shift["id"]] != worker["id"]:
            continue

        overlaps = start < previous_shift["end"] and previous_shift["start"] < end
        if overlaps:
            return False

    return True
