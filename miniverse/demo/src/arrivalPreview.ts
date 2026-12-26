import { Pathfinder, SpriteSheet } from './engine';
import { casinoSeatedCharacter, casinoWalkingCharacter, selectCasinoVisitors, VISITOR_CHARACTERS } from './casinoCharacters';
import timing from './casinoTiming.json';

type Point = { x: number; y: number };
type Seat = Point & { instalacion?: string; left: number; bottom: number; px: number };
type Step = { from: Point; to: Point; end: number; length: number; animation: string };
type Arrival<T> = {
  seat: T;
  entersAt: number;
  sitsAt: number;
  table: boolean;
  steps: Step[];
};
type Walker = Point & { sheet: SpriteSheet; animation: string; frame: number };

const DURATION = 30;
// Walk to the nearest aisle tile; the front machine stools share that walkable row.
const SCHEDULE = [
  { time: 0.7, id: 'taula_1', seat: [58, 13], approach: [58, 14] },
  { time: 2.5, id: 'taula_7', seat: [74, 19], approach: [74, 20] },
  { time: 4.1, id: 'grup_5', seat: [49, 10], approach: [49, 9] },
  { time: 6.1, id: 'taula_1', seat: [59, 10], approach: [58, 9] },
  { time: 7.7, id: 'taula_6', seat: [61, 19], approach: [61, 20] },
  { time: 9.8, id: 'grup_10', seat: [49, 25], approach: [49, 25] },
  { time: 11.7, id: 'taula_6', seat: [63, 19], approach: [63, 20] },
  { time: 13.5, id: 'taula_7', seat: [72, 19], approach: [72, 20] },
  { time: 15.4, id: 'grup_5', seat: [49, 16], approach: [49, 16] },
  { time: 17.4, id: 'taula_1', seat: [65, 12], approach: [66, 12] },
  { time: 19.3, id: 'grup_10', seat: [47, 19], approach: [47, 18] },
  { time: 21.4, id: 'taula_1', seat: [60, 13], approach: [60, 14] },
  { time: 23.1, id: 'grup_5', seat: [43, 10], approach: [43, 9] },
  { time: 25.5, id: 'grup_5', seat: [47, 10], approach: [47, 9] },
] as const;

export function walkingSteps(points: Point[]): Step[] {
  let end = 0;
  return points.slice(1).map((to, index) => {
    const from = points[index];
    const dx = to.x - from.x;
    const dy = to.y - from.y;
    const length = Math.hypot(dx, dy);
    end += length;
    const direction = Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? 'right' : 'left') : (dy > 0 ? 'down' : 'up');
    return { from, to, end, length, animation: `walk_${direction}` };
  }).filter(step => step.length > 0);
}

export function walkerAt(steps: Step[], distance: number, seconds: number, walking: SpriteSheet): Walker {
  const step = steps.find(step => distance < step.end) ?? steps[steps.length - 1];
  const progress = Math.min(1, 1 - (step.end - distance) / step.length);
  const { animation, from, to } = step;
  const frame = Math.floor(seconds / walking.config.animations[animation].speed);
  return {
    x: from.x + (to.x - from.x) * progress,
    y: from.y + (to.y - from.y) * progress,
    sheet: walking,
    animation,
    frame,
  };
}

export function planArrivals<T extends Seat>(
  seats: T[], grid: boolean[][], entrance: Point, tileWidth: number, tileHeight: number,
) {
  const pathfinder = new Pathfinder(grid);
  const speed = timing.stepsPerSecond * tileWidth;
  const lobbyExit = entrance.y + 3;
  const reserved = new Set<T>();
  const guests: Arrival<T>[] = SCHEDULE.map(spec => {
    const [seatX, seatY] = spec.seat;
    const [approachX, approachY] = spec.approach;
    const seat = seats.find(item => item.instalacion === spec.id && item.x === seatX && item.y === seatY);
    if (!seat || reserved.has(seat)) throw new Error(`Asiento de llegadas inválido en ${spec.id}.`);
    reserved.add(seat);
    const table = spec.id.startsWith('taula_');
    const lane = entrance.x + Number(table);
    // Let each guest cross the vestibule before branching towards the floor.
    const doorway = pathfinder.findPath(lane, 0, lane, lobbyExit);
    const hall = pathfinder.findPath(lane, lobbyExit, approachX, approachY);
    if (!doorway.length || !hall.length) {
      throw new Error(`No hay recorrido desde la entrada hasta ${spec.id}.`);
    }
    const tiles = [...doorway, ...hall.slice(1)];
    const points = [
      { x: (lane + 0.5) * tileWidth, y: -tileHeight / 2 },
      ...tiles.map(tile => ({ x: (tile.x + 0.5) * tileWidth, y: (tile.y + 0.5) * tileHeight })),
      { x: seat.left + seat.px / 2, y: seat.bottom },
    ];
    const steps = walkingSteps(points);
    const end = steps[steps.length - 1].end;
    const sitsAt = spec.time + end / speed;
    if (sitsAt > DURATION) throw new Error(`El recorrido de ${spec.id} supera los ${DURATION} segundos.`);
    return { seat, entersAt: spec.time, sitsAt, table, steps };
  });
  const points = guests.flatMap(guest => guest.steps.map(step => step.to));
  const left = Math.min(...points.map(point => point.x)) - tileWidth * 2.5;
  const right = Math.max(...points.map(point => point.x)) + tileWidth * 2.5;
  const bottom = Math.max(...points.map(point => point.y)) + tileHeight * 1.5;
  return {
    guests,
    speed,
    focus: { x: (left + right) / 2, y: bottom / 2, width: right - left, height: bottom },
  };
}

