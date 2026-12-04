import unittest
from pathlib import Path

from backend.algorithms.astar import AStarSearch
from backend.miniverse_routes import MAP_FILES, export_routes, read_json

DOCS = Path(__file__).resolve().parents[2] / "miniverse/docs"
EXAMPLE = DOCS / "casino-2-plan.ejemplo.json"


class AStarTests(unittest.TestCase):
    def test_shortest_detour_around_wall(self):
        grid = [[True, False, True], [True, False, True], [True, True, True]]
        self.assertEqual(AStarSearch(grid, (0, 0), (2, 0)), [
            (0, 0), (0, 1), (0, 2), (1, 2), (2, 2), (2, 1), (2, 0),
        ])

    def test_same_tile_has_no_steps(self):
        self.assertEqual(AStarSearch([[True]], (0, 0), (0, 0)), [(0, 0)])

    def test_disconnected_tiles(self):
        self.assertIsNone(AStarSearch([[True, False, True]], (0, 0), (2, 0)))

    def test_blocked_or_outside_endpoints(self):
        grid = [[True, False]]
        self.assertIsNone(AStarSearch(grid, (1, 0), (0, 0)))
        self.assertIsNone(AStarSearch(grid, (0, 0), (1, 0)))
        self.assertIsNone(AStarSearch(grid, (0, 0), (-1, 0)))


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.plan = read_json(EXAMPLE)
        self.world = read_json(MAP_FILES["casino-2"])

    def test_example_routes_match_grid_and_chain_between_slots(self):
        result = export_routes(self.plan, self.world)
        positions = {e["id"]: e["inicio"] for e in result["empleados"]}
        self.assertEqual([frame["distancia_total"] for frame in result["franjas"]], [178, 77, 145])
        for frame in result["franjas"]:
            for route in frame["rutas"]:
                path = route["ruta"]
                employee = route["empleado"]
                self.assertEqual(path[0], positions[employee])
                self.assertEqual(len(path) - 1, route["distancia"])
                for step in path:
                    self.assertTrue(self.world["walkable"][step["y"]][step["x"]])
                for a, b in zip(path, path[1:]):
                    self.assertEqual(abs(a["x"] - b["x"]) + abs(a["y"] - b["y"]), 1)
                target = self.world["destinos"][route["destino"]]
                self.assertEqual(path[-1], {"x": target["x"], "y": target["y"]})
                positions[employee] = path[-1]
        self.assertEqual(result["franjas"][1]["rutas"][1]["distancia"], 0)

    def test_closed_assignment_is_rejected(self):
        self.plan["franjas"][0]["abiertas"].remove("mesa_1")
        with self.assertRaisesRegex(ValueError, "instalación cerrada"):
            export_routes(self.plan, self.world)

    def test_missing_employee_assignment_is_rejected(self):
        del self.plan["franjas"][0]["asignaciones"]["ana"]
        with self.assertRaisesRegex(ValueError, "cada empleado"):
            export_routes(self.plan, self.world)

    def test_unreachable_assignment_keeps_last_position(self):
        table = self.world["destinos"]["mesa_1"]
        x, y = table["x"], table["y"]
        for x, y in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            self.world["walkable"][y][x] = False
        result = export_routes(self.plan, self.world)
        first, second = result["franjas"][:2]
        self.assertEqual(first["rutas"][0]["ruta"], [])
        self.assertIsNone(first["rutas"][0]["distancia"])
        self.assertEqual(second["rutas"][0]["ruta"][0], result["empleados"][0]["inicio"])

    def test_short_shift_has_its_own_workers_and_starts(self):
        plan = read_json(DOCS / "casino-2-plan.turno-corto.json")
        result = export_routes(plan, self.world)
        first = result["franjas"][0]
        self.assertEqual(first["id"], "18:00-19:00")
        self.assertEqual(first["abiertas"], ["maquinas_1"])
        self.assertEqual([route["empleado"] for route in first["rutas"]], ["luna", "dani"])
        for worker, route in zip(result["empleados"], first["rutas"]):
            self.assertEqual(route["ruta"][0], worker["inicio"])

    def test_all_destinations_are_reachable_and_furniture_blocks_the_grid(self):
        grid = self.world["walkable"]
        entry = self.world["destinos"]["entrada"]
        for name, location in self.world["destinos"].items():
            with self.subTest(destination=name):
                self.assertIsNotNone(AStarSearch(grid, (entry["x"], entry["y"]),
                                                 (location["x"], location["y"])))
        for prop in self.world["props"]:
            for y in range(prop["y"], prop["y"] + prop["fondo"]):
                for x in range(prop["x"], prop["x"] + prop["ancho"]):
                    self.assertEqual(grid[y][x], prop.get("decorativo", False), (prop["imagen"], x, y))

    def test_only_the_southeast_entrance_opens_on_the_boundary(self):
        grid = self.world["walkable"]
        width, height = self.world["gridCols"], self.world["gridRows"]
        openings = {
            (x, y) for y, row in enumerate(grid) for x, walkable in enumerate(row)
            if walkable and (x in (0, width - 1) or y in (0, height - 1))
        }
        self.assertEqual(openings, {(x, height - 1) for x in range(81, 86)})
        self.assertGreater(width, height)

    def test_center_and_reserved_corners_remain_empty_floor(self):
        for x0, y0, x1, y1 in [(39, 23, 54, 43), (3, 54, 16, 62), (87, 34, 91, 51)]:
            for y in range(y0, y1):
                for x in range(x0, x1):
                    self.assertTrue(self.world["walkable"][y][x], (x, y))
                    self.assertEqual(self.world["floor"][y][x], "moqueta")

    def test_slot_machines_share_a_scale_and_have_stools(self):
        props = self.world["props"]
        machines = [p for p in props if p.get("instalacion", "").startswith("maquinas_")]
        stools = [p for p in props if p["imagen"].startswith("taburete-")]
        self.assertEqual({(p["px"], p["altoPx"]) for p in machines}, {(48, 60)})
        self.assertEqual(len(stools), len(machines))
        self.assertTrue(all(p["altoPx"] < 60 for p in stools))
        by_position = {(p["x"], p["y"]): p for p in machines}
        columns = [p for p in props if p["imagen"] == "columna-sin-base"]
        radial_offsets = {
            (0, -1): "noroeste", (1, -1): "trasera", (3, -1): "noreste",
            (0, 1): "suroeste", (1, 1): "frontal", (3, 1): "sureste",
        }
        radial_positions = set()
        self.assertEqual(
            {(p["x"] + 2, p["y"]) for p in columns},
            {(8, y) for y in (14, 25, 36, 47)}
            | {(84, y) for y in (15, 25, 35, 45)}
            | {(x, 4) for x in (21, 35, 49, 63, 77)}
            | {(x, 62) for x in (25, 39, 53, 67)},
        )
        route = self.world["paseo"]
        for column in columns:
            x, y = column["x"] + 2, column["y"] + 0.5
            crossings = sum(
                (a["y"] > y) != (b["y"] > y)
                and x < a["x"] + (y - a["y"]) * (b["x"] - a["x"]) / (b["y"] - a["y"])
                for a, b in zip(route, route[1:] + route[:1])
            )
            self.assertEqual(crossings % 2, 0)
            for (dx, dy), facing in radial_offsets.items():
                position = (column["x"] + dx, column["y"] + dy)
                radial_positions.add(position)
                self.assertTrue(by_position[position]["imagen"].endswith(facing))

        opposites = {"frontal": (0, -1, "trasera"), "trasera": (0, 1, "frontal"),
                     "oeste": (1, 0, "este"), "este": (-1, 0, "oeste")}
        for prop in machines:
            if (prop["x"], prop["y"]) in radial_positions:
                continue
            self.assertTrue(8 < prop["x"] < 84 and 4 < prop["y"] < 62)
            dx, dy, facing = opposites[prop["imagen"].split("-")[-1]]
            other = by_position[prop["x"] + dx, prop["y"] + dy]
            self.assertEqual(other["instalacion"], prop["instalacion"])
            self.assertTrue(other["imagen"].endswith(facing))

        straight_rows = {}
        for (x, y), machine in by_position.items():
            if (x, y) in radial_positions:
                continue
            facing = machine["imagen"].split("-")[-1]
            row, index = (y, x) if facing in ("frontal", "trasera") else (x, y)
            straight_rows.setdefault((machine["instalacion"], facing, row), set()).add(index)
        runs = []
        for indices in straight_rows.values():
            for start in indices:
                if start - 1 in indices:
                    continue
                end = start + 1
                while end in indices:
                    end += 1
                runs.append(end - start)
        self.assertEqual(max(runs), 8)
        self.assertIn(5, runs)
        self.assertIn(6, runs)

    def test_perimeter_banks_surround_the_central_tables(self):
        props = self.world["props"]
        tables = [p for p in props if p["imagen"].startswith("mesa-plano-")]
        self.assertEqual(len(tables), 16)
        groups = {
            key: [p for p in props if p.get("instalacion") == key]
            for key in ("maquinas_2", "maquinas_3", "maquinas_4")
        }
        self.assertEqual([len(machines) for machines in groups.values()], [138, 84, 108])
        self.assertLess(max(p["y"] for p in groups["maquinas_2"]), min(p["y"] for p in tables))
        self.assertGreater(min(p["x"] for p in groups["maquinas_3"]),
                           max(p["x"] + p["ancho"] for p in tables))
        self.assertGreater(min(p["y"] for p in groups["maquinas_4"]),
                           max(p["y"] + p["fondo"] for p in tables))


