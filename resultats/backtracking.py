"""Experiments del planificador de torns; aquest mÃ²dul no importa el simulador."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from statistics import median
from time import perf_counter

from backend.algorithms.scheduler import assign_staff_blocks


def _worker(worker_id: str, roles: list[str], start: str, end: str) -> dict:
    return {
        "id": worker_id,
        "roles": roles,
        "available": (start, end),
        "max_hours": 8,
        "min_rest_hours": 11,
    }


def make_roster() -> list[dict]:
    """Plantilla sintÃ¨tica de 58 persones basada en els mÃ xims per rol."""
    roster = []
    for role, count in (
        ("dealer", 30),
        ("slot_attendant", 12),
        ("security", 8),
        ("supervisor", 8),
    ):
        roster.extend(
            _worker(f"{role}-{index:02d}", [role], "06:00", "22:00")
            for index in range(count)
        )
    return roster


def make_blocks() -> list[dict]:
    blocks = []
    for start, end, dealers in (
        ("06:00", "10:00", 15),
        ("10:00", "14:00", 19),
        ("14:00", "18:00", 14),
        ("18:00", "22:00", 12),
    ):
        blocks.append(
            {
                "id": f"{start}-{end}",
                "start": start,
                "end": end,
                "staff_by_role": {"dealer": dealers},
                "reserve_by_role": {"dealer": 1},
            }
        )
    return blocks


def _minute(value: str) -> int:
    hour, minute = value.split(":")
    return int(hour) * 60 + int(minute)


def audit_schedule(workers: list[dict], blocks: list[dict], plan: dict) -> dict:
    worker_by_id = {worker["id"]: worker for worker in workers}
    intervals: dict[str, list[tuple[int, int, str]]] = defaultdict(list)
    service_hours: dict[str, float] = defaultdict(float)
    service_posts = reserve_posts = 0

    for block in blocks:
        start, end = _minute(block["start"]), _minute(block["end"])
        for duty in ("staff_by_role", "reserve_by_role"):
            for role, count in block.get(duty, {}).items():
                ids = plan[block["id"]][duty].get(role, [])
                if len(ids) != count or len(set(ids)) != count:
                    raise AssertionError(f"El bloc {block['id']} no cobreix {role}.")
                for worker_id in ids:
                    worker = worker_by_id[worker_id]
                    if role not in worker["roles"]:
                        raise AssertionError(f"{worker_id} no tÃ© el rol {role}.")
                    if not (
                        _minute(worker["available"][0]) <= start
                        and end <= _minute(worker["available"][1])
                    ):
                        raise AssertionError(f"{worker_id} no estÃ  disponible.")
                    intervals[worker_id].append((start, end, duty))
                    if duty == "staff_by_role":
                        service_posts += 1
                        service_hours[worker_id] += (end - start) / 60
                    else:
                        reserve_posts += 1

    for worker_id, assigned in intervals.items():
        assigned.sort()
        if any(earlier[1] > later[0] for earlier, later in zip(assigned, assigned[1:])):
            raise AssertionError(f"Hi ha solapament en els torns de {worker_id}.")
        if service_hours[worker_id] > worker_by_id[worker_id]["max_hours"]:
            raise AssertionError(f"{worker_id} supera el mÃ xim d'hores.")

    dealer_hours = [
        service_hours[worker["id"]]
        for worker in workers
        if "dealer" in worker["roles"]
    ]
    if service_posts != 60 or reserve_posts != 4:
        raise AssertionError("El recompte de llocs coberts no Ã©s l'esperat.")
    return {
        "valid": True,
        "workers_total": len(workers),
        "unique_workers_used": len(intervals),
        "service_posts": service_posts,
        "reserve_posts": reserve_posts,
        "service_hours_total": sum(service_hours.values()),
        "dealer_service_hours_min": min(dealer_hours),
        "dealer_service_hours_max": max(dealer_hours),
        "role_check": True,
        "availability_check": True,
        "no_overlap_check": True,
        "max_hours_check": True,
    }


def _benchmark(callable_, repeats: int = 9) -> tuple[tuple, float, float, float]:
    callable_()
    durations = []
    result = None
    for _ in range(repeats):
        started = perf_counter()
        result = callable_()
        durations.append((perf_counter() - started) * 1000)
    return result, median(durations), min(durations), max(durations)


def run_cases() -> tuple[list[dict], dict]:
    """Executa els casos deterministes de soluciÃ³, baixa i solapament."""
    roster = make_roster()
    blocks = make_blocks()
    (success_plan, success_reason), success_ms, success_min, success_max = _benchmark(
        lambda: assign_staff_blocks(roster, blocks, return_reason=True)
    )
    if success_plan is None or success_reason is not None:
        raise AssertionError("La plantilla completa hauria de cobrir els blocs.")
    audit = audit_schedule(roster, blocks, success_plan)

    roster_without_dealer = [
        worker for worker in roster if worker["id"] != "dealer-00"
    ]
    (absent_plan, absent_reason), absent_ms, absent_min, absent_max = _benchmark(
        lambda: assign_staff_blocks(
            roster_without_dealer, blocks, return_reason=True
        )
    )
    if absent_plan is not None or not absent_reason:
        raise AssertionError("La baixa d'un crupier hauria de deixar dÃ¨ficit.")

    constrained_workers = [
        _worker("ana", ["dealer", "security"], "10:00", "16:00"),
        _worker("luis", ["dealer", "supervisor"], "10:00", "16:00"),
    ]
    impossible_blocks = [
        {
            "id": "taula",
            "start": "10:00",
            "end": "14:00",
            "staff_by_role": {"dealer": 1},
        },
        {
            "id": "seguretat",
            "start": "11:00",
            "end": "15:00",
            "staff_by_role": {"security": 1},
        },
        {
            "id": "supervisio",
            "start": "12:00",
            "end": "16:00",
            "staff_by_role": {"supervisor": 1},
        },
    ]
    (impossible_plan, impossible_reason), impossible_ms, impossible_min, impossible_max = _benchmark(
        lambda: assign_staff_blocks(
            constrained_workers, impossible_blocks, return_reason=True
        )
    )
    if impossible_plan is not None or "solapamiento" not in impossible_reason:
        raise AssertionError("La prova estructural hauria de fallar per solapament.")

    cross_day_worker = [
        {
            "id": "ana",
            "roles": ["dealer"],
            "available": ("2026-12-03T22:00", "2026-12-04T18:00"),
            "max_hours": 8,
            "min_rest_hours": 11,
        }
    ]
    night = {
        "id": "nit",
        "start": "2026-12-03T22:00",
        "end": "2026-12-04T02:00",
        "staff_by_role": {"dealer": 1},
    }
    exact_rest = {
        "id": "dia",
        "start": "2026-12-04T13:00",
        "end": "2026-12-04T17:00",
        "staff_by_role": {"dealer": 1},
    }
    too_early = {
        **exact_rest,
        "start": "2026-12-04T12:59",
        "end": "2026-12-04T16:59",
    }
    exact_plan, exact_reason = assign_staff_blocks(
        cross_day_worker, [night, exact_rest], return_reason=True
    )
    early_plan, early_reason = assign_staff_blocks(
        cross_day_worker, [night, too_early], return_reason=True
    )
    if exact_plan is None or exact_reason is not None:
        raise AssertionError("El descans exacte d'11 hores hauria de ser vÃ lid.")
    if early_plan is not None or "descanso m\u00ednimo" not in early_reason:
        raise AssertionError("El descans de 10 h 59 min hauria de fallar.")

    rows = [
        {
            "case": "plantilla_completa",
            "workers": len(roster),
            "service_posts": audit["service_posts"],
            "reserve_posts": audit["reserve_posts"],
            "solution": True,
            "median_ms": success_ms,
            "min_ms": success_min,
            "max_ms": success_max,
            "reason": "",
        },
        {
            "case": "un_crupier_no_disponible",
            "workers": len(roster_without_dealer),
            "service_posts": audit["service_posts"],
            "reserve_posts": audit["reserve_posts"],
            "solution": False,
            "median_ms": absent_ms,
            "min_ms": absent_min,
            "max_ms": absent_max,
            "reason": absent_reason,
        },
        {
            "case": "conflicte_de_solapament",
            "workers": len(constrained_workers),
            "service_posts": len(impossible_blocks),
            "reserve_posts": 0,
            "solution": False,
            "median_ms": impossible_ms,
            "min_ms": impossible_min,
            "max_ms": impossible_max,
            "reason": impossible_reason,
        },
    ]
    audit["rest_11h_accepted"] = True
    audit["rest_10h59_rejected"] = True
    audit["rest_failure_reason"] = early_reason
    return rows, audit

