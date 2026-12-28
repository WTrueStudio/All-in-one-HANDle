import { entranceFocus, routeToSeat, walkerAt, walkingSteps, type Step } from '../people/walking';
import { VISITOR_CHARACTERS, type VisitorSheets } from '../people/characters';
import timing from '../casinoTiming.json';
import type { Furniture } from '../scene/layout';
import type { CasinoScene } from '../scene/render';
import type { VisitorTimeline } from './plan';
import type { Schedule } from './schedule';

type SeatRoute = {
  seat: Furniture;
  entrance: Step[];
  exit: Step[];
  length: number;
  walkMinutes: number;
  waitAt: number;
};

type VisitorScene = Pick<CasinoScene, 'seconds' | 'walkers' | 'clearSeats' | 'sit'>;

function buildSeatRoutes(paths: VisitorTimeline['asientosClientes'], seats: Furniture[], pixelsPerMinute: number) {
  const seatMap = new Map(seats.map(seat => [seat.index, seat]));
  const routes = new Map<number, SeatRoute>();
  for (const [key, tiles] of Object.entries(paths)) {
    const index = Number(key);
    const seat = seatMap.get(index);
    if (!seat || !tiles.length) throw new Error(`Asiento de cliente inválido (${index}).`);
    const points = routeToSeat(tiles.map(([x, y]) => ({ x, y })), seat);
    const entrance = walkingSteps(points);
    const length = entrance[entrance.length - 1].end;
    routes.set(index, {
      seat, entrance, exit: walkingSteps([...points].reverse()), length,
      walkMinutes: length / pixelsPerMinute,
      waitAt: Math.max(0, length - 2 * timing.tileSize),
    });
  }
  return routes;
}

export function prepareDayVisitors(
  { clientes = [], asientosClientes = {} }: Partial<VisitorTimeline>,
  seats: Furniture[],
  { stepsPerSecond, duration }: Pick<Schedule, 'stepsPerSecond' | 'duration'>,
  sheets: ReadonlyMap<string, VisitorSheets>,
) {
  const pixelsPerMinute = stepsPerSecond * timing.tileSize / timing.minutesPerSecond;
  const routes = buildSeatRoutes(asientosClientes, seats, pixelsPerMinute);
  const visitors = clientes.map((client, index) => {
    const route = routes.get(client.asiento);
    if (!route) throw new Error(`Falta la ruta del cliente ${client.id}.`);
    const sprite = VISITOR_CHARACTERS[index % VISITOR_CHARACTERS.length];
    const entranceStart = Math.min(client.llegada, client.sentado - route.walkMinutes);
    const exitEnd = Math.max(client.salida, client.seLevanta + route.walkMinutes);
    return { client, route, index, entranceStart, exitEnd, ...sheets.get(sprite)! };
  });

  function walk(visitor: typeof visitors[number], minute: number) {
    const { client, route, walking, entranceStart, exitEnd } = visitor;
    let start = entranceStart;
    let end = client.sentado;
    let steps = route.entrance;
    if (minute >= client.seLevanta) {
      start = client.seLevanta;
      end = exitEnd;
      steps = route.exit;
    }

    // Wait in the aisle when the plan allows more time than the walk needs.
    const fromStart = (minute - start) * pixelsPerMinute;
    const toFinish = route.length - (end - minute) * pixelsPerMinute;
    const waiting = fromStart >= route.waitAt && toFinish < route.waitAt;
    const distance = Math.max(toFinish, Math.min(fromStart, route.waitAt));
    let seconds = distance / pixelsPerMinute / timing.minutesPerSecond;
    if (waiting) seconds = (minute - start) / timing.minutesPerSecond;
    return walkerAt(steps, distance, seconds, walking, waiting);
  }

  // Keep the plan order even when seeking backwards or skipping several hours.
  let activeHour = -1;
  let active: typeof visitors = [];
  const earlySteps = visitors.slice(0, 5).flatMap(({ route }) => route.entrance);
  return {
    focus: entranceFocus(earlySteps, 4),
    update(scene: VisitorScene, minute: number) {
      const hour = Math.floor(minute / 60);
      if (hour !== activeHour) {
        activeHour = hour;
        const hourStart = hour * 60;
        const hourEnd = hourStart + 60;
        active = visitors.filter(v => v.entranceStart < hourEnd && v.exitEnd > hourStart);
      }
      scene.seconds = minute / timing.minutesPerSecond;
      scene.clearSeats();
      scene.walkers.length = 0;
      if (minute >= duration) return 0;
      let inside = 0;
      for (const visitor of active) {
        if (minute < visitor.entranceStart || minute >= visitor.exitEnd) continue;
        const { sentado, seLevanta } = visitor.client;
        if (minute >= sentado && minute < seLevanta) {
          scene.sit(visitor.route.seat, visitor.seated, visitor.index, sentado / timing.minutesPerSecond);
          inside++;
          continue;
        }
        const walker = walk(visitor, minute);
        scene.walkers.push(walker);
        if (walker.y >= 0) inside++;
      }
      scene.walkers.sort((a, b) => a.y - b.y);
      return inside;
    },
  };
}

export type DayVisitors = ReturnType<typeof prepareDayVisitors>;