class CompactCasinoTests(unittest.TestCase):
    def setUp(self):
        self.world = read_json(MAP_FILES["casino"])

    def test_floor_plan_matches_the_compact_layout(self):
        props = self.world["props"]
        width, height = self.world["gridCols"], self.world["gridRows"]
        grid = self.world["walkable"]
        self.assertEqual((width, height), (36, 30))
        openings = {
            (x, y) for y, row in enumerate(grid) for x, walkable in enumerate(row)
            if walkable and (x in (0, width - 1) or y in (0, height - 1))
        }
        self.assertEqual(openings, {(x, 0) for x in range(13, 17)})
        self.assertEqual(sum(p["imagen"] == "mesa-plano-blackjack" for p in props), 2)
        self.assertEqual(sum(p["imagen"] == "mesa-plano-poquer" for p in props), 6)
        self.assertEqual(
            [sum(p.get("instalacion") == key for p in props)
             for key in ("maquinas_1", "maquinas_2", "maquinas_3")],
            [32, 20, 28],
        )
        self.assertEqual(sum(p["imagen"] == "retorno-bar" for p in props), 1)

    def test_both_compact_plans_have_reachable_routes(self):
        for variant in ("ejemplo", "turno-corto"):
            result = export_routes(read_json(DOCS / f"casino-plan.{variant}.json"), self.world)
            self.assertEqual(result["mapa"], "casino")
            for frame in result["franjas"]:
                for route in frame["rutas"]:
                    self.assertIsNotNone(route["distancia"], (frame["id"], route["empleado"]))
        entry = self.world["destinos"]["entrada"]
        for name, location in self.world["destinos"].items():
            path = AStarSearch(self.world["walkable"], (entry["x"], entry["y"]),
                               (location["x"], location["y"]))
            self.assertIsNotNone(path, name)
