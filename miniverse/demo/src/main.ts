import { createCasino } from './casino';
import { prepareDay } from './playback/day';
import { startArrivalPreview } from './previews/arrivals';
import { showSeatPreview } from './previews/seats';
import { loadPlayback, readPlan } from './playback/plan';
import type { CasinoWorld } from './scene/world';
import { setupPlanPicker } from './ui/planPicker';

const basePath = '/worlds/casino';
const entry = document.querySelector<HTMLElement>('#casino-entry')!;
const entryStatus = document.querySelector<HTMLElement>('#casino-entry-status')!;
const workspace = document.querySelector<HTMLElement>('.casino-workspace')!;
const footer = document.querySelector<HTMLElement>('.casino-hud')!;

const previewNames: Record<string, string> = {
  'plan-equipo': 'Plan del equipo',
  llegadas: 'Prueba de llegadas',
  'turno-corto': 'Turno de tarde',
  asiento: 'Prueba de asientos',
};

function selectedFile(params: URLSearchParams) {
  const name = params.get('plan');
  if (name) return name;
  const preview = params.get('prueba');
  if (preview === 'jornada') return 'Jornada de prueba - afluencia baja.json';
  if (preview === 'jornada-grande') return 'Jornada de prueba - afluencia alta.json';
}

async function main() {
  const params = new URLSearchParams(location.search);
  const filename = selectedFile(params);
  const openButton = setupPlanPicker(filename);
  let mode = params.get('prueba');
  if (filename) mode = 'jornada';
  if (!mode && params.has('personaje')) mode = 'asiento';
  if (!mode) return;

  entry.setAttribute('aria-busy', 'true');
  entryStatus.textContent = 'Cargando jornada…';
  let planRequest;
  if (filename) planRequest = readPlan(filename);
  const [response, plan] = await Promise.all([fetch(`${basePath}/world.json`), planRequest]);
  if (!response.ok) throw new Error('No se pudo cargar el plano del casino.');
  const world: CasinoWorld = await response.json();
  let playback = plan;
  if (!playback && mode !== 'llegadas') {
    playback = await loadPlayback(basePath, mode, world);
  }

  workspace.hidden = false;
  footer.hidden = !playback;
  const casino = await createCasino(world, basePath, playback?.empleados ?? []);
  if (!playback) {
    await startArrivalPreview(casino);
  } else {
    const play = await prepareDay(casino, playback);
    if (mode === 'asiento') {
      await showSeatPreview(casino, playback.franjas[0], params.get('personaje'), play);
    } else {
      play();
    }
  }

  casino.renderer.start();
  document.getElementById('casino-header-actions')!.append(openButton);
  const name = filename?.replace(/\.json$/i, '') ?? previewNames[mode] ?? 'Turno de mañana';
  document.getElementById('plan-name')!.textContent = name;
  document.title = name + ' · Casino';
  entry.removeAttribute('aria-busy');
  entry.hidden = true;
}

main().catch(error => {
  workspace.hidden = true;
  footer.hidden = true;
  entry.removeAttribute('aria-busy');
  entryStatus.textContent = error.message;
  console.error(error);
});
