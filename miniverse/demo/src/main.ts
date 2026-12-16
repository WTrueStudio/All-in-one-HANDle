import { startCasino } from './casino';
import type { CasinoWorld } from './casino';
import type { Playback } from './casinoPlayback';

const basePath = '/worlds/casino';
const entry = document.querySelector<HTMLElement>('#casino-entry')!;
const entryStatus = document.querySelector<HTMLElement>('#casino-entry-status')!;
const openButton = document.querySelector<HTMLButtonElement>('#casino-open-plans')!;
const dialog = document.querySelector<HTMLDialogElement>('#casino-plan-picker')!;
const choices = document.querySelector<HTMLFieldSetElement>('#casino-plans')!;
const selectedPlan = () => choices.querySelector<HTMLInputElement>('input:checked')?.value;
const guide = document.querySelector<HTMLDialogElement>('#guide')!;
document.querySelector('#help')!.addEventListener('click', () => guide.showModal());
guide.querySelector('.close')!.addEventListener('click', () => guide.close());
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

function planOption(file: string, selected: boolean) {
  const label = document.createElement('label');
  const input = document.createElement('input');
  input.type = 'radio';
  input.name = 'plan';
  input.required = true;
  input.value = file;
  input.checked = selected;
  const title = document.createElement('strong');
  title.textContent = file.replace(/\.json$/i, '');
  label.append(input, title);
  return label;
}

async function refreshPlans() {
  if (listing) return;
  listing = true;
  try {
    const response = await fetch('/api/planes', { cache: 'no-store' });
    if (!response.ok) throw new Error();
    const files: string[] = await response.json();
    if (!dialog.open) return;
    if (JSON.stringify(files) !== JSON.stringify(lastFiles)) {
      const current = selectedPlan() ?? filename;
      choices.replaceChildren(...files.map(file => planOption(file, file === current)));
      lastFiles = files;
    }
    choices.disabled = files.length === 0;
    loadButton.disabled = !selectedPlan();
    planStatus.textContent = files.length ? '' : 'Añade un JSON a la carpeta miniverse/planes.';
  } catch {
    choices.disabled = true;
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
choices.addEventListener('change', () => { loadButton.disabled = !selectedPlan(); });

async function readPlan(name: string): Promise<Playback> {
  const response = await fetch('/api/planes?' + new URLSearchParams({ archivo: name }));
  const result = await response.json();
  if (!response.ok) throw new Error(result.error ?? 'No se pudo cargar el plan.');
  return result;
}

async function main() {
  if (!filename && !preview && !params.has('personaje')) return;

  entry.setAttribute('aria-busy', 'true');
  entryStatus.textContent = 'Preparando la jornada…';
  const [response, plan] = await Promise.all([
    fetch(`${basePath}/world.json`),
    filename ? readPlan(filename) : undefined,
  ]);
  if (!response.ok) throw new Error('No se pudo cargar el plano del casino.');
  const world: CasinoWorld = await response.json();
  entryStatus.textContent = 'Abriendo el casino…';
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
  const previews: Record<string, string> = {
    'plan-equipo': 'Plan del equipo',
    llegadas: 'Prueba de llegadas',
    'turno-corto': 'Turno de tarde',
    asiento: 'Prueba de asientos',
  };
  const mode = preview ?? (params.has('personaje') ? 'asiento' : 'manana');
  const name = filename?.replace(/\.json$/i, '') ?? previews[mode] ?? 'Turno de mañana';
  document.getElementById('plan-name')!.textContent = name;
  document.title = name + ' · Astra Casino';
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
