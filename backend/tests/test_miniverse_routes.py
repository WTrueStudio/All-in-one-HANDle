import unittest
from math import dist
from pathlib import Path

from backend.algorithms.astar import AStarSearch
from backend.miniverse_qlearning import DAY_END_MINUTE, TIMING_FILE, generate_plan
from backend.miniverse_routes import MAP_FILE, export_routes, read_json

DOCS = Path(__file__).resolve().parents[2] / "miniverse/docs"
EXAMPLE = DOCS / "casino-plan.ejemplo.json"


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
        self.world = read_json(MAP_FILE)

    def test_example_routes_match_grid_and_chain_between_slots(self):
        result = export_routes(self.plan, self.world)
        positions = {e["id"]: e["inicio"] for e in result["empleados"]}
        self.assertEqual([frame["distancia_total"] for frame in result["franjas"]], [167, 155, 179])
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

    def test_same_destination_adds_no_steps(self):
        self.plan["franjas"][1]["asignaciones"]["ana"] = self.plan["franjas"][0]["asignaciones"]["ana"]
        result = export_routes(self.plan, self.world)
        route = result["franjas"][1]["rutas"][0]
        self.assertEqual(route["distancia"], 0)
        self.assertEqual(route["ruta"], result["franjas"][0]["rutas"][0]["ruta"][-1:])

    def test_explicit_open_units_preserve_the_simulator_selection(self):
        slot = self.plan["franjas"][0]
        del slot["taules"], slot["grups"]
        slot["abiertas"] = ["taula_1", "grup_4", "grup_9"]
        slot["asignaciones"]["lluis"] = "grup_9"
        frame = export_routes(self.plan, self.world)["franjas"][0]
        self.assertEqual(frame["abiertas"], slot["abiertas"])
        self.assertEqual(frame["rutas"][1]["destino"], "grup_9")
        self.assertGreater(frame["rutas"][1]["distancia"], 0)

    def test_returning_employee_starts_from_their_staff_entrance(self):
        self.plan["franjas"][1]["asignaciones"]["ana"] = None
        result = export_routes(self.plan, self.world)
        first, second, third = (frame["rutas"][0] for frame in result["franjas"])
        self.assertNotEqual(first["ruta"][-1], result["empleados"][0]["inicio"])
        self.assertEqual(second, {"empleado": "ana", "destino": None, "ruta": [], "distancia": 0})
        self.assertEqual(third["ruta"][0], result["empleados"][0]["inicio"])

    def test_example_clients_have_routes_and_never_share_an_occupied_stool(self):
        plan = read_json(DOCS.parent / "planes/Jornada de prueba - afluencia baja.json")
        result = export_routes(plan, self.world)
        clients = result["clientes"]
        routes = result["asientosClientes"]
        self.assertGreater(len(clients), 20)
        self.assertEqual([visit["llegada"] for visit in clients], sorted(visit["llegada"] for visit in clients))
        assigned = {}
        by_id = {visit["id"]: visit for visit in plan["clientes"]}
        for visit in sorted(clients, key=lambda visit: visit["sentado"]):
            seat = visit["asiento"]
            assigned_until = assigned.get(seat, 0)
            self.assertLessEqual(assigned_until, visit["sentado"])
            assigned[seat] = visit["seLevanta"]
            self.assertEqual(self.world["props"][seat]["instalacion"], by_id[visit["id"]]["instalacion"])
        for path in routes.values():
            self.assertEqual(path[0][1], 0)
            self.assertTrue(all(self.world["walkable"][y][x] for x, y in path))
            self.assertTrue(all(abs(x - tx) + abs(y - ty) == 1 for (x, y), (tx, ty) in zip(path, path[1:])))

    def test_invalid_client_times_are_rejected(self):
        self.plan["clientes"] = [{
            "id": "cliente_1", "instalacion": "taula_1",
            "llegada": 6, "sentado": 5, "seLevanta": 10, "salida": 15,
        }]
        with self.assertRaisesRegex(ValueError, "cliente_1"):
            export_routes(self.plan, self.world)

    def test_qlearning_visits_reserve_time_to_walk_the_exported_route(self):
        result = export_routes(generate_plan(), self.world)
        timing = read_json(TIMING_FILE)
        tile_size = timing["tileSize"]
        minutes_per_tile = timing["minutesPerSecond"] / timing["stepsPerSecond"]
        visitors = result["clientes"]
        self.assertTrue(visitors)
        self.assertTrue(any(visit["salida"] == DAY_END_MINUTE for visit in visitors))
        occupied_until = {}
        for visit in sorted(visitors, key=lambda visit: visit["sentado"]):
            seat_index = visit["asiento"]
            path = result["asientosClientes"][seat_index]
            stool = self.world["props"][seat_index]
            x, y = path[-1]
            target = (stool["x"] + stool["ancho"] / 2 + stool.get("offsetX", 0) / tile_size,
                      stool["y"] + stool["fondo"] + stool.get("offsetY", 0) / tile_size)
            walking = (len(path) + dist((x + 0.5, y + 0.5), target)) * minutes_per_tile
            arrival, seated, stands, leaves = (visit[key] for key in ("llegada", "sentado", "seLevanta", "salida"))
            self.assertAlmostEqual(leaves - stands, walking)
            self.assertGreaterEqual(seated - arrival + 1e-9, walking)
            self.assertLessEqual(occupied_until.get(seat_index, 0), seated)
            self.assertLessEqual(leaves, DAY_END_MINUTE)
            self.assertLessEqual(leaves - arrival, 240)
            if leaves < DAY_END_MINUTE:
                self.assertGreaterEqual(leaves - arrival, 120)
            occupied_until[seat_index] = stands

    def test_closed_assignment_is_rejected(self):
        self.plan["franjas"][0]["taules"] = 0
        with self.assertRaisesRegex(ValueError, "instalación cerrada"):
            export_routes(self.plan, self.world)

    def test_missing_employee_assignment_is_rejected(self):
        del self.plan["franjas"][0]["asignaciones"]["ana"]
        with self.assertRaisesRegex(ValueError, "cada empleado"):
            export_routes(self.plan, self.world)

    def test_unreachable_assignment_keeps_last_position(self):
        table = self.world["destinos"]["taula_1"]
        x, y = table["x"], table["y"]
        for x, y in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            self.world["walkable"][y][x] = False
        result = export_routes(self.plan, self.world)
        first, second = result["franjas"][:2]
        self.assertEqual(first["rutas"][0]["ruta"], [])
        self.assertIsNone(first["rutas"][0]["distancia"])
        self.assertEqual(second["rutas"][0]["ruta"][0], result["empleados"][0]["inicio"])

    def test_short_shift_uses_its_own_assignments_and_open_units(self):
        plan = read_json(DOCS / "casino-plan.turno-corto.json")
        result = export_routes(plan, self.world)
        first = result["franjas"][0]
        self.assertEqual(first["id"], "18:00-19:00")
        self.assertEqual(first["abiertas"], [f"taula_{n}" for n in range(1, 5)]
                         + [f"grup_{n}" for n in range(1, 7)])
        self.assertEqual([route["destino"] for route in first["rutas"]], ["taula_2", "grup_3", "descanso"])
        for worker, route in zip(result["empleados"], first["rutas"]):
            self.assertEqual(route["ruta"][0], worker["inicio"])


