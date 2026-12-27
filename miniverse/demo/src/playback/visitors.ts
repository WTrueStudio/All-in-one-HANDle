import { entranceFocus, routeToSeat, walkerAt, walkingSteps } from '../people/walking';
import { loadVisitorSheets, VISITOR_CHARACTERS } from '../people/characters';
import timing from '../casinoTiming.json';
import type { VisitorTimeline } from './plan';
import type { Furniture } from '../scene/layout';
import type { CasinoScene } from '../scene/render';

export async function prepareDayVisitors(
  { clientes, asientosClientes }: VisitorTimeline, seats: Furniture[],
) {
  const { tileSize } = timing;
  const sheets = await loadVisitorSheets();
  const seatMap = new Map(seats.map(seat => [seat.index, seat]));
  const routes = new Map<number, {
    seat: Furniture;
    entrance: ReturnType<typeof walkingSteps>;
    exit: ReturnType<typeof walkingSteps>;
    length: number;
  }>();
  for (const [key, tiles] of Object.entries(asientosClientes)) {
    const index = Number(key);
    const seat = seatMap.get(index);
    if (!seat || !tiles.length) throw new Error(`Asiento de cliente inválido (${index}).`);
    const points = routeToSeat(tiles.map(([x, y]) => ({ x, y })), seat);
    const entrance = walkingSteps(points);
    routes.set(index, { seat, entrance, exit: walkingSteps([...points].reverse()),
      length: entrance[entrance.length - 1].end });
  }
  const visitors = clientes.map((client, index) => {
    const route = routes.get(client.asiento);
    if (!route) throw new Error(`Falta la ruta del cliente ${client.id}.`);
    const sprite = VISITOR_CHARACTERS[index % VISITOR_CHARACTERS.length];
    return { client, route, index, ...sheets.get(sprite)! };
  });

  const earlySteps = visitors.slice(0, 5).flatMap(({ route }) => route.entrance);
  return {
    focus: entranceFocus(earlySteps, 4),
    update(scene: CasinoScene, minute: number, stepsPerSecond: number, dayEnd: number) {
      const pixelsPerMinute = stepsPerSecond * tileSize / timing.minutesPerSecond;
      scene.seconds = minute / timing.minutesPerSecond;
      scene.clearSeats();
      scene.walkers = [];
      let inside = 0;
      for (const visitor of visitors) {
        const { client, route, walking } = visitor;
        const { llegada, sentado, seLevanta, salida } = client;
        const walkMinutes = route.length / pixelsPerMinute;
        const entranceStart = Math.min(llegada, sentado - walkMinutes);
        const exitEnd = Math.max(salida, seLevanta + walkMinutes);
        if (minute < entranceStart || minute >= Math.min(exitEnd, dayEnd)) continue;
        if (minute >= sentado && minute < seLevanta) {
          scene.sit(route.seat, visitor.seated, visitor.index, sentado / timing.minutesPerSecond);
          inside++;
          continue;
        }
        let start = entranceStart;
        let end = sentado;
        let steps = route.entrance;
        if (minute >= seLevanta) {
          start = seLevanta;
          end = exitEnd;
          steps = route.exit;
        }
        // Any slack becomes a pause in the aisle, away from the stool or doorway.
        const waitAt = Math.max(0, route.length - 2 * tileSize);
        const fromStart = (minute - start) * pixelsPerMinute;
        const toFinish = route.length - (end - minute) * pixelsPerMinute;
        const waiting = fromStart >= waitAt && toFinish < waitAt;
        const distance = Math.max(toFinish, Math.min(fromStart, waitAt));
        let seconds = distance / pixelsPerMinute / timing.minutesPerSecond;
        if (waiting) seconds = (minute - start) / timing.minutesPerSecond;
        const walker = walkerAt(steps, distance, seconds, walking, waiting);
        scene.walkers.push(walker);
        if (walker.y >= 0) inside++;
      }
      scene.walkers.sort((a, b) => a.y - b.y);
      return inside;
    },
  };
}

export type DayVisitors = Awaited<ReturnType<typeof prepareDayVisitors>>;
