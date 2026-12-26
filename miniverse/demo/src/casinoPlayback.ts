import type { Miniverse } from './engine';
import type { Workstation } from './engine/Citizen';
import type { VisitorTimeline } from './casinoVisitors';
import timing from './casinoTiming.json';

type Point = { x: number; y: number };
type Route = { empleado: string; destino: string | null; ruta: Point[]; distancia: number | null };
type Frame = { id: string; abiertas: string[]; rutas: Route[]; distancia_total: number };

export type Playback = {
  version: number;
  mapa: string;
  revisionMapa: number;
  empleados: { id: string; nombre: string; inicio: Point }[];
  franjas: Frame[];
} & Partial<VisitorTimeline>;

export const MINUTES_PER_SECOND = timing.minutesPerSecond;
const MINUTES_PER_DAY = 24 * 60;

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
  const ranges = hours.map(range => {
    if (range.start < previousStart) dayOffset += MINUTES_PER_DAY;
    previousStart = range.start;
    const start = range.start + dayOffset;
    const end = range.end + dayOffset + (range.end <= range.start ? MINUTES_PER_DAY : 0);
    if (start < previousEnd) throw new Error('Las franjas del plan se solapan.');
    previousEnd = end;
    return { start: start - startMinute, end: end - startMinute };
  });
  return { startMinute, ranges };
}

function formatTime(minute: number) {
  const hours = Math.floor(minute / 60);
  const minutes = Math.floor(minute % 60);
  return `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}`;
}

