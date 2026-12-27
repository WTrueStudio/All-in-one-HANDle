"""Genera una jornada de Miniverse con una polÃ­tica Q-Learning entrenada."""

import argparse
import json
from math import hypot
from pathlib import Path
from random import Random

from backend.algorithms.scheduler import assign_staff_blocks
from backend.algorithms.reinforcement import GreedyPolicy
from backend.evaluation.baselines import run_episode
from backend.evaluation.evaluate import (
    SHIFT_BLOCKS,
    build_evaluation_env,
    load_agent,
    staff_workers,
)
from backend.miniverse_routes import (
    MAP_FILE, export_routes, read_json, visitor_seat_path, visitor_seats,
)
from backend.simulation.casino_rl_env import HOURS_PER_SHIFT


ROLE_NAMES = {
    "dealer": "Crupier",
    "supervisor": "Supervisor",
    "slot_attendant": "AtenciÃ³n de mÃ¡quinas",
    "security": "Seguridad",
}
SHIFT_MINUTES = HOURS_PER_SHIFT * 60
DAY_END_MINUTE = len(SHIFT_BLOCKS) * SHIFT_MINUTES
MAX_VISITOR_WAIT_MINUTES = 30
VISIT_MINUTES = (120, 240, 165)
TIMING_FILE = MAP_FILE.parents[3] / "src/casinoTiming.json"


def visitors_from_arrivals(infos, world, seed):
    """Convierte las llegadas muestreadas por el simulador en visitas animables."""
    seats_by_installation = visitor_seats(world)
    timing = read_json(TIMING_FILE)
    tile_size = timing["tileSize"]
    minutes_per_tile = timing["minutesPerSecond"] / timing["stepsPerSecond"]
    walk_minutes_by_seat = {}
    for index in (index for seats in seats_by_installation.values() for index in seats):
        path = visitor_seat_path(world, index)
        if not path:
            continue
        stool = world["props"][index]
        x, y = path[-1]
        seat_x = stool["x"] + stool["ancho"] / 2 + stool.get("offsetX", 0) / tile_size
        seat_y = stool["y"] + stool["fondo"] + stool.get("offsetY", 0) / tile_size
        # One tile from offscreen to the first path point, then the final step to the stool.
        distance = len(path) + hypot(seat_x - x - 0.5, seat_y - y - 0.5)
        walk_minutes_by_seat[index] = distance * minutes_per_tile

    opening_deadlines = [{} for _ in infos]
    for shift in range(len(infos) - 1, -1, -1):
        info = infos[shift]
        end = (shift + 1) * SHIFT_MINUTES
        following = opening_deadlines[shift + 1] if shift + 1 < len(infos) else {}
        for prefix, count in (("taula", info["tables"]), ("grup", info["groups"])):
            for number in range(1, count + 1):
                installation = f"{prefix}_{number}"
                opening_deadlines[shift][installation] = following.get(installation, end)

    random = Random(seed + 9107)
    occupied_until = {}
    visitors = []
    for info, deadlines in zip(infos, opening_deadlines):
        for customer in sorted(info["customer_arrivals"], key=lambda item: item["minute"]):
            arrival = customer["minute"]
            leaves = min(arrival + random.triangular(*VISIT_MINUTES), DAY_END_MINUTE)
            if customer["type"] == "table":
                installations = (f"taula_{number}" for number in range(1, customer["tables"] + 1))
            else:
                installations = (f"grup_{number}" for number in customer["groups"])

            choices = []
            for installation in installations:
                for index in seats_by_installation.get(installation, []):
                    walk = walk_minutes_by_seat.get(index)
                    if walk is None:
                        continue
                    walk_end = arrival + walk
                    seated = max(walk_end, occupied_until.get(index, 0))
                    stands = leaves - walk
                    if (seated < stands <= deadlines.get(installation, 0)
                            and seated - walk_end <= MAX_VISITOR_WAIT_MINUTES):
                        choices.append((seated, index, installation, stands))
            if not choices:
                continue

            seated, seat_index, installation, stands = min(choices)
            occupied_until[seat_index] = stands
            visitors.append({
                "id": f"cliente_{len(visitors) + 1:04d}",
                "instalacion": installation,
                "asiento": seat_index,
                "llegada": arrival,
                "sentado": seated,
                "seLevanta": stands,
                "salida": leaves,
            })
    return visitors


def destinations_for_role(role, count, tables, groups, parameters):
    """Elige destinos del plano para el personal que el simulador asigna a un rol."""
    if role == "dealer":
        return [f"taula_{number}" for number in range(1, count + 1)]
    if role == "supervisor":
        return [f"supervisor_{number % 2 + 1}" for number in range(count)]
    if role == "slot_attendant":
        return [
            f"grup_{min(number * parameters.groups_per_attendant + 1, groups)}"
            for number in range(count)
        ]
    if role == "security":
        return [f"seguretat_{number % 2 + 1}" for number in range(count)]
    raise ValueError(f"Rol de personal desconocido: {role}")


