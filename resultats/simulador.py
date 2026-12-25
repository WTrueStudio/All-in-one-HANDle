"""Experiments del simulador de clients; aquest mòdul no importa backtracking."""

from __future__ import annotations

import csv
from pathlib import Path
from statistics import mean, stdev

from backend.simulation.environment import CasinoEnvironment, CasinoParameters


ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "backend" / "dataset" / "afluencia_horaria_kangwonland_agosto_2026.csv"
SCENARIOS = ("low", "normal", "high")
DEFAULT_SEEDS = tuple(range(42, 72))
MAX_WAIT_MINUTES = 30
STAFF = {"dealer": 6, "slot_attendant": 3, "security": 2, "supervisor": 1}
REQUESTED_TABLES = 8
REQUESTED_MACHINE_GROUPS = 14


def load_operating_day() -> list[dict[str, str]]:
    """Llegeix 06:00 d'un dia fins a 02:00 de l'endemà."""
    with DATASET.open(encoding="utf-8-sig", newline="") as source:
        rows = list(csv.DictReader(source))
    selected = [
        row
        for row in rows
        if (row["fecha"] == "2026-08-01" and 6 <= int(row["hora"]) <= 23)
        or (row["fecha"] == "2026-08-02" and int(row["hora"]) in (0, 1))
    ]
    selected.sort(key=lambda row: (row["fecha"], int(row["hora"])))
    if len(selected) != 20:
        raise ValueError(f"S'esperaven 20 franges i se n'han trobat {len(selected)}.")
    return selected


def _finished_wait_minutes(results: list[dict]) -> tuple[float, int]:
    customers = sum(
        row["served_customers"] + row["abandoned_customers"] for row in results
    )
    minutes = sum(
        row["average_wait_minutes"]
        * (row["served_customers"] + row["abandoned_customers"])
        for row in results
    )
    return minutes, customers


def _simulation_metrics(results: list[dict]) -> dict[str, float]:
    served = sum(row["served_customers"] for row in results)
    abandoned = sum(row["abandoned_customers"] for row in results)
    arrivals = sum(row["arrivals"] for row in results)
    wait_minutes, completed = _finished_wait_minutes(results)
    queue_end = results[-1]["queued_customers"]
    if arrivals != completed + queue_end:
        raise AssertionError("El recompte d'arribades, resolts i cua no coincideix.")
    return {
        "arrivals": arrivals,
        "served": served,
        "abandoned": abandoned,
        "avg_wait_min": wait_minutes / completed if completed else 0.0,
        "waiting_customer_minutes": sum(
            row["waiting_customer_minutes"] for row in results
        ),
        "queue_end": queue_end,
        "revenue_usd": sum(row["revenue"] for row in results),
        "labor_cost_usd": sum(row["labor_cost"] for row in results),
        "operating_cost_usd": sum(row["operating_cost"] for row in results),
        "profit_usd": sum(row["profit"] for row in results),
    }


def run_scenarios(
    seeds=DEFAULT_SEEDS, rows: list[dict[str, str]] | None = None
) -> list[dict]:
    """Executa els escenaris baix, normal i alt per a cada llavor."""
    rows = load_operating_day() if rows is None else rows
    seeds = tuple(seeds)
    if not seeds:
        raise ValueError("Indica almenys una llavor.")
    forecasts = [int(row["entradas_emitidas"]) for row in rows]
    parameters = CasinoParameters()
    summaries = []

    for scenario in SCENARIOS:
        runs = []
        for seed in seeds:
            environment = CasinoEnvironment(
                max_wait_minutes=MAX_WAIT_MINUTES,
                parameters=parameters,
                scenario=scenario,
                seed=seed,
            )
            environment.reset(start_slot=6, seed=seed)
            results = [
                environment.step(
                    forecast,
                    STAFF,
                    REQUESTED_TABLES,
                    REQUESTED_MACHINE_GROUPS,
                )
                for forecast in forecasts
            ]
            runs.append(_simulation_metrics(results))

        if any(run["queue_end"] != 0 for run in runs):
            raise AssertionError("La cua no s'ha buidat al final de la jornada.")
        summary = {
            "scenario": scenario,
            "replicates": len(seeds),
            "seed_start": min(seeds),
            "seed_end": max(seeds),
            "operating_slots": len(rows),
            "forecast_tickets": sum(forecasts),
        }
        for metric in runs[0]:
            values = [run[metric] for run in runs]
            summary[f"{metric}_mean"] = mean(values)
            summary[f"{metric}_sd"] = stdev(values) if len(values) > 1 else 0.0
        summaries.append(summary)
    return summaries


