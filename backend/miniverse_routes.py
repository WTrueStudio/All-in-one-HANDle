"""Convierte el plan del casino en rutas y distancias para Miniverse."""

import argparse
import json
import sys
from math import isfinite
from pathlib import Path
from tempfile import NamedTemporaryFile

from backend.algorithms.astar import Point, AStarSearch, is_walkable

MAP_FILE = Path(__file__).resolve().parents[1] / "miniverse/demo/public/worlds/casino/world.json"


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def require(condition, message: str):
    if not condition:
        raise ValueError(message)


def unique_ids(items: list, field: str) -> set[str]:
    require(isinstance(items, list) and items, f"{field} debe ser una lista no vacía.")
    ids = set()
    for item in items:
        item_id = item.get("id") if isinstance(item, dict) else None
        require(isinstance(item_id, str) and item_id.strip(), f"Falta un id válido en {field}.")
        require(item_id not in ids, f"Id repetido en {field}: {item_id}.")
        ids.add(item_id)
    return ids


def visitor_seats(world: dict) -> dict[str, list[int]]:
    seats = {}
    for index, prop in enumerate(world["props"]):
        if prop.get("instalacion") and prop["imagen"].startswith("taburete-"):
            seats.setdefault(prop["instalacion"], []).append(index)
    return seats


def visitor_seat_path(world: dict, index: int) -> list[Point] | None:
    stool = world["props"][index]
    grid = world["walkable"]
    entrance = world["destinos"]["entrada"]
    lane = entrance["x"] + int(stool["instalacion"].startswith("taula_"))
    hall = lane, entrance["y"] + 3
    door = AStarSearch(grid, (lane, 0), hall)
    require(door, "La entrada del casino no comunica con el vestíbulo.")

    sx, sy = stool["x"], stool["y"]
    nearby = [(x, y) for y in range(sy - 3, sy + 4) for x in range(sx - 3, sx + 4)
              if is_walkable(grid, (x, y))]
    nearby.sort(key=lambda pos: (abs(pos[0] - sx) + abs(pos[1] - sy),
                                 abs(pos[0] - sx), pos[1], pos[0]))
    for access in nearby:
        path = AStarSearch(grid, hall, access)
        if path:
            return door + path[1:]
    return None


def export_visitors(visits: list, world: dict) -> dict:
    require(isinstance(visits, list), "clientes debe ser una lista.")
    if not visits:
        return {"clientes": [], "asientosClientes": {}}
    unique_ids(visits, "clientes")

    seats_by_installation = visitor_seats(world)

    for visit in visits:
        name = visit["id"]
        times = [visit.get(key) for key in ("llegada", "sentado", "seLevanta", "salida")]
        require(all(type(time) in (int, float) and time >= 0
                    and (type(time) is int or isfinite(time)) for time in times),
                f"{name}: indica cuatro minutos válidos para la visita.")
        arrival, seated, stands, leaves = times
        require(arrival < seated < stands < leaves, f"{name}: las horas de la visita deben ir en orden.")
        installation = visit.get("instalacion")
        require(isinstance(installation, str) and installation in seats_by_installation,
                f"{name}: indica una instalación con asientos.")

    seats = {}
    occupied_until = {}
    clients = []
    for visit in sorted(visits, key=lambda visit: visit["sentado"]):
        name = visit["id"]
        installation = visit["instalacion"]
        available = [index for index in seats_by_installation[installation]
                     if occupied_until.get(index, 0) <= visit["sentado"]]
        requested_seat = visit.get("asiento")
        if requested_seat is not None:
            require(type(requested_seat) is int and requested_seat in seats_by_installation[installation],
                    f"{name}: el asiento no pertenece a {installation}.")
            available = [index for index in available if index == requested_seat]
        require(available, f"{name}: no quedan asientos libres en {installation}.")
        # Prefer reusing a vacant stool with a route already calculated.
        index = min(available, key=lambda index: (index not in seats, index))
        if index not in seats:
            path = visitor_seat_path(world, index)
            require(path, f"{name}: no hay ruta desde la entrada a su asiento.")
            seats[index] = path
        occupied_until[index] = visit["seLevanta"]
        clients.append({key: visit[key] for key in ("id", "llegada", "sentado", "seLevanta", "salida")}
                       | {"asiento": index})

    clients.sort(key=lambda visit: visit["llegada"])
    return {"clientes": clients, "asientosClientes": seats}


