import { loadVisitorSheets, walkerAt, walkingSteps } from './arrivalPreview';
import { VISITOR_CHARACTERS } from './casinoCharacters';

export type VisitorTimeline = {
  clientes: {
    id: string;
    llegada: number;
    sentado: number;
    seLevanta: number;
    salida: number;
    asiento: number;
  }[];
  asientosClientes: Record<number, [number, number][]>;
};

type Seat = { index: number; left: number; px: number; bottom: number };

export async function prepareDayVisitors<T extends Seat>(
  { clientes, asientosClientes }: VisitorTimeline, seats: T[],
  basePath: string, scale: number, tileSize: number,
) {
  const sheets = await loadVisitorSheets(basePath, scale);
  const seatMap = new Map(seats.map(seat => [seat.index, seat]));
  const routes = new Map<number, {
    seat: T;
    entrance: ReturnType<typeof walkingSteps>;
    exit: ReturnType<typeof walkingSteps>;
  }>();
  for (const [key, tiles] of Object.entries(asientosClientes)) {
    const index = Number(key);
    const seat = seatMap.get(index);
    if (!seat || !tiles.length) throw new Error(`Asiento de cliente inválido (${index}).`);
    const points = tiles.map(([x, y]) => ({ x: (x + 0.5) * tileSize, y: (y + 0.5) * tileSize }));
    points.unshift({ x: points[0].x, y: -tileSize / 2 });
    points.push({ x: seat.left + seat.px / 2, y: seat.bottom });
    routes.set(index, { seat, entrance: walkingSteps(points), exit: walkingSteps([...points].reverse()) });
  }
  const visitors = clientes.map((client, index) => {
    const route = routes.get(client.asiento);
    if (!route) throw new Error(`Falta la ruta del cliente ${client.id}.`);
    const sprite = VISITOR_CHARACTERS[index % VISITOR_CHARACTERS.length];
    return { client, route, index, ...sheets.get(sprite)! };
  });

  const earlySteps = visitors.slice(0, 5).flatMap(({ route }) => route.entrance);
  const left = Math.min(...earlySteps.map(step => step.to.x)) - tileSize * 4;
  const right = Math.max(...earlySteps.map(step => step.to.x)) + tileSize * 4;
  const bottom = Math.max(...earlySteps.map(step => step.to.y)) + tileSize * 1.5;

  return {
    focus: { x: (left + right) / 2, y: bottom / 2, width: right - left, height: bottom },
    at(minute: number, minutesPerSecond: number) {
      const walkers: ReturnType<typeof walkerAt>[] = [];
      const seatedVisitors: typeof visitors = [];
      for (const visitor of visitors) {
        const { client, route, walking } = visitor;
        const { llegada, sentado, seLevanta, salida } = client;
        if (minute < llegada || minute >= salida) continue;
        if (minute >= sentado && minute < seLevanta) {
          seatedVisitors.push(visitor);
          continue;
        }
        const leaving = minute >= seLevanta;
        const start = leaving ? seLevanta : llegada;
        const end = leaving ? salida : sentado;
        const steps = leaving ? route.exit : route.entrance;
        const length = steps[steps.length - 1].end;
        walkers.push(walkerAt(steps, (minute - start) / (end - start) * length,
          (minute - start) / minutesPerSecond, walking));
      }
      return { seatedVisitors, walkers: walkers.sort((a, b) => a.y - b.y) };
    },
  };
}