export async function loadVisitorSheets(basePath: string, scale: number) {
  return new Map(await Promise.all(
    VISITOR_CHARACTERS.map(async character => {
      const walking = new SpriteSheet(casinoWalkingCharacter(character, scale));
      const seated = new SpriteSheet(casinoSeatedCharacter(character, scale));
      await Promise.all([walking.load(basePath), seated.load(basePath)]);
      if (!walking.getImage('walk') || !seated.getImage('seated')) {
        throw new Error(`Faltan sprites de ${character} para reproducir las llegadas.`);
      }
      return [character, { walking, seated }] as const;
    }),
  ));
}

export async function prepareArrivals<T extends Seat>(
  plan: ReturnType<typeof planArrivals<T>>,
  { basePath, scale, startButton, statusBar, resetSeats, sit }: {
    basePath: string;
    scale: number;
    startButton: HTMLButtonElement;
    statusBar: HTMLElement;
    resetSeats(): void;
    sit(seat: T, sheet: SpriteSheet, index: number): void;
  },
) {
  const { guests, speed } = plan;
  const sheets = await loadVisitorSheets(basePath, scale);
  let startedAt: number | undefined;
  let seatedTables = 0;
  let seatedMachines = 0;
  let walkers: Walker[] = [];
  let cast: { guest: Arrival<T>; walking: SpriteSheet; seated: SpriteSheet }[] = [];
  const settled = new Set<T>();

  function showStatus(time: number) {
    const entered = settled.size + walkers.filter(walker => walker.y >= 0).length;
    const status = `${Math.floor(time)} / ${DURATION} s · ${entered} de ${guests.length} dentro · ${seatedTables} en mesas · ${seatedMachines} en máquinas`;
    if (statusBar.textContent !== status) statusBar.textContent = status;
  }

  function start() {
    const visitors = selectCasinoVisitors(guests.length);
    cast = guests.map((guest, index) => ({ guest, ...sheets.get(visitors[index])! }));
    resetSeats();
    settled.clear();
    walkers = [];
    seatedTables = 0;
    seatedMachines = 0;
    startedAt = performance.now();
    startButton.textContent = 'Llegadas en curso';
    startButton.disabled = true;
    showStatus(0);
  }
  startButton.addEventListener('click', start);
  showStatus(0);

  function advance() {
    if (startedAt === undefined) return;
    const elapsed = Math.min(DURATION, (performance.now() - startedAt) / 1000);
    walkers = [];
    cast.forEach(({ guest, walking, seated }, index) => {
      if (settled.has(guest.seat) || elapsed < guest.entersAt) return;
      if (elapsed >= guest.sitsAt) {
        sit(guest.seat, seated, index);
        settled.add(guest.seat);
        if (guest.table) seatedTables++;
        else seatedMachines++;
        return;
      }
      const travelTime = elapsed - guest.entersAt;
      const distance = travelTime * speed;
      walkers.push(walkerAt(guest.steps, distance, travelTime, walking));
    });
    walkers.sort((a, b) => a.y - b.y);
    showStatus(elapsed);
    if (elapsed >= DURATION) {
      startedAt = undefined;
      startButton.textContent = 'Repetir llegadas';
      startButton.disabled = false;
    }
  }

  return { start, advance, get walkers() { return walkers; } };
}
