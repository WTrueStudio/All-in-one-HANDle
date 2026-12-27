import type { Casino } from '../casino';
import { addEmployeeSchedules } from '../ui/staff';
import timing from '../casinoTiming.json';
import type { Playback } from './plan';
import { MINUTES_PER_DAY, positionStaff, prepareSchedule } from './schedule';
import { prepareDayVisitors, type DayVisitors } from './visitors';

function formatTime(minute: number) {
  const hours = Math.floor(minute / 60);
  const minutes = Math.floor(minute % 60);
  return `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}`;
}

function skyAtHour(hour: number) {
  if (hour < 6 || hour >= 21) return 'night';
  if (hour < 9) return 'dawn';
  if (hour < 18) return 'day';
  return 'dusk';
}

export async function prepareDay(casino: Casino, plan: Playback) {
  const { camera, world, layout, staff } = casino;
  const updateSchedules = addEmployeeSchedules(plan, world.destinos, staff, camera.followEmployee);
  let visitors: DayVisitors | undefined;
  if (plan.clientes?.length) {
    visitors = await prepareDayVisitors(
      { clientes: plan.clientes, asientosClientes: plan.asientosClientes ?? {} },
      layout.seats,
    );
    camera.initialFocus(visitors.focus);
  }

  return () => startClock(casino, plan, visitors, updateSchedules);
}

function startClock(
  casino: Casino, plan: Playback, visitors: DayVisitors | undefined, updateEmployeeSchedules: (index: number) => void,
) {
  const { renderer, staff, layout, scene, statusBar } = casino;
  const { frames, startMinute, duration, stepsPerSecond } = prepareSchedule(plan, staff, layout.workstations);

  const controls = document.querySelector<HTMLElement>('.casino-playback')!;
  const timeline = document.querySelector<HTMLElement>('.casino-progress')!;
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

  function timeLabel(elapsed: number) {
    if (startMinute === undefined) return formatTime(elapsed);
    return formatTime((startMinute + elapsed) % MINUTES_PER_DAY);
  }

  clockLabel.textContent = 'Hora del casino';
  if (startMinute === undefined) clockLabel.textContent = 'Tiempo transcurrido';
  seek.max = String(duration);
  const intervals = Math.min(5, frames.length);
  for (let index = 0; index <= intervals; index++) {
    const tick = document.createElement('span');
    const offset = duration * index / intervals;
    // Keep long shifts on readable hour marks, preserving both endpoints.
    let minute = Math.round(offset);
    if (duration / intervals >= 120 && index > 0 && index < intervals) {
      minute = Math.round(offset / 60) * 60;
    }
    const fraction = minute / duration;
    tick.textContent = timeLabel(minute);
    tick.style.setProperty('--posicion', `${fraction * 100}%`);
    timeTicks.append(tick);
  }

  const summary = document.querySelector<HTMLTemplateElement>('#day-summary')!;
  statusBar.replaceChildren(summary.content.cloneNode(true));
  const frameTitle = statusBar.querySelector('.casino-frame span')!;
  const frameTime = statusBar.querySelector('.casino-frame strong')!;
  const openTables = document.getElementById('open-tables')!;
  const openGroups = document.getElementById('open-groups')!;
  const staffSteps = document.getElementById('staff-steps')!;
  const visitorCount = document.getElementById('visitor-count')!;
  if (visitors) statusBar.querySelector('.casino-metrics')!.classList.add('casino-metrics-visitors');
  else visitorCount.parentElement!.remove();

  let elapsed = 0;
  let activeIndex = -1;
  let speedMultiplier = Number(speed.value);
  let playing = true;

  function showFrame(index: number) {
    const frame = frames[index];
    activeIndex = index;
    scene.opened = new Set(frame.abiertas);
    frameTime.textContent = frame.id;
    frameCount.textContent = `Franja ${index + 1} de ${frames.length}`;
    const tables = frame.abiertas.filter(id => id.startsWith('taula_')).length;
    openTables.textContent = String(tables);
    openGroups.textContent = String(frame.abiertas.length - tables);
    staffSteps.textContent = String(frame.distancia_total);
    updateEmployeeSchedules(index);
  }

  function showTime() {
    const time = timeLabel(elapsed);
    if (clock.textContent !== time) {
      clock.textContent = time;
      seek.setAttribute('aria-valuetext', time);
      if (startMinute !== undefined) {
        const hour = Math.floor((startMinute + elapsed) / 60) % 24;
        dial.dataset.sky = skyAtHour(hour);
      }
    }
    const minute = Math.floor(elapsed);
    seek.value = String(minute);
    const progress = `${minute / duration * 100}%`;
    seek.style.setProperty('--progreso', progress);
  }

  function showControls(finished: boolean) {
    let buttonLabel = 'Reproducir';
    let stateLabel = 'En pausa';
    if (finished) {
      buttonLabel = 'Volver a reproducir';
      stateLabel = 'Terminada';
    } else if (playing) {
      buttonLabel = 'Pausar';
      stateLabel = 'En curso';
    }
    let frameLabel = 'Franja actual';
    if (finished) frameLabel = 'Jornada terminada';
    else if (elapsed >= frames[activeIndex].end) frameLabel = 'Entre franjas';

    playPause.classList.toggle('is-playing', playing);
    dial.classList.toggle('is-paused', !playing);
    restart.disabled = elapsed === 0;
    if (playLabel.textContent !== buttonLabel) playLabel.textContent = buttonLabel;
    if (playState.textContent !== stateLabel) playState.textContent = stateLabel;
    if (frameTitle.textContent !== frameLabel) frameTitle.textContent = frameLabel;
  }

  function setTime(next: number) {
    elapsed = Math.max(0, Math.min(next, duration));
    const nextIndex = frames.findIndex(frame => frame.start > elapsed);
    let index = nextIndex - 1;
    if (nextIndex === -1) index = frames.length - 1;
    if (activeIndex !== index) showFrame(index);

    positionStaff(scene, frames[index], elapsed, stepsPerSecond);
    if (visitors) {
      const inside = String(visitors.update(scene, elapsed, stepsPerSecond, duration));
      if (visitorCount.textContent !== inside) visitorCount.textContent = inside;
    }
    const finished = elapsed === duration;
    if (finished) playing = false;
    showTime();
    showControls(finished);
  }

  playPause.addEventListener('click', () => {
    playing = !playing;
    if (elapsed === duration) setTime(0);
    else setTime(elapsed);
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
  renderer.addLayer({
    order: -1,
    render(_ctx, delta) {
      if (playing && delta > 0) setTime(elapsed + delta * timing.minutesPerSecond * speedMultiplier);
    },
  });
  controls.hidden = false;
  timeline.hidden = false;
  setTime(0);
}
