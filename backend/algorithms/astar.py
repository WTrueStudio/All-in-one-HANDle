"""A* con movimientos ortogonales de coste 1 sobre grid[y][x]."""

from heapq import heappop, heappush

Point = tuple[int, int]


def is_walkable(grid: list[list[bool]], point: Point) -> bool:
    x, y = point
    return 0 <= y < len(grid) and 0 <= x < len(grid[y]) and grid[y][x]


def reconstruct_path(goal: Point, parents: dict[Point, Point | None]) -> list[Point]:
    path = []
    current: Point | None = goal
    while current is not None:
        path.append(current)
        current = parents[current]
    return path[::-1]


def AStarSearch(grid: list[list[bool]], start: Point, goal: Point) -> list[Point] | None:
    """Devuelve el camino con ambos extremos, o None si no hay ruta."""
    if not is_walkable(grid, start) or not is_walkable(grid, goal):
        return None

    def h(point: Point) -> int:
        # Distancia Manhattan: pasos que faltarían sin obstáculos.
        return abs(point[0] - goal[0]) + abs(point[1] - goal[1])

    # Cada entrada tiene (f, g, casilla), con f(n) = g(n) + h(n).
    frontier = [(h(start), 0, start)]
    best_g = {start: 0}
    parents: dict[Point, Point | None] = {start: None}

    while frontier:
        _, g, candidate = heappop(frontier)
        if g != best_g[candidate]:
            # Ya se encontró un recorrido más corto hasta esta casilla.
            continue
        if candidate == goal:
            return reconstruct_path(goal, parents)

        x, y = candidate
        next_g = g + 1
        for neighbor in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if not is_walkable(grid, neighbor):
                continue
            if neighbor not in best_g or next_g < best_g[neighbor]:
                best_g[neighbor] = next_g
                parents[neighbor] = candidate
                f = next_g + h(neighbor)
                heappush(frontier, (f, next_g, neighbor))

    return None
