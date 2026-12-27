import { startCasino } from './casino';
import type { CasinoWorld } from './casino';
import type { Playback } from './casinoPlayback';

const basePath = '/worlds/casino';
const entry = document.querySelector<HTMLElement>('#casino-entry')!;
const entryStatus = document.querySelector<HTMLElement>('#casino-entry-status')!;
const openButton = document.querySelector<HTMLButtonElement>('#casino-open-plans')!;
const dialog = document.querySelector<HTMLDialogElement>('#casino-plan-picker')!;
const select = document.querySelector<HTMLSelectElement>('#casino-plans')!;
const loadButton = document.querySelector<HTMLButtonElement>('#casino-load-plan')!;
const planStatus = document.querySelector<HTMLElement>('#casino-plan-status')!;
const workspace = document.querySelector<HTMLElement>('.casino-workspace')!;
const footer = document.querySelector<HTMLElement>('.casino-hud')!;

const params = new URLSearchParams(location.search);
const preview = params.get('prueba');
const filename = params.get('plan') ?? (
  preview === 'jornada' ? 'Jornada de prueba - afluencia baja.json'
    : preview === 'jornada-grande' ? 'Jornada de prueba - afluencia alta.json' : null
);

let refreshTimer: number | undefined;
let lastFiles: string[] | undefined;
let listing = false;

async function refreshPlans() {
  if (listing) return;
  listing = true;
  try {
    const response = await fetch('/api/planes', { cache: 'no-store' });
    if (!response.ok) throw new Error();
    const files: string[] = await response.json();
    if (!dialog.open) return;
    if (JSON.stringify(files) !== JSON.stringify(lastFiles)) {
      const current = select.value || filename;
      const options = files.map(file => new Option(file.replace(/\.json$/i, ''), file));
      select.replaceChildren(new Option('Selecciona un JSON', '', true, true), ...options);
      if (current && files.includes(current)) select.value = current;
      lastFiles = files;
    }
    select.disabled = files.length === 0;
    loadButton.disabled = !select.value;
    planStatus.textContent = files.length ? '' : 'Añade un JSON a la carpeta miniverse/planes.';
  } catch {
    select.disabled = true;
    loadButton.disabled = true;
    planStatus.textContent = 'No se pudo consultar la carpeta de planes.';
  } finally {
    listing = false;
  }
}

openButton.addEventListener('click', () => {
  dialog.showModal();
  planStatus.textContent = 'Buscando planes…';
  void refreshPlans();
  refreshTimer = window.setInterval(refreshPlans, 1500);
});
dialog.addEventListener('close', () => window.clearInterval(refreshTimer));
document.querySelector('#casino-close-plans')!.addEventListener('click', () => dialog.close());
select.addEventListener('change', () => { loadButton.disabled = !select.value; });

async function readPlan(name: string): Promise<Playback> {
  const response = await fetch('/api/planes?' + new URLSearchParams({ archivo: name }));
  const result = await response.json();
  if (!response.ok) throw new Error(result.error ?? 'No se pudo cargar el plan.');
  return result;
}

async function main() {
  if (!filename && !preview && !params.has('personaje')) return;

  entryStatus.textContent = 'Preparando la jornada…';
  const [response, plan] = await Promise.all([
    fetch(`${basePath}/world.json`),
    filename ? readPlan(filename) : undefined,
  ]);
  if (!response.ok) throw new Error('No se pudo cargar el plano del casino.');
  const world: CasinoWorld = await response.json();
  workspace.hidden = false;
  footer.hidden = false;
  await startCasino(
    document.getElementById('miniverse-container')!,
    document.getElementById('status-bar')!,
    world,
    basePath,
    plan,
  );
  document.getElementById('casino-header-actions')!.append(openButton);
  document.querySelector<HTMLElement>('.casino-header .subtitle')!.hidden = false;
  entry.hidden = true;
}

main().catch(error => {
  workspace.hidden = true;
  footer.hidden = true;
  entryStatus.textContent = error.message;
  console.error(error);
});