def export_routes(plan: dict, world: dict) -> dict:
    require(isinstance(plan, dict), "El plan debe ser un objeto JSON.")
    require(type(plan.get("version")) is int and plan["version"] == 1, "Usa version 1.")
    require(plan.get("mapa") == world["mapa"], f"Usa mapa {world['mapa']}.")
    workers = plan.get("empleados")
    slots = plan.get("franjas")
    worker_ids = unique_ids(workers, "empleados")
    unique_ids(slots, "franjas")

    grid = world["walkable"]
    locations = world["destinos"]
    facilities = {key for key, loc in locations.items() if loc["instalacion"]}

    def point(destination: str) -> Point:
        loc = locations[destination]
        post = loc.get("llocCrupier", loc)
        position = (post["x"], post["y"])
        require(is_walkable(grid, position), f"Destino bloqueado en el mapa: {destination}.")
        return position

    starts = {}
    employees = []
    for worker in workers:
        worker_id = worker["id"]
        name = worker.get("nombre")
        start = worker.get("inicio")
        require(isinstance(name, str) and name.strip(), f"Falta el nombre de {worker_id}.")
        require(
            isinstance(start, str) and start in locations and locations[start].get("inicio"),
            f"{worker_id} debe empezar en una ubicación de personal habilitada.",
        )
        starts[worker_id] = point(start)
        employees.append({"id": worker_id, "nombre": name})

    positions = starts.copy()
    frames = []
    for slot in slots:
        slot_id = slot["id"]
        opened = slot.get("abiertas")
        assignments = slot.get("asignaciones")
        if "taules" in slot or "grups" in slot:
            require("abiertas" not in slot, f"{slot_id}: indica las cantidades de mesas y grupos.")
            opened = []
            for field, prefix, limit in (("taules", "taula", 20), ("grups", "grup", 25)):
                count = slot.get(field)
                require(type(count) is int and 0 <= count <= limit,
                        f"{slot_id}: {field} debe ser un entero entre 0 y {limit}.")
                opened.extend(f"{prefix}_{number}" for number in range(1, count + 1))
        require(isinstance(opened, list), f"{slot_id}: abiertas debe ser una lista.")
        require(
            all(isinstance(item, str) and item in facilities for item in opened),
            f"{slot_id}: hay una instalación desconocida en abiertas.",
        )
        require(len(opened) == len(set(opened)), f"{slot_id}: hay instalaciones repetidas.")
        require(
            isinstance(assignments, dict) and assignments.keys() == worker_ids,
            f"{slot_id}: asigna un destino a cada empleado del plan.",
        )

        routes = []
        for worker in employees:
            worker_id = worker["id"]
            destination = assignments[worker_id]
            if destination is None:
                positions[worker_id] = starts[worker_id]
                path = []
            else:
                require(
                    isinstance(destination, str) and destination in locations,
                    f"{slot_id}: destino desconocido para {worker_id}.",
                )
                require(
                    destination not in facilities or destination in opened,
                    f"{slot_id}: {worker_id} está asignado a una instalación cerrada ({destination}).",
                )
                target = point(destination)
                path = AStarSearch(grid, positions[worker_id], target)
                if path is not None:
                    positions[worker_id] = target
            routes.append({
                "empleado": worker_id,
                "destino": destination,
                "ruta": [{"x": x, "y": y} for x, y in path] if path is not None else [],
                "distancia": max(0, len(path) - 1) if path is not None else None,
            })

        frames.append({
            "id": slot_id,
            "abiertas": opened,
            "rutas": routes,
            "distancia_total": sum(route["distancia"] or 0 for route in routes),
        })

    for employee in employees:
        x, y = starts[employee["id"]]
        employee["inicio"] = {"x": x, "y": y}
    visitors = export_visitors(plan["clientes"], world) if "clientes" in plan else {}
    return {
        "version": 1,
        "mapa": world["mapa"],
        "revisionMapa": world["revision"],
        "empleados": employees,
        "franjas": frames,
        **visitors,
    }


def playback_assignments(playback: dict):
    return (
        playback["version"], playback["mapa"], playback["empleados"],
        [
            (frame["id"], frame["abiertas"], [(route["empleado"], route["destino"]) for route in frame["rutas"]])
            for frame in playback["franjas"]
        ],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path, help="JSON de entrada del equipo")
    parser.add_argument("-o", "--salida", type=Path, help="Por defecto, rutas.json en el plano del casino")
    parser.add_argument("--stdout", action="store_true", help="Escribe las rutas como JSON en la salida estándar")
    parser.add_argument("--equipo", action="store_true",
                        help="Guarda rutas-equipo.json para la vista Plan del equipo")
    parser.add_argument("--actualizar-ejemplo", action="store_true",
                        help="Actualiza una salida existente solo si coincide con el ejemplo y el mapa ha cambiado")
    args = parser.parse_args()
    try:
        plan = read_json(args.plan)
        world = read_json(MAP_FILE)
        output = args.salida or MAP_FILE.with_name("rutas-equipo.json" if args.equipo else "rutas.json")
        result = export_routes(plan, world)
        if args.stdout:
            json.dump(result, sys.stdout, ensure_ascii=True)
            return
        if args.actualizar_ejemplo and output.exists():
            try:
                cached = read_json(output)
                same_map = cached["revisionMapa"] == world["revision"]
                adds_visitors = "clientes" in result and "clientes" not in cached
                if (same_map and not adds_visitors) or playback_assignments(cached) != playback_assignments(result):
                    return
            except (ValueError, KeyError, TypeError):
                return
        target = output.resolve()
        with NamedTemporaryFile(dir=target.parent, delete=False) as temp:
            temp_path = Path(temp.name)
        try:
            temp_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            temp_path.replace(target)
        finally:
            temp_path.unlink(missing_ok=True)
    except (ValueError, OSError) as exc:
        parser.exit(2, f"Error: {exc}\n")
    print(f"Rutas guardadas en {output}")


if __name__ == "__main__":
    main()
