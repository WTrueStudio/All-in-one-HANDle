import unittest
from math import dist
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
            self.assertLess(rows[0][0]["x"], supervisor["x"])
            self.assertLess(supervisor["x"], rows[0][-1]["x"])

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

    def test_both_compact_plans_have_reachable_routes(self):
        for variant in ("ejemplo", "turno-corto"):
            result = export_routes(read_json(DOCS / f"casino-plan.{variant}.json"), self.world)
            self.assertEqual(result["mapa"], "casino")
            for frame in result["franjas"]:
                for route in frame["rutas"]:
                    self.assertIsNotNone(route["distancia"], (frame["id"], route["empleado"]))
