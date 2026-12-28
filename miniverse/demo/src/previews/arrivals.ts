import type { Casino } from '../casino';
import { Pathfinder } from '../engine/Pathfinder';
import { loadVisitorSheets, selectCasinoVisitors, type VisitorSheets } from '../people/characters';
import { entranceFocus, routeToSeat, walkerAt, walkingSteps } from '../people/walking';
import type { Point } from '../scene/world';
import type { Furniture } from '../scene/layout';
import timing from '../casinoTiming.json';

type Arrival = {
  seat: Furniture;
  entersAt: number;
  sitsAt: number;
  table: boolean;
  steps: ReturnType<typeof walkingSteps>;
};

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

function planArrivals(seats: Furniture[], grid: boolean[][], entrance: Point) {
  const size = timing.tileSize;
  const pathfinder = new Pathfinder(grid);
  const speed = timing.stepsPerSecond * size;
  const lobbyExit = entrance.y + 3;
  const reserved = new Set<Furniture>();
  const guests: Arrival[] = [];
  for (const spec of SCHEDULE) {
    const [seatX, seatY] = spec.seat;
    const [approachX, approachY] = spec.approach;
    const seat = seats.find(item => item.instalacion === spec.id && item.x === seatX && item.y === seatY);
    if (!seat || reserved.has(seat)) throw new Error(`Asiento de llegadas inválido en ${spec.id}.`);
    reserved.add(seat);
    const table = spec.id.startsWith('taula_');
    let lane = entrance.x;
    if (table) lane++;
    // Let each guest cross the vestibule before branching towards the floor.
    const doorway = pathfinder.findPath(lane, 0, lane, lobbyExit);
    const hall = pathfinder.findPath(lane, lobbyExit, approachX, approachY);
    if (!doorway.length || !hall.length) {
      throw new Error(`No hay recorrido desde la entrada hasta ${spec.id}.`);
    }
    const points = routeToSeat([...doorway, ...hall.slice(1)], seat);
    const steps = walkingSteps(points);
    const end = steps[steps.length - 1].end;
    const sitsAt = spec.time + end / speed;
    if (sitsAt > DURATION) throw new Error(`El recorrido de ${spec.id} supera los ${DURATION} segundos.`);
    guests.push({ seat, entersAt: spec.time, sitsAt, table, steps });
  }
  const focus = entranceFocus(guests.flatMap(guest => guest.steps), 2.5);
  return { guests, speed, focus };
}

export async function startArrivalPreview(casino: Casino) {
  const { renderer, scene, camera, world, layout, statusBar } = casino;
  const { guests, speed, focus } = planArrivals(layout.seats, world.walkable, world.destinos.entrada);
  const sheets = await loadVisitorSheets();
  camera.initialFocus(focus);
  for (const { seat } of guests) {
    if (seat.instalacion) scene.opened.add(seat.instalacion);
  }
  const startButton = document.createElement('button');
  startButton.className = 'casino-primary';
  document.querySelector('.casino-actions')!.append(startButton);
  let startedAt: number | undefined;
  let seatedTables = 0;
  let seatedMachines = 0;
  let cast: (Arrival & VisitorSheets)[] = [];
  const settled = new Set<Furniture>();

  function showStatus(time: number) {
    const entered = settled.size + scene.walkers.filter(walker => walker.y >= 0).length;
    const status = `${Math.floor(time)} / ${DURATION} s · ${entered} de ${guests.length} dentro · ${seatedTables} en mesas · ${seatedMachines} en máquinas`;
    if (statusBar.textContent !== status) statusBar.textContent = status;
  }

  function start() {
    const visitors = selectCasinoVisitors(guests.length);
    cast = [];
    for (const [index, guest] of guests.entries()) {
      const character = sheets.get(visitors[index])!;
      cast.push({ ...guest, ...character });
    }
    scene.clearSeats();
    settled.clear();
    scene.walkers = [];
    seatedTables = 0;
    seatedMachines = 0;
    startedAt = performance.now();
    startButton.textContent = 'Llegadas en curso';
    startButton.disabled = true;
    showStatus(0);
  }
  startButton.addEventListener('click', start);
  start();

  function advance(_ctx: CanvasRenderingContext2D, delta: number) {
    scene.seconds += delta;
    if (startedAt === undefined) return;
    const elapsed = Math.min(DURATION, (performance.now() - startedAt) / 1000);
    scene.walkers = [];
    for (const [index, guest] of cast.entries()) {
      if (settled.has(guest.seat) || elapsed < guest.entersAt) continue;
      if (elapsed >= guest.sitsAt) {
        scene.sit(guest.seat, guest.seated, index);
        settled.add(guest.seat);
        if (guest.table) seatedTables++;
        else seatedMachines++;
        continue;
      }
      const travelTime = elapsed - guest.entersAt;
      const distance = travelTime * speed;
      scene.walkers.push(walkerAt(guest.steps, distance, travelTime, guest.walking));
    }
    scene.walkers.sort((a, b) => a.y - b.y);
    showStatus(elapsed);
    if (elapsed >= DURATION) {
      startedAt = undefined;
      startButton.textContent = 'Repetir llegadas';
      startButton.disabled = false;
    }
  }

  renderer.addLayer({ order: 2, render: advance });
}
