import { Pathfinder, SpriteSheet, createStandardSpriteConfig } from '@miniverse/core';
import { seatedCharacter } from './seatedPreview';

type Point = { x: number; y: number };
type Seat = Point & { instalacion?: string; left: number; bottom: number; px: number };
type Step = { from: Point; to: Point; end: number; length: number; animation: string };
type Arrival<T> = {
  seat: T;
  character: string;
  entersAt: number;
  sitsAt: number;
  table: boolean;
  steps: Step[];
};
type Walker = Point & { sheet: SpriteSheet; animation: string; frame: number };

const DURATION = 30;
// Tile coordinates refer to the current Casino map. Approach tiles lie in the aisle.
const SCHEDULE = [
  { time: 0.7, character: 'dexter', id: 'taula_1', seat: [58, 13], approach: [58, 14] },
  { time: 2.5, character: 'rio', id: 'taula_7', seat: [74, 19], approach: [74, 20] },
  { time: 4.1, character: 'rio', id: 'grup_5', seat: [49, 10], approach: [49, 9] },
  { time: 6.1, character: 'nova', id: 'taula_1', seat: [59, 10], approach: [58, 9] },
  { time: 7.7, character: 'rio', id: 'taula_6', seat: [61, 19], approach: [61, 20] },
  { time: 9.8, character: 'nova', id: 'grup_10', seat: [49, 25], approach: [49, 26] },
  { time: 11.7, character: 'morty', id: 'taula_6', seat: [63, 19], approach: [63, 20] },
  { time: 13.5, character: 'dexter', id: 'taula_7', seat: [72, 19], approach: [72, 20] },
  { time: 15.4, character: 'morty', id: 'grup_5', seat: [49, 16], approach: [49, 17] },
  { time: 17.4, character: 'morty', id: 'taula_1', seat: [65, 12], approach: [66, 12] },
  { time: 19.3, character: 'dexter', id: 'grup_10', seat: [47, 19], approach: [47, 18] },
  { time: 21.4, character: 'nova', id: 'taula_1', seat: [60, 13], approach: [60, 14] },
  { time: 23.1, character: 'rio', id: 'grup_5', seat: [43, 10], approach: [43, 9] },
  { time: 25.8, character: 'nova', id: 'grup_5', seat: [47, 10], approach: [47, 9] },
] as const;

export function planArrivals<T extends Seat>(
  seats: T[], grid: boolean[][], entrance: Point, tileWidth: number, tileHeight: number,
) {
  const pathfinder = new Pathfinder(grid);
  const speed = 4.5 * tileWidth;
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
    let end = 0;
    const steps = points.slice(1).map((to, index) => {
      const from = points[index];
      const dx = to.x - from.x;
      const dy = to.y - from.y;
      const length = Math.hypot(dx, dy);
      end += length;
      const direction = Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? 'right' : 'left') : (dy > 0 ? 'down' : 'up');
      return { from, to, end, length, animation: `walk_${direction}` };
    }).filter(step => step.length > 0);
    const sitsAt = spec.time + end / speed;
    if (sitsAt > DURATION) throw new Error(`El recorrido de ${spec.id} supera los ${DURATION} segundos.`);
    return { seat, character: spec.character, entersAt: spec.time, sitsAt, table, steps };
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
  const sheets = new Map(await Promise.all(
    [...new Set(guests.map(guest => guest.character))].map(async character => {
      const walking = new SpriteSheet({ ...createStandardSpriteConfig(character), renderScale: scale });
      const seated = new SpriteSheet(seatedCharacter(character, scale));
      await Promise.all([walking.load(basePath), seated.load(basePath)]);
      if (!walking.getImage('walk') || !seated.getImage('seated')) {
        throw new Error(`Faltan sprites de ${character} para la prueba de llegadas.`);
      }
      return [character, { walking, seated }] as const;
    }),
  ));
  let startedAt: number | undefined;
  let seatedTables = 0;
  let seatedMachines = 0;
  let walkers: Walker[] = [];
  const settled = new Set<T>();

  function showStatus(time: number) {
    const entered = settled.size + walkers.filter(walker => walker.y >= 0).length;
    const status = `${Math.floor(time)} / ${DURATION} s · ${entered} de ${guests.length} dentro · ${seatedTables} en mesas · ${seatedMachines} en máquinas`;
    if (statusBar.textContent !== status) statusBar.textContent = status;
  }

  startButton.addEventListener('click', () => {
    resetSeats();
    settled.clear();
    walkers = [];
    seatedTables = 0;
    seatedMachines = 0;
    startedAt = performance.now();
    startButton.textContent = 'Llegadas en curso';
    startButton.disabled = true;
    showStatus(0);
  });
  showStatus(0);

  function advance() {
    if (startedAt === undefined) return;
    const elapsed = Math.min(DURATION, (performance.now() - startedAt) / 1000);
    walkers = [];
    guests.forEach((guest, index) => {
      if (settled.has(guest.seat) || elapsed < guest.entersAt) return;
      const { walking, seated } = sheets.get(guest.character)!;
      if (elapsed >= guest.sitsAt) {
        sit(guest.seat, seated, index);
        settled.add(guest.seat);
        if (guest.table) seatedTables++;
        else seatedMachines++;
        return;
      }
      const travelTime = elapsed - guest.entersAt;
      const distance = travelTime * speed;
      const step = guest.steps.find(step => distance < step.end) ?? guest.steps[guest.steps.length - 1];
      const progress = Math.min(1, 1 - (step.end - distance) / step.length);
      const { animation, from, to } = step;
      const frame = Math.floor(travelTime / walking.config.animations[animation].speed);
      walkers.push({
        x: from.x + (to.x - from.x) * progress,
        y: from.y + (to.y - from.y) * progress,
        sheet: walking,
        animation,
        frame,
      });
    });
    walkers.sort((a, b) => a.y - b.y);
    showStatus(elapsed);
    if (elapsed >= DURATION) {
      startedAt = undefined;
      startButton.textContent = 'Repetir llegadas';
      startButton.disabled = false;
    }
  }

  return { advance, get walkers() { return walkers; } };
}