def generate_plan(scenario="normal", partition=3, day_number=1, seed=300000):
    """Crea un plan Miniverse de cinco franjas usando una polÃ­tica greedy Q."""
    if scenario not in ("low", "normal", "high"):
        raise ValueError("El escenario debe ser low, normal o high.")
    if partition not in (1, 2, 3):
        raise ValueError("La particiÃ³n debe ser 1, 2 o 3.")
    fold = partition - 1
    env, _, evaluation_days = build_evaluation_env(scenario, fold, incidents=True)
    if day_number < 1 or day_number > len(evaluation_days):
        raise ValueError(
            f"El dÃ­a debe estar entre 1 y {len(evaluation_days)} para la particiÃ³n {partition}."
        )

    day = evaluation_days[day_number - 1]
    agent = load_agent(scenario, fold)
    _, infos = run_episode(env, day, seed, GreedyPolicy(agent))
    if len(infos) != len(SHIFT_BLOCKS):
        raise ValueError(f"El agente devolviÃ³ {len(infos)} franjas; se esperaban {len(SHIFT_BLOCKS)}.")

    roster = staff_workers(env.parameters)
    blocks = []
    for shift, (start, end) in enumerate(SHIFT_BLOCKS):
        blocks.append({
            "id": shift,
            "start": start,
            "end": end,
            "staff_by_role": infos[shift]["staff"],
            "reserve_by_role": {},
        })

    staffing, reason = assign_staff_blocks(roster, blocks, return_reason=True)
    if staffing is None:
        raise ValueError(f"No se puede cubrir el horario del agente: {reason or 'sin detalle'}")

    workers_by_id = {worker["id"]: worker for worker in roster}
    used_ids = {
        worker_id
        for block in staffing.values()
        for role_ids in block["staff_by_role"].values()
        for worker_id in role_ids
    }
    if not used_ids and roster:
        # Miniverse requiere una lista de empleados; deja una persona visible en descanso.
        used_ids.add(roster[0]["id"])

    employees = []
    for worker_id, worker in workers_by_id.items():
        if worker_id not in used_ids:
            continue
        role = worker["roles"][0]
        number = int(worker_id.rsplit("-", 1)[1]) + 1
        employees.append({
            "id": worker_id,
            "nombre": f"{ROLE_NAMES[role]} {number:02d}",
            "inicio": "descanso",
        })

    frames = []
    for shift, ((start, end), info) in enumerate(zip(SHIFT_BLOCKS, infos)):
        tables, groups = info["tables"], info["groups"]
        assignments = {worker_id: None for worker_id in used_ids}
        for role, worker_ids in staffing[shift]["staff_by_role"].items():
            destinations = destinations_for_role(
                role, len(worker_ids), tables, groups, env.parameters
            )
            for worker_id, destination in zip(worker_ids, destinations):
                assignments[worker_id] = destination
        frames.append({
            "id": f"{start}-{end}",
            "taules": tables,
            "grups": groups,
            "asignaciones": assignments,
        })

    world = read_json(MAP_FILE)
    visitors = visitors_from_arrivals(infos, world, seed)
    return {
        "version": 1,
        "mapa": "casino",
        "empleados": employees,
        "franjas": frames,
        "clientes": visitors,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", choices=("low", "normal", "high"), default="normal")
    parser.add_argument("--partition", type=int, choices=(1, 2, 3), default=3)
    parser.add_argument("--day", type=int, default=1,
                        help="dÃ­a de evaluaciÃ³n de la particiÃ³n, empezando en 1 (por defecto: 1)")
    parser.add_argument("--seed", type=int, default=300000,
                        help="semilla de la simulaciÃ³n (por defecto: 300000)")
    parser.add_argument("--output", type=Path,
                        default=MAP_FILE.with_name("rutas-equipo.json"),
                        help="archivo de reproducciÃ³n para Miniverse")
    args = parser.parse_args()

    try:
        plan = generate_plan(args.scenario, args.partition, args.day, args.seed)
        playback = export_routes(plan, read_json(MAP_FILE))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(playback, indent=2, ensure_ascii=False) + "\n",
                               encoding="utf-8")
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Error: {exc}\n")

    print(f"ReproducciÃ³n Q-Learning guardada en {args.output}")
    print(f"  {len(plan['clientes'])} visitantes con ruta de entrada, estancia y salida")
    for frame in plan["franjas"]:
        print(f"  {frame['id']}: {frame['taules']} mesas, {frame['grups']} grupos")


if __name__ == "__main__":
    main()
