import type { Staff } from '../people/staff';
import type { Workstation } from '../engine/Citizen';
import timing from '../casinoTiming.json';
import type { Frame, Playback } from './plan';

export const MINUTES_PER_DAY = 24 * 60;

function readHours(label: string) {
  const match = /^(\d{2}):(\d{2})\s*[-–]\s*(\d{2}):(\d{2})$/.exec(label.trim());
  if (!match) return undefined;
  const [startHour, startMinute, endHour, endMinute] = match.slice(1).map(Number);
  if (startHour >= 24 || startMinute >= 60 || endHour > 24 || endMinute >= 60
      || (endHour === 24 && endMinute > 0)) return undefined;
  return { start: startHour * 60 + startMinute, end: endHour * 60 + endMinute };
}

function getSchedule(frames: Frame[]) {
  const hours = frames.map(frame => readHours(frame.id));
  if (!hours.every(range => range !== undefined)) {
    return {
      startMinute: undefined,
      ranges: frames.map((_, index) => ({ start: index * 60, end: (index + 1) * 60 })),
    };
  }

  const startMinute = hours[0].start;
  let previousStart = startMinute;
  let previousEnd = startMinute;
  let dayOffset = 0;
  const ranges = [];
  for (const range of hours) {
    if (range.start < previousStart) dayOffset += MINUTES_PER_DAY;
    previousStart = range.start;
    const start = range.start + dayOffset;
    let end = range.end + dayOffset;
    if (range.end <= range.start) end += MINUTES_PER_DAY;
    if (start < previousEnd) throw new Error('Las franjas del plan se solapan.');
    previousEnd = end;
    ranges.push({ start: start - startMinute, end: end - startMinute });
  }
  return { startMinute, ranges };
}

export function prepareSchedule(
  plan: Playback, staff: Staff, workstations: ReadonlyMap<string, Workstation>,
) {
  const { startMinute, ranges } = getSchedule(plan.franjas);
  const initialPositions = new Map(plan.empleados.map(({ id, inicio }) => [id, inicio]));
  const lastPositions = new Map(initialPositions);
  const lastStations = new Map<string, Workstation | undefined>();
  const frames = [];
  let stepsPerSecond = timing.stepsPerSecond;

  for (const [index, frame] of plan.franjas.entries()) {
    const { start, end } = ranges[index];
    const routes = [];
    let longestRoute = 0;
    for (const route of frame.rutas) {
      const id = route.empleado;
      const previous = lastStations.get(id);
      let path = route.ruta;
      if (!path.length) path = [lastPositions.get(id)!];

      let station;
      if (route.destino === null) {
        lastPositions.set(id, initialPositions.get(id)!);
      } else {
        lastPositions.set(id, path[path.length - 1]);
        station = workstations.get(route.destino);
        if (route.distancia === null) station = previous;
      }
      lastStations.set(id, station);

      const previousTable = previous?.table;
      const table = station?.table;
      let walkingSteps = path.length - 1;
      if (previousTable !== table) {
        const extraPixels = (previousTable?.offsetY ?? 0) + (table?.offsetY ?? 0);
        walkingSteps += extraPixels / timing.tileSize;
      }
      if (route.destino !== null) longestRoute = Math.max(longestRoute, walkingSteps);
      const { destino, distancia } = route;
      const canStaff = destino !== null && distancia !== null && frame.abiertas.includes(destino);
      routes.push({ destino, canStaff, path, station, previousTable, walkingSteps, citizen: staff.get(id)! });
    }

    // Leave the last 15% of each shift for stationary work, even on the longest route.
    const duration = (end - start) / timing.minutesPerSecond;
    stepsPerSecond = Math.max(stepsPerSecond, longestRoute / (duration * 0.85));
    frames.push({ ...frame, start, end, routes });
  }

  return { startMinute, frames, stepsPerSecond, duration: frames[frames.length - 1].end };
}

export type Schedule = ReturnType<typeof prepareSchedule>;
type ScheduledFrame = Schedule['frames'][number];

export function positionStaff(
  frame: ScheduledFrame, elapsed: number, stepsPerSecond: number, staffed: Map<string, number>,
) {
  const secondsInFrame = (Math.min(elapsed, frame.end) - frame.start) / timing.minutesPerSecond;
  const distance = secondsInFrame * stepsPerSecond;
  staffed.clear();
  for (const route of frame.routes) {
    const { citizen, destino, path } = route;
    citizen.visible = destino !== null;
    if (destino === null) continue;
    const walkDuration = route.walkingSteps / stepsPerSecond;
    const afterArrival = secondsInFrame - walkDuration;
    let animationTime = secondsInFrame;
    if (afterArrival >= 0) animationTime = afterArrival;
    citizen.seekRoute(path, distance, animationTime, route.station, route.previousTable);
    if (afterArrival >= 0 && route.canStaff) {
      const earlierArrival = staffed.get(destino) ?? 0;
      staffed.set(destino, Math.max(earlierArrival, afterArrival));
    }
  }
}