class CasinoLayoutTests(unittest.TestCase):
    def setUp(self):
        self.world = read_json(MAP_FILE)

    def test_element_footprints_are_disjoint_and_all_accesses_are_reachable(self):
        grid = self.world["walkable"]
        locations = self.world["destinos"]
        staff = locations["descanso"]
        origin = staff["x"], staff["y"]
        occupied = set()
        accesses = {(loc["x"], loc["y"]) for loc in locations.values()}
        self.assertEqual(len(accesses), len(locations))
        for key, loc in locations.items():
            with self.subTest(element=key):
                self.assertEqual(key, loc["id"])
                access = loc["x"], loc["y"]
                self.assertEqual(loc["acceso"], {"x": access[0], "y": access[1]})
                path = AStarSearch(grid, origin, access)
                self.assertIsNotNone(path)
                self.assertEqual(path[-1], access)
                cells = {(cell["x"], cell["y"]) for cell in loc["celdas"]}
                self.assertEqual(len(cells), len(loc["celdas"]))
                self.assertFalse(cells & (occupied | (accesses - {access})))
                self.assertTrue(all(self.world["floor"][y][x] != "pared" for x, y in cells))
                if loc["tipo"] == "seguretat":
                    self.assertEqual(cells, {access})
                elif loc["tipo"] not in ("entrada", "personal"):
                    self.assertTrue(all(not grid[y][x] for x, y in cells))
                    self.assertEqual(min(abs(x - access[0]) + abs(y - access[1]) for x, y in cells), 1)
                occupied.update(cells)

    def test_machine_banks_draw_ten_cabinets_per_group_in_physical_id_order(self):
        locations = self.world["destinos"]
        machines = [prop for prop in self.world["props"]
                    if prop.get("instalacion", "").startswith("grup_")
                    and prop["imagen"].endswith(("-frontal", "-trasera"))]
        colors = ("tono-8", "petroleo", "violeta", "granate")
        seats = [prop for prop in self.world["props"] if prop["imagen"].startswith("taburete-")
                 and prop.get("instalacion", "").startswith("grup_")]
        tile_size = 32
        self.assertEqual(len(machines), 250)
        self.assertEqual(len(seats), 250)
        expected = {f"grup_{n}" for n in range(1, 26)}
        self.assertEqual({key for key, loc in locations.items() if loc["tipo"] == "grup"}, expected)
        self.assertEqual({prop["instalacion"] for prop in machines}, expected)
        aisle = [x for x, tile in enumerate(self.world["floor"][33]) if tile == "pasillo"]
        self.assertEqual(aisle, [51, 52, 53, 54])
        for bank in range(1, 6):
            first = (bank - 1) * 5 + 1
            west, east = (2, 50) if bank <= 3 else (56, 111)
            group_depth = 5 if bank <= 3 else 6
            north = min(cell["y"] for cell in locations[f"grup_{first}"]["celdas"])
            if bank > 3:
                self.assertGreater(north, self.world["gridRows"] / 2)
            if bank == 5:
                bottom_aisle = self.world["gridRows"] - 2
                self.assertEqual(north + group_depth, bottom_aisle)
                self.assertTrue(all(self.world["walkable"][bottom_aisle][west:east]))
            painted_rows = {"trasera": [], "frontal": []}
            for segment in range(5):
                key = f"grup_{first + segment}"
                with self.subTest(group=key):
                    loc = locations[key]
                    self.assertEqual((loc["banco"], loc["maquines"]), (bank, 10))
                    left = west + round(segment * (east - west) / 5)
                    right = west + round((segment + 1) * (east - west) / 5)
                    cells = {(x, y) for x in range(left, right)
                             for y in range(north, north + group_depth)}
                    self.assertEqual({(p["x"], p["y"]) for p in loc["celdas"]}, cells)
                    self.assertIn(loc["x"], range(left, right))
                    self.assertEqual(loc["y"], north + group_depth)
                    cabinets = [prop for prop in machines if prop["instalacion"] == key]
                    self.assertEqual(len(cabinets), 10)
                    color = colors[(first + segment - 1) % len(colors)]
                    group_seats = [seat for seat in seats if seat["instalacion"] == key]
                    self.assertEqual(len(group_seats), 10)
                    for facing, stool_image, seat_y in (
                        ("trasera", "taburete-alto-frente", north - 1),
                        ("frontal", "taburete-alto-respaldo", north + group_depth),
                    ):
                        stools = [seat for seat in group_seats if seat["imagen"] == stool_image]
                        self.assertEqual(len(stools), 5)
                        self.assertEqual({seat["y"] for seat in stools}, {seat_y})
                        for seat in stools:
                            original_width, original_height = (32, 24) if facing == "trasera" else (30, 26)
                            self.assertEqual(seat["px"], original_width)
                            self.assertAlmostEqual(seat["altoPx"], original_height * 34 / 22, places=3)
                            self.assertEqual(seat["offsetY"], 8 if facing == "trasera" else -8)
                            self.assertEqual(self.world["walkable"][seat_y][seat["x"]], facing == "frontal")
                            if facing == "trasera":
                                seat_top = (seat_y + seat["fondo"]) * tile_size + seat["offsetY"] - seat["altoPx"]
                                self.assertLess(loc["placa"]["y"] * tile_size + 14, seat_top)
                        row = [cabinet for cabinet in cabinets if cabinet["imagen"].endswith(f"-{facing}")]
                        self.assertEqual(len(row), 5)
                        seat_centers = sorted((seat["x"] + seat["ancho"] / 2) * tile_size
                                              + seat.get("offsetX", 0) for seat in stools)
                        cabinet_centers = sorted((cabinet["x"] + cabinet["ancho"] / 2) * tile_size
                                                  + cabinet.get("offsetX", 0) for cabinet in row)
                        for seat_center, cabinet_center in zip(seat_centers, cabinet_centers):
                            self.assertLessEqual(abs(seat_center - cabinet_center), 2)
                        for cabinet in row:
                            self.assertEqual(cabinet["imagen"], f"slot-pantalla-doble-{color}-{facing}")
                            self.assertEqual(cabinet["y"], north)
                            width, height = cabinet["px"], cabinet["altoPx"]
                            start = ((cabinet["x"] + cabinet["ancho"] / 2) * tile_size
                                     - width / 2 + cabinet.get("offsetX", 0))
                            top = (north + cabinet["fondo"]) * tile_size + cabinet.get("offsetY", 0) - height
                            if facing == "trasera":
                                self.assertAlmostEqual(top, north * tile_size, delta=1.3)
                            else:
                                self.assertAlmostEqual(top + height, (north + group_depth) * tile_size, delta=1.3)
                            self.assertGreaterEqual(start, west * tile_size)
                            self.assertLessEqual(start + width, east * tile_size)
                            painted_rows[facing].append((start, top, start + width, top + height))

            rear = sorted(painted_rows["trasera"])
            front = sorted(painted_rows["frontal"])
            for back_cabinet, front_cabinet in zip(rear, front):
                self.assertAlmostEqual(back_cabinet[0] + back_cabinet[2], front_cabinet[0] + front_cabinet[2])
                self.assertGreater(back_cabinet[3], front_cabinet[1])
            for current, following in zip(front, front[1:]):
                gap = following[0] - current[2]
                self.assertGreaterEqual(gap, 0)
                self.assertLessEqual(gap, 6)

    def test_tables_are_numbered_by_pit_with_clear_access_for_dealers(self):
        locations = self.world["destinos"]
        self.assertEqual({key for key, loc in locations.items() if loc["tipo"] == "taula"},
                         {f"taula_{n}" for n in range(1, 21)})
        props = self.world["props"]
        seat_layouts = {
            "poquer": ["diagonal-derecha", "diagonal-izquierda",
                       "casi-perfil-derecha", "casi-perfil-izquierda",
                       "atras-derecha", "respaldo", "respaldo", "atras-izquierda"],
            "ruleta": ["respaldo", "respaldo", "respaldo",
                       "diagonal-izquierda", "casi-perfil-izquierda"],
            "blackjack": ["casi-perfil-derecha", "casi-perfil-izquierda",
                          "atras-derecha", "respaldo", "atras-izquierda"],
        }
        for pit in (1, 2):
            first = (pit - 1) * 10 + 1
            rows = [[locations[f"taula_{n}"] for n in range(start, start + 5)]
                    for start in (first, first + 5)]
            for tables in rows:
                self.assertEqual(len({t["y"] for t in tables}), 1)
                columns = [sorted({cell["x"] for cell in t["celdas"]}) for t in tables]
                self.assertEqual([len(column) for column in columns], [9] * 5)
                wall_x = self.world["gridCols"] - 1
                gap = wall_x - columns[-1][-1] - 1
                self.assertEqual(gap, 2)
                self.assertEqual([right[0] - left[-1] - 1 for left, right in zip(columns, columns[1:])],
                                 [gap] * 4)
                for table in tables:
                    game = table["juego"]
                    self.assertIn(game, seat_layouts)
                    self.assertEqual((table["pit"], table["places"]), (pit, len(seat_layouts[game])))
                    self.assertEqual(table["llocCrupier"], table["acceso"])
                    self.assertEqual(table["y"], min(cell["y"] for cell in table["celdas"]) - 1)
                    furniture = [p for p in props if p.get("instalacion") == table["id"]]
                    stools = [p for p in furniture if p["imagen"].startswith("taburete-")]
                    self.assertEqual(len(stools), table["places"])
                    self.assertCountEqual([p["imagen"].removeprefix("taburete-") for p in stools],
                                          seat_layouts[game])
                    table_sprites = [p for p in furniture if p not in stools]
                    self.assertEqual(len(table_sprites), 1)
                    sprite = table_sprites[0]
                    self.assertEqual(sprite["ancho"], 9)
                    self.assertEqual(sprite["imagen"], game)
                    if sprite["imagen"] == "poquer":
                        self.assertGreater(sprite["altoPx"], 105)

                    center_x = (sprite["x"] + sprite["ancho"] / 2) * 32
                    center_y = ((sprite["y"] + sprite["fondo"]) * 32 + sprite.get("offsetY", 0)
                                - sprite["altoPx"] / 2)
                    centers = []
                    for seat in stools:
                        direction = seat["imagen"].removeprefix("taburete-")
                        x = (seat["x"] + seat["ancho"] / 2) * 32 + seat.get("offsetX", 0)
                        y = ((seat["y"] + seat["fondo"]) * 32 + seat.get("offsetY", 0)
                             - seat["altoPx"] / 2)
                        centers.append((x, y))
                        if direction.endswith(("-derecha", "-izquierda")):
                            self.assertEqual(x < center_x, direction.endswith("-derecha"))
                        if game == "blackjack":
                            self.assertLessEqual(abs(x - center_x), 104)
                            self.assertGreater(y, center_y)
                            if direction == "respaldo":
                                self.assertEqual(x, center_x)
                        elif game == "ruleta":
                            self.assertGreaterEqual(x, center_x)
                            if direction == "respaldo":
                                self.assertGreater(y, center_y)
                            elif direction == "diagonal-izquierda":
                                self.assertLess(y, center_y)
                        elif direction.startswith("diagonal-"):
                            self.assertLess(y, center_y)
                        elif direction == "respaldo" or direction.startswith("atras-"):
                            self.assertGreater(y, center_y)
                    if game == "poquer":
                        self.assertEqual((table["x"] + 0.5) * 32, center_x)
                        for left_seat, right_seat in zip(centers, centers[1:]):
                            self.assertAlmostEqual(dist(left_seat, right_seat), 64, delta=3)
                    elif game == "ruleta":
                        front, right = centers[:3], centers[3:]
                        self.assertEqual(len({y for _, y in front}), 1)
                        self.assertEqual(len({x for x, _ in right}), 1)
                        around_bets = front + list(reversed(right))
                        for first_seat, next_seat in zip(around_bets, around_bets[1:]):
                            self.assertAlmostEqual(dist(first_seat, next_seat), 50, delta=2)
            supervisor = locations[f"supervisor_{pit}"]
            self.assertLess(max(cell["y"] for cell in rows[0][0]["celdas"]), supervisor["y"])
            self.assertLessEqual(supervisor["y"], rows[1][0]["y"])
            self.assertEqual(supervisor["x"], self.world["gridCols"] - 2)
            aisle = self.world["walkable"][supervisor["y"]]
            self.assertTrue(all(aisle[x] for x in range(rows[0][0]["x"], supervisor["x"] + 1)))

    def test_staff_rooms_and_customer_entrance_are_separate(self):
        grid = self.world["walkable"]
        width, height = self.world["gridCols"], self.world["gridRows"]
        self.assertEqual((width, height), (113, 54))
        self.assertEqual(len(self.world["floor"]), height)
        self.assertTrue(all(len(row) == width for row in self.world["floor"]))
        self.assertEqual(len(grid), height)
        self.assertTrue(all(len(row) == width for row in grid))
        openings = {(x, y) for y, row in enumerate(grid) for x, cell in enumerate(row)
                    if cell and (x in (0, width - 1) or y in (0, height - 1))}
        self.assertEqual(openings, {(x, 0) for x in range(51, 55)})
        locations = self.world["destinos"]
        self.assertEqual({key for key, loc in locations.items() if loc.get("inicio")},
                         {"descanso", "control_personal"})
        for key in ("descanso", "control_personal"):
            loc = locations[key]
            self.assertEqual(loc["tipo"], "personal")
            self.assertIn(loc["acceso"], loc["celdas"])
            self.assertGreater(loc["x"], width / 2)
            self.assertLess(loc["y"], height / 2)
        for category in ("seguretat", "supervisor"):
            self.assertEqual(sum(loc["tipo"] == category for loc in locations.values()), 2)
        self.assertEqual({key for key, loc in locations.items() if loc["tipo"] == "decoracion"},
                         {"bar", "caixa"})
        self.assertLess(locations["bar"]["x"], width / 2)
        self.assertGreater(locations["bar"]["y"], height / 2)

    def test_customer_passage_has_side_walls_and_a_wall_backed_cashier(self):
        floor = self.world["floor"]
        grid = self.world["walkable"]
        entrance = self.world["destinos"]["entrada"]
        left = min(cell["x"] for cell in entrance["celdas"])
        right = max(cell["x"] for cell in entrance["celdas"])
        end = max(cell["y"] for cell in entrance["celdas"])
        for y in range(end + 1):
            self.assertTrue(all(grid[y][left:right + 1]))
            for x in (left - 1, right + 1):
                self.assertEqual(floor[y][x], "pared")
                self.assertFalse(grid[y][x])
        self.assertTrue(all(grid[end + 1][left - 2:right + 3]))

        cashier = next(prop for prop in self.world["props"] if prop["imagen"] == "caja")
        x, y = cashier["x"], cashier["y"]
        self.assertEqual(x + cashier["ancho"], left - 1)
        self.assertTrue(all(tile == "pared" for tile in floor[y - 1][x:x + cashier["ancho"]]))
        for prop in self.world["props"]:
            if prop["imagen"] == "mostrador-bar":
                self.assertFalse(prop["y"] <= end and x <= prop["x"] <= right + 1)

    def test_counts_open_id_prefixes(self):
        plan = read_json(DOCS / "casino-plan.ejemplo.json")
        first = export_routes(plan, self.world)["franjas"][0]
        self.assertEqual(first["abiertas"], [f"taula_{n}" for n in range(1, 9)]
                         + [f"grup_{n}" for n in range(1, 11)])
        plan["franjas"][0]["grups"] = 26
        with self.assertRaisesRegex(ValueError, "grups"):
            export_routes(plan, self.world)

    def test_both_plans_have_reachable_routes(self):
        for variant in ("ejemplo", "turno-corto"):
            result = export_routes(read_json(DOCS / f"casino-plan.{variant}.json"), self.world)
            self.assertEqual(result["mapa"], "casino")
            for frame in result["franjas"]:
                for route in frame["rutas"]:
                    self.assertIsNotNone(route["distancia"], (frame["id"], route["empleado"]))