export function startDayPlayback(
  plan: Playback, mv: Miniverse, hud: HTMLElement, statusBar: HTMLElement,
  workstations: ReadonlyMap<string, Workstation>,
  updateEmployeeSchedules: (index: number) => void,
) {
  const { startMinute, ranges } = getSchedule(plan.franjas);
  const initialPositions = new Map(plan.empleados.map(({ id, inicio }) => [id, inicio]));
  const lastPositions = new Map(initialPositions);
  const lastStations = new Map<string, Workstation | undefined>();
  const citizens = new Map(mv.getCitizens().map(citizen => [citizen.id, citizen]));
  const frames = plan.franjas.map((frame, index) => {
    const { start, end } = ranges[index];
    const routes = frame.rutas.map(route => {
      const current = lastPositions.get(route.empleado)!;
      const path = route.ruta.length ? route.ruta : [current];
      const previous = lastStations.get(route.empleado);
      const station = route.destino === null ? undefined
        : route.distancia === null ? previous : workstations.get(route.destino);
      lastStations.set(route.empleado, station);
      lastPositions.set(route.empleado, route.destino === null
        ? initialPositions.get(route.empleado)! : path[path.length - 1]);
      const previousTable = previous?.table;
      const table = station?.table;
      const extraPixels = previousTable === table ? 0 : (previousTable?.offsetY ?? 0) + (table?.offsetY ?? 0);
      const walkingSteps = path.length - 1 + extraPixels / timing.tileSize;
      return { ...route, path, station, previousTable, walkingSteps, citizen: citizens.get(route.empleado)! };
    });
    const longestRoute = Math.max(0, ...routes.filter(route => route.destino !== null).map(route => route.walkingSteps));
    const duration = (end - start) / MINUTES_PER_SECOND;
    return { ...frame, start, end, routes, requiredSpeed: longestRoute / (duration * 0.85) };
  });
  const stepsPerSecond = Math.max(timing.stepsPerSecond, ...frames.map(frame => frame.requiredSpeed));
  const duration = frames[frames.length - 1].end;

  const controls = document.querySelector<HTMLElement>('.casino-playback')!;
  const timeline = hud.querySelector<HTMLElement>('.casino-progress')!;
  const playPause = controls.querySelector<HTMLButtonElement>('#casino-play-pause')!;
  const playLabel = controls.querySelector<HTMLElement>('#casino-play-label')!;
  const restart = controls.querySelector<HTMLButtonElement>('#casino-restart')!;
  const speed = controls.querySelector<HTMLSelectElement>('#casino-speed')!;
  const seek = timeline.querySelector<HTMLInputElement>('#casino-seek')!;
  const frameCount = timeline.querySelector<HTMLElement>('#casino-frame-count')!;
  const timeTicks = timeline.querySelector<HTMLElement>('.casino-progress-times')!;
  const dial = controls.querySelector<HTMLElement>('.casino-dial')!;
  const clock = controls.querySelector<HTMLElement>('#casino-clock')!;
  const clockLabel = controls.querySelector<HTMLElement>('#casino-clock-label')!;
  const playState = controls.querySelector<HTMLElement>('#casino-play-state')!;

  const timeLabel = (elapsed: number) => formatTime(startMinute === undefined
    ? elapsed : (startMinute + elapsed) % MINUTES_PER_DAY);
  clockLabel.textContent = startMinute === undefined ? 'Tiempo transcurrido' : 'Hora del casino';
  seek.max = String(duration);
  const intervals = Math.min(5, frames.length);
  for (let index = 0; index <= intervals; index++) {
    const tick = document.createElement('span');
    const offset = duration * index / intervals;
    // Keep long shifts on readable hour marks, preserving both endpoints.
    const minute = duration / intervals >= 120 && index > 0 && index < intervals
      ? Math.round(offset / 60) * 60 : Math.round(offset);
    const fraction = minute / duration;
    tick.textContent = timeLabel(minute);
    tick.style.setProperty('--posicion', `${fraction * 100}%`);
    timeTicks.append(tick);
  }

  const summary = document.createElement('p');
  summary.className = 'casino-frame';
  const frameTitle = document.createElement('span');
  const frameTime = document.createElement('strong');
  summary.append(frameTitle, frameTime);
  const metrics = document.createElement('dl');
  metrics.className = 'casino-metrics';
  const indicators = [
    { label: 'Mesas abiertas', icon: 'mesas' },
    { label: 'Grupos abiertos', icon: 'maquinas' },
    { label: 'Pasos del personal', icon: 'pasos' },
  ];
  if (plan.clientes?.length) {
    indicators.push({ label: 'Clientes dentro', icon: 'clientes' });
    metrics.classList.add('casino-metrics-visitors');
  }
  const values = indicators.map(({ label, icon }) => {
    const metric = document.createElement('div');
    metric.dataset.casinoIcon = icon;
    const term = document.createElement('dt');
    term.textContent = label;
    const value = document.createElement('dd');
    metric.append(term, value);
    metrics.append(metric);
    return value;
  });
  statusBar.replaceChildren(summary, metrics);

  let elapsed = 0;
  const state = {
    opened: new Set<string>(),
    staffed: new Map<string, number>(),
    duration,
    stepsPerSecond,
    get minute() { return elapsed; },
    showVisitorCount(count: number) {
      const inside = String(count);
      if (values[3].textContent !== inside) values[3].textContent = inside;
    },
  };
  let activeIndex = -1;
  let speedMultiplier = Number(speed.value);
  let playing = true;

  function setTime(next: number) {
    elapsed = Math.max(0, Math.min(next, duration));
    const nextIndex = frames.findIndex(frame => frame.start > elapsed);
    const index = (nextIndex === -1 ? frames.length : nextIndex) - 1;
    const frame = frames[index];
    const finished = elapsed === duration;
    if (activeIndex !== index) {
      activeIndex = index;
      state.opened = new Set(frame.abiertas);
      frameTime.textContent = frame.id;
      frameCount.textContent = `Franja ${index + 1} de ${frames.length}`;
      const tables = frame.abiertas.filter(id => id.startsWith('taula_')).length;
      values[0].textContent = String(tables);
      values[1].textContent = String(frame.abiertas.length - tables);
      values[2].textContent = String(frame.distancia_total);
      updateEmployeeSchedules(index);
    }

    const secondsInFrame = (Math.min(elapsed, frame.end) - frame.start) / MINUTES_PER_SECOND;
    const distance = secondsInFrame * stepsPerSecond;
    state.staffed.clear();
    for (const route of frame.routes) {
      const { citizen, destino, path } = route;
      citizen.visible = destino !== null;
      if (destino === null) continue;
      const walkDuration = route.walkingSteps / stepsPerSecond;
      const afterArrival = secondsInFrame - walkDuration;
      citizen.seekRoute(path, distance, afterArrival >= 0 ? afterArrival : secondsInFrame,
        route.station, route.previousTable);
      if (afterArrival >= 0 && route.distancia !== null && state.opened.has(destino)) {
        const earlierArrival = state.staffed.get(destino) ?? 0;
        state.staffed.set(destino, Math.max(earlierArrival, afterArrival));
      }
    }

    const time = timeLabel(elapsed);
    if (clock.textContent !== time) {
      clock.textContent = time;
      seek.setAttribute('aria-valuetext', time);
      if (startMinute !== undefined) {
        const hour = Math.floor((startMinute + elapsed) / 60) % 24;
        dial.dataset.sky = hour < 6 || hour >= 21 ? 'night' : hour < 9 ? 'dawn' : hour < 18 ? 'day' : 'dusk';
      }
    }
    const minute = Math.floor(elapsed);
    seek.value = String(minute);
    const progress = `${minute / duration * 100}%`;
    seek.style.setProperty('--progreso', progress);

    if (finished) playing = false;
    const buttonLabel = finished ? 'Volver a reproducir' : playing ? 'Pausar' : 'Reproducir';
    if (playLabel.textContent !== buttonLabel) {
      playLabel.textContent = buttonLabel;
    }
    playPause.classList.toggle('is-playing', playing);
    dial.classList.toggle('is-paused', !playing);
    restart.disabled = elapsed === 0;
    const stateLabel = finished ? 'Terminada' : playing ? 'En curso' : 'En pausa';
    if (playState.textContent !== stateLabel) playState.textContent = stateLabel;
    const frameLabel = finished ? 'Jornada terminada' : elapsed >= frame.end ? 'Entre franjas' : 'Franja actual';
    if (frameTitle.textContent !== frameLabel) frameTitle.textContent = frameLabel;
  }

  playPause.addEventListener('click', () => {
    playing = !playing;
    setTime(elapsed === duration ? 0 : elapsed);
  });
  restart.addEventListener('click', () => {
    playing = false;
    setTime(0);
  });
  speed.addEventListener('change', () => { speedMultiplier = Number(speed.value); });
  seek.addEventListener('input', () => {
    playing = false;
    setTime(seek.valueAsNumber);
  });
  mv.addLayer({
    order: -1,
    render(_ctx, delta) {
      if (playing && delta > 0) setTime(elapsed + delta * MINUTES_PER_SECOND * speedMultiplier);
    },
  });
  controls.hidden = false;
  timeline.hidden = false;
  setTime(0);
  return state;
}
