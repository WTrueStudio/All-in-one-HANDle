import type { DayClock } from '../playback/clock';
import { MINUTES_PER_DAY } from '../playback/schedule';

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

export function setupPlayback(
  statusBar: HTMLElement, clock: DayClock, hasVisitors: boolean, refresh: () => void,
) {
  const { frames, startMinute, duration } = clock.schedule;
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
  const clockText = controls.querySelector<HTMLElement>('#casino-clock')!;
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
  if (hasVisitors) statusBar.querySelector('.casino-metrics')!.classList.add('casino-metrics-visitors');
  else visitorCount.parentElement!.remove();

  let displayedMinute = -1;

  function showFrame(index: number) {
    const frame = frames[index];
    frameTime.textContent = frame.id;
    frameCount.textContent = `Franja ${index + 1} de ${frames.length}`;
    const tables = frame.abiertas.filter(id => id.startsWith('taula_')).length;
    openTables.textContent = String(tables);
    openGroups.textContent = String(frame.abiertas.length - tables);
    staffSteps.textContent = String(frame.distancia_total);
  }

  function showTime() {
    const minute = Math.floor(clock.elapsed);
    if (minute === displayedMinute) return;
    displayedMinute = minute;
    const time = timeLabel(minute);
    clockText.textContent = time;
    seek.setAttribute('aria-valuetext', time);
    if (startMinute !== undefined) {
      const hour = Math.floor((startMinute + minute) / 60) % 24;
      dial.dataset.sky = skyAtHour(hour);
    }
    seek.value = String(minute);
    const progress = `${minute / duration * 100}%`;
    seek.style.setProperty('--progreso', progress);
  }

  function update(frameEnd: number, inside?: number) {
    showTime();
    if (inside !== undefined && visitorCount.textContent !== String(inside)) {
      visitorCount.textContent = String(inside);
    }

    const { elapsed, finished, playing } = clock;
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
    else if (elapsed >= frameEnd) frameLabel = 'Entre franjas';

    playPause.classList.toggle('is-playing', playing);
    dial.classList.toggle('is-paused', !playing);
    restart.disabled = elapsed === 0;
    if (playLabel.textContent !== buttonLabel) playLabel.textContent = buttonLabel;
    if (playState.textContent !== stateLabel) playState.textContent = stateLabel;
    if (frameTitle.textContent !== frameLabel) frameTitle.textContent = frameLabel;
  }

  playPause.addEventListener('click', () => {
    clock.toggle();
    refresh();
  });

  function seekTo(minute: number) {
    clock.seek(minute);
    refresh();
  }

  restart.addEventListener('click', () => seekTo(0));
  seek.addEventListener('input', () => seekTo(seek.valueAsNumber));
  clock.speed = Number(speed.value);
  speed.addEventListener('change', () => { clock.speed = Number(speed.value); });
  controls.hidden = false;
  timeline.hidden = false;
  return { showFrame, update };
}
