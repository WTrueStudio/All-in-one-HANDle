import type { Casino } from '../casino';
import type { SpriteSheet } from '../engine/SpriteSheet';
import { loadSeatedCharacter, selectCasinoVisitors, VISITOR_CHARACTERS } from '../people/characters';
import type { Frame } from '../playback/plan';
import { furnitureBounds, type Furniture } from '../scene/layout';
import type { CasinoWorld } from '../scene/world';

function seatFocus(seats: Furniture[], marginX: number, marginY: number, offsetY: number) {
  if (!seats.length) return;
  const { left, right, top, bottom } = furnitureBounds(seats);
  return {
    x: (left + right) / 2,
    y: (top + bottom) / 2 - offsetY,
    width: right - left + marginX,
    height: bottom - top + marginY,
  };
}

function selectTables(world: CasinoWorld, frame: Frame) {
  const tables = new Set<string>();
  const entries = Object.entries(world.destinos);
  for (const game of ['poquer', 'blackjack', 'ruleta']) {
    const matches = entries.filter(([, loc]) => loc.juego === game);
    const table = matches.find(([id]) => frame.abiertas.includes(id)) ?? matches[0];
    if (table) tables.add(table[0]);
  }
  return tables;
}

export async function showSeatPreview(
  casino: Casino, frame: Frame, character: string | null, playDay: () => void,
) {
  const { staff, scene, camera, world, layout, statusBar } = casino;
  const { seats } = layout;
  const previewCharacter = VISITOR_CHARACTERS.find(sprite => sprite === character);
  const route = frame.rutas.find(item => item.destino?.startsWith('grup_'));
  const group = route?.destino ?? frame.abiertas.find(id => id.startsWith('grup_')) ?? 'grup_1';
  const cabinets = seats.filter(seat => seat.instalacion === group);
  let perRow = Math.ceil(VISITOR_CHARACTERS.length / 2);
  if (previewCharacter) perRow = 1;
  const frontSeats = cabinets.filter(seat => seat.imagen === 'taburete-alto-respaldo').slice(-perRow);
  const rearSeats = cabinets.filter(seat => seat.imagen === 'taburete-alto-frente').slice(-perRow);
  const machineSeats = [...frontSeats, ...rearSeats];
  const tables = selectTables(world, frame);
  const tableSeats = seats.filter(seat => seat.instalacion && tables.has(seat.instalacion));
  const previewSeats = [...tableSeats, ...machineSeats];
  if (!previewSeats.length) {
    playDay();
    return;
  }

  const tableFocus = seatFocus(tableSeats, 128, 112, 28);
  const machineFocus = seatFocus(machineSeats, 220, 180, 36);
  if (tableFocus) camera.initialFocus(tableFocus);
  else if (machineFocus) camera.initialFocus(machineFocus);

  let cast;
  if (previewCharacter) cast = previewSeats.map(() => previewCharacter);
  else cast = [...selectCasinoVisitors(tableSeats.length), ...selectCasinoVisitors(machineSeats.length)];
  const sheets = new Map<string, SpriteSheet>();
  const characters = [...new Set(cast)];
  await Promise.all(characters.map(async name => {
    sheets.set(name, await loadSeatedCharacter(name));
  }));

  scene.seatPreview = true;
  if (!previewCharacter) scene.raisedPlaque = group;
  scene.opened = new Set(frame.abiertas);
  for (const employee of staff.values()) employee.visible = false;
  for (const [index, seat] of previewSeats.entries()) {
    scene.sit(seat, sheets.get(cast[index])!, index);
    if (seat.instalacion) scene.opened.add(seat.instalacion);
  }

  const actions = document.querySelector<HTMLElement>('.casino-actions')!;
  const next = document.createElement('button');
  next.className = 'casino-primary';
  next.textContent = 'Iniciar reproducción';
  actions.append(next);
  const switchView = document.createElement('button');
  if (tableFocus && machineFocus) {
    let showingTables = true;
    switchView.textContent = 'Ver máquinas';
    switchView.addEventListener('click', () => {
      if (showingTables) {
        camera.focus(machineFocus);
        switchView.textContent = 'Ver mesas';
      } else {
        camera.focus(tableFocus);
        switchView.textContent = 'Ver máquinas';
      }
      showingTables = !showingTables;
    });
    actions.append(switchView);
  }
  let title = 'Prueba de asiento';
  if (previewCharacter) title += ' · ' + previewCharacter[0].toUpperCase() + previewCharacter.slice(1);
  statusBar.textContent = `${title} · ${tableSeats.length} en mesas · ${machineSeats.length} en máquinas`;
  next.addEventListener('click', () => {
    scene.clearSeats();
    scene.seatPreview = false;
    scene.raisedPlaque = '';
    next.remove();
    switchView.remove();
    camera.showOverview();
    playDay();
  }, { once: true });
}
