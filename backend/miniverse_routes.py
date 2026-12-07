"""Convierte el plan del casino en rutas y distancias para Miniverse."""

import argparse
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from backend.algorithms.astar import Point, AStarSearch, is_walkable

WORLDS_DIR = Path(__file__).resolve().parents[1] / "miniverse/demo/public/worlds"
MAP_FILES = {
    name: WORLDS_DIR / name / "world.json"
    for name in ("casino", "casino-2")
}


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
        position = (loc["x"], loc["y"])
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
        if world["mapa"] == "casino" and ("taules" in slot or "grups" in slot):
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
        if world["mapa"] == "casino":
            for prefix in ("taula", "grup"):
                selected = {item for item in opened if item.startswith(f"{prefix}_")}
                require(selected == {f"{prefix}_{n}" for n in range(1, len(selected) + 1)},
                        f"{slot_id}: las unidades {prefix} deben abrirse por orden de id.")
        require(
            isinstance(assignments, dict) and assignments.keys() == worker_ids,
            f"{slot_id}: asigna un destino a cada empleado del plan.",
        )

        routes = []
        for worker in employees:
            worker_id = worker["id"]
            destination = assignments[worker_id]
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
                "distancia": len(path) - 1 if path is not None else None,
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
    return {
        "version": 1,
        "mapa": world["mapa"],
        "revisionMapa": world["revision"],
        "empleados": employees,
        "franjas": frames,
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
    parser.add_argument("-o", "--salida", type=Path, help="Por defecto, rutas.json en el mundo del plan")
    parser.add_argument("--actualizar-ejemplo", action="store_true",
                        help="Actualiza una salida existente solo si coincide con el ejemplo y el mapa ha cambiado")
    args = parser.parse_args()
    try:
        plan = read_json(args.plan)
        name = plan.get("mapa") if isinstance(plan, dict) else None
        require(isinstance(name, str) and name in MAP_FILES, 'Usa mapa "casino" o "casino-2".')
        map_file = MAP_FILES[name]
        world = read_json(map_file)
        output = args.salida or map_file.with_name("rutas.json")
        result = export_routes(plan, world)
        if args.actualizar_ejemplo and output.exists():
            try:
                cached = read_json(output)
                if cached["revisionMapa"] == world["revision"] or playback_assignments(cached) != playback_assignments(result):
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