def _run_two_slots(
    rows: list[dict[str, str]], seed: int, absence_probability: float
) -> tuple[list[dict], dict]:
    parameters = CasinoParameters(
        incidents_enabled=True,
        absence_probability=absence_probability,
        demand_spike_probability=0.0,
        max_staff_by_role={
            "dealer": 7,
            "slot_attendant": 3,
            "security": 2,
            "supervisor": 1,
        },
    )
    environment = CasinoEnvironment(
        max_wait_minutes=MAX_WAIT_MINUTES,
        parameters=parameters,
        scenario="normal",
        seed=seed,
    )
    environment.reset(start_slot=6, seed=seed)
    detail = [
        environment.step(
            int(rows[index]["entradas_emitidas"]),
            STAFF,
            REQUESTED_TABLES,
            REQUESTED_MACHINE_GROUPS,
            reserve_by_role={"dealer": 1},
        )
        for index in range(2)
    ]
    wait_minutes, completed = _finished_wait_minutes(detail)
    summary = {
        "condition": "baixa" if absence_probability else "control",
        "seed": seed,
        "absence_probability": absence_probability,
        "expected_arrivals": sum(row["expected_arrivals"] for row in detail),
        "arrivals": sum(row["arrivals"] for row in detail),
        "served": sum(row["served_customers"] for row in detail),
        "abandoned": sum(row["abandoned_customers"] for row in detail),
        "avg_wait_min": wait_minutes / completed if completed else 0.0,
        "waiting_customer_minutes": sum(
            row["waiting_customer_minutes"] for row in detail
        ),
        "queue_end": detail[-1]["queued_customers"],
        "absences_first_shift": detail[0]["absences_by_role"],
        "open_tables_by_slot": [row["open_tables"] for row in detail],
        "open_groups_by_slot": [row["open_machine_groups"] for row in detail],
        "reserves_activated": sum(row["reserve_activated"] for row in detail),
        "revenue_usd": sum(row["revenue"] for row in detail),
        "labor_cost_usd": sum(row["labor_cost"] for row in detail),
        "operating_cost_usd": sum(row["operating_cost"] for row in detail),
        "profit_usd": sum(row["profit"] for row in detail),
    }
    return detail, summary


def run_absence(seed: int = 3, rows: list[dict[str, str]] | None = None) -> tuple[list[dict], list[dict]]:
    """Compara dues franges amb i sense una baixa de crupier."""
    rows = load_operating_day() if rows is None else rows
    control_detail, control = _run_two_slots(rows, seed, absence_probability=0.0)
    absence_detail, absence = _run_two_slots(rows, seed, absence_probability=0.10)
    if [row["arrivals"] for row in control_detail] != [
        row["arrivals"] for row in absence_detail
    ]:
        raise AssertionError("El control i la baixa no comparteixen les arribades.")
    if absence_detail[0]["absences_by_role"] != {"dealer": 1}:
        raise AssertionError("La llavor no ha generat exactament una baixa de crupier.")
    if sum(row["reserve_activated"] for row in absence_detail) != 1:
        raise AssertionError("La reserva de crupier no s'ha activat.")
    if control_detail[-1]["queued_customers"] != 0 or absence_detail[-1]["queued_customers"] != 0:
        raise AssertionError("Els dos casos han d'acabar amb la cua buida.")
    return [control, absence], control_detail + absence_detail

