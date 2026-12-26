import { Miniverse, SpriteSheet } from './engine';
import type { Citizen, Workstation } from './engine/Citizen';
import { planArrivals, prepareArrivals } from './arrivalPreview';
import { SEATED_HIP_Y, seatView } from './seatedPreview';
import type { SeatView } from './seatedPreview';
import { drawActiveMachine, drawActiveRoulette, drawInstallationState } from './casinoPresentation';
import { addCasinoFloor, loadCasinoProp, makeCasinoCounter, makeFloorLight } from './casinoDecor';
import { addEmployeeSchedules } from './casinoStaff';
import { MINUTES_PER_SECOND, startDayPlayback } from './casinoPlayback';
import { prepareDayVisitors } from './casinoVisitors';
import type { Playback } from './casinoPlayback';
import {
  casinoSeatedCharacter, casinoStaffCharacter, casinoStaffCharacters, selectCasinoVisitors, VISITOR_CHARACTERS,
} from './casinoCharacters';
import { drawPokerDeal, makePokerFelt } from './casinoPoker';
import { drawBlackjackDeal } from './casinoBlackjack';
import timing from './casinoTiming.json';

type Point = { x: number; y: number };
type CameraFocus = Point & { width?: number; height?: number };
type Destination = Point & {
  nombre: string;
  instalacion: boolean;
  placa?: Point;
  juego?: string;
  llocCrupier?: Point;
  celdas?: Point[];
};
const TILE_SIZE = timing.tileSize;
const VIEW_WIDTH = 768;
const VIEW_HEIGHT = 448;
const ENTRANCE_ZOOM = 4 / 3;
const MAX_ZOOM = 3;
const CASINO_CHARACTER_SCALE = 1.5;
type SeatedVisitor = Point & { sheet: SpriteSheet; view: SeatView; frameOffset: number };
type Prop = Point & {
  imagen: string;
  ancho: number;
  fondo: number;
  px: number;
  altoPx?: number;
  offsetX?: number;
  offsetY?: number;
  instalacion?: string;
};
export type CasinoWorld = {
  mapa: 'casino';
  revision: number;
  floor: string[][];
  walkable: boolean[][];
  destinos: Record<string, Destination>;
  props: Prop[];
  alfombras?: (Point & { ancho: number; fondo: number })[];
  rotulos?: (Point & { texto: string })[];
  luces: (Point & { radio: number })[];
};

function filterSprite(sprite: HTMLImageElement | HTMLCanvasElement, filter: string) {
  const image = document.createElement('canvas');
  image.width = sprite.width;
  image.height = sprite.height;
  const ctx = image.getContext('2d')!;
  ctx.filter = filter;
  ctx.drawImage(sprite, 0, 0);
  return image;
}

function drawPlaque(ctx: CanvasRenderingContext2D, x: number, y: number, text: string) {
  const height = 23;
  ctx.font = '17px Silkscreen, monospace';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  const width = Math.ceil(ctx.measureText(text).width) + 18;
  const left = Math.round(x - width / 2);
  const top = Math.round(y - height / 2);
  ctx.fillStyle = '#1c1036';
  ctx.fillRect(left, top, width, height);
  ctx.strokeStyle = '#ff639a';
  ctx.lineWidth = 1;
  ctx.strokeRect(left + 0.5, top + 0.5, width - 1, height - 1);
  ctx.fillStyle = '#ffe2a6';
  ctx.fillText(text, x, y);
  ctx.fillStyle = '#ff74a4';
  ctx.fillRect(left - 3, top + 8, 6, 6);
  ctx.fillRect(left + width - 3, top + 8, 6, 6);
}

async function loadPlayback(basePath: string, routeFile: string, world: CasinoWorld): Promise<Playback> {
  const response = await fetch(`${basePath}/${routeFile}`, { cache: 'no-store' });
  if (!response.ok || !response.headers.get('content-type')?.includes('json')) {
    if (routeFile === 'rutas-equipo.json') {
      throw new Error('Carga el plan con iniciar-miniverse.cmd "ruta-del-plan.json".');
    }
    throw new Error(`Genera ${routeFile} con Python siguiendo miniverse/docs/casino.md.`);
  }
  const playback: Playback = await response.json();
  if (playback.version !== 1 || playback.mapa !== world.mapa
      || playback.revisionMapa !== world.revision || !playback.franjas?.length) {
    throw new Error(`Vuelve a generar ${routeFile} para usar el plano actual del casino.`);
  }
  return playback;
}

export async function startCasino(
  container: HTMLElement,
  statusBar: HTMLElement,
  world: CasinoWorld,
  basePath: string,
  selectedPlan?: Playback,
) {
  const actions = document.querySelector<HTMLElement>('.casino-actions')!;
  const camera = document.querySelector<HTMLElement>('.casino-camera-navigation')!;
  const labels = document.querySelector<HTMLInputElement>('#show-labels')!;
  const rooms = document.querySelector<HTMLElement>('.casino-camera-rooms')!;
  const hud = document.querySelector<HTMLElement>('.casino-hud')!;
  const url = new URL(window.location.href);
  const test = selectedPlan ? 'jornada' : url.searchParams.get('prueba') ?? (url.searchParams.has('personaje') ? 'asiento' : 'jornada');
  const showArrivals = test === 'llegadas';
  const showSeatTest = test === 'asiento';
  const previewCharacter = VISITOR_CHARACTERS
    .find(sprite => sprite === url.searchParams.get('personaje'));
  const next = document.createElement('button');
  next.className = 'casino-primary';
  next.textContent = showArrivals ? 'Iniciar llegadas' : 'Iniciar reproducción';
  next.disabled = true;
  if (showArrivals || showSeatTest) actions.append(next);

  const routeFile = test === 'plan-equipo' ? 'rutas-equipo.json'
    : test === 'turno-corto' ? 'rutas-turno-corto.json' : 'rutas.json';
  const playback = selectedPlan ?? (showArrivals ? undefined : await loadPlayback(basePath, routeFile, world));
  const employees = playback?.empleados ?? [];
  const staffCharacters = casinoStaffCharacters(employees.map(employee => employee.id));
  const citizens = employees.map(employee => ({
    id: employee.id,
    name: employee.nombre,
    position: employee.inicio,
    sprite: casinoStaffCharacter(staffCharacters.get(employee.id)!, CASINO_CHARACTER_SCALE),
  }));
  let followEmployee: ((id: string) => void) | undefined;
  const portraits = new Map(citizens.map(({ id, sprite }) => [id, sprite.sheets.walk]));
  const updateEmployeeSchedules = playback && addEmployeeSchedules(
    container.parentElement!, hud, playback, world.destinos, portraits, id => followEmployee?.(id),
  );

  const viewport = { width: VIEW_WIDTH, height: VIEW_HEIGHT };
  const mv = new Miniverse({
    container,
    basePath,
    citizens,
    width: VIEW_WIDTH,
    height: VIEW_HEIGHT,
    tileSize: TILE_SIZE,
    pixelRatio: 2,
  });
  addCasinoFloor(mv, world, TILE_SIZE);
  const isInstallationSeat = (prop: Prop) => Boolean(prop.instalacion) && prop.imagen.startsWith('taburete-');
  const counters = new Set(['mostrador-bar', 'retorno-bar']);
  const imageNames = new Set(world.props.map(prop => prop.imagen).filter(name => !counters.has(name)));
  const installationImages = new Set(world.props.filter(prop => prop.instalacion).map(prop => prop.imagen));
  const seatImages = new Set(world.props.filter(isInstallationSeat).map(prop => prop.imagen));
  const closedFilter = 'grayscale(1) brightness(0.64) sepia(0.35) hue-rotate(184deg) saturate(2)';
  const images = new Map(await Promise.all(
    [...imageNames].map(async name => {
      const sprite = await loadCasinoProp(name, basePath);
      // Cache the palettes so the furniture layer draws without per-frame filters.
      const closed = installationImages.has(name) ? filterSprite(sprite, closedFilter) : undefined;
      const seat = seatImages.has(name) ? filterSprite(sprite, 'brightness(1.6) saturate(1.12)') : undefined;
      const closedSeat = seat ? filterSprite(seat, closedFilter) : undefined;
      const cardGame = name === 'poquer' ? 'poker' : name === 'blackjack' ? 'blackjack' : undefined;
      const pokerFelt = cardGame === 'poker' ? makePokerFelt(sprite) : undefined;
      return [name, { sprite, closed, seat, closedSeat, cardGame, pokerFelt }] as const;
    }),
  ));
  const furniture = world.props.map((prop, index) => {
    const imagesForProp = images.get(prop.imagen);
    const installationSeat = isInstallationSeat(prop);
    const image = installationSeat ? imagesForProp?.seat : imagesForProp?.sprite;
    const closed = installationSeat ? imagesForProp?.closedSeat : imagesForProp?.closed;
    const px = prop.imagen === 'bar' ? prop.ancho * TILE_SIZE : prop.px;
    const height = prop.altoPx ?? Math.round(image ? image.height * px / image.width : prop.fondo * TILE_SIZE);
    const sprite = image ?? makeCasinoCounter(px, height, prop.imagen === 'retorno-bar');
    return {
      ...prop,
      index,
      px,
      sprite,
      closed,
      cardGame: imagesForProp?.cardGame,
      pokerFelt: imagesForProp?.pokerFelt,
      left: (prop.x + prop.ancho / 2) * TILE_SIZE - px / 2 + (prop.offsetX ?? 0),
      bottom: (prop.y + prop.fondo) * TILE_SIZE + (prop.offsetY ?? 0),
      height,
    };
  }).sort((a, b) => a.bottom - b.bottom);
  const workstations = new Map<string, Workstation>();
  for (const [id, loc] of Object.entries(world.destinos)) {
    if (id.startsWith('grup_')) workstations.set(id, { facing: 'up' });
    if (id.startsWith('seguretat_')) {
      workstations.set(id, { facing: loc.x < world.destinos.entrada.x ? 'right' : 'left' });
    }
  }
  for (const prop of furniture) {
    if (!prop.instalacion || !['poquer', 'blackjack', 'ruleta'].includes(prop.imagen)) continue;
    const loc = world.destinos[prop.instalacion];
    const tileBottom = ((loc.llocCrupier ?? loc).y + 1) * TILE_SIZE;
    const tableTop = prop.bottom - prop.height;
    // Put the dealer behind the rail, with their hips just above the tabletop.
    const offsetY = Math.max(0, tableTop + TILE_SIZE - tileBottom);
    workstations.set(prop.instalacion, { facing: 'down', table: { installation: prop.instalacion, offsetY } });
  }
  const arrivalPlan = showArrivals ? planArrivals(furniture.filter(prop => isInstallationSeat(prop) && seatView(prop.imagen)),
    world.walkable, world.destinos.entrada, TILE_SIZE, TILE_SIZE) : undefined;
  const dayVisitors = playback?.clientes?.length ? await prepareDayVisitors(
    { clientes: playback.clientes, asientosClientes: playback.asientosClientes ?? {} },
    furniture.filter(prop => isInstallationSeat(prop) && seatView(prop.imagen)),
    basePath, CASINO_CHARACTER_SCALE, TILE_SIZE,
  ) : undefined;
  const firstFrame = playback?.franjas[0];
  const machineRoute = firstFrame?.rutas.find(route => route.destino?.startsWith('grup_'));
  const testGroup = machineRoute?.destino ?? firstFrame?.abiertas.find(id => id.startsWith('grup_')) ?? 'grup_1';
  const destinationEntries = Object.entries(world.destinos);
  const cabinets = showSeatTest ? furniture.filter(prop => prop.instalacion === testGroup) : [];
  const perRow = previewCharacter ? 1 : Math.ceil(VISITOR_CHARACTERS.length / 2);
  const frontSeats = cabinets.filter(prop => prop.imagen === 'taburete-alto-respaldo').slice(-perRow);
  const rearSeats = cabinets.filter(prop => prop.imagen === 'taburete-alto-frente').slice(-perRow);
  const machineSeats = [...frontSeats, ...rearSeats];
  const testTables = new Set(['poquer', 'blackjack', 'ruleta'].map(game =>
    destinationEntries.find(([id, loc]) => loc.juego === game && firstFrame?.abiertas.includes(id))?.[0]
      ?? destinationEntries.find(([, loc]) => loc.juego === game)?.[0]));
  const tableSeats = showSeatTest ? furniture.filter(prop =>
    prop.instalacion && testTables.has(prop.instalacion) && prop.imagen.startsWith('taburete-')) : [];
  const machineLeft = Math.min(...machineSeats.map(seat => seat.left));
  const machineRight = Math.max(...machineSeats.map(seat => seat.left + seat.px));
  const machineTop = Math.min(...machineSeats.map(seat => seat.bottom - seat.height));
  const machineBottom = Math.max(...machineSeats.map(seat => seat.bottom));
  const testFocus = machineSeats.length ? {
    x: (machineLeft + machineRight) / 2,
    y: (machineTop + machineBottom) / 2 - 36,
    width: machineRight - machineLeft + 220,
    height: machineBottom - machineTop + 180,
  } : undefined;
  const tableLeft = Math.min(...tableSeats.map(seat => seat.left));
  const tableRight = Math.max(...tableSeats.map(seat => seat.left + seat.px));
  const tableTop = Math.min(...tableSeats.map(seat => seat.bottom - seat.height));
  const tableBottom = Math.max(...tableSeats.map(seat => seat.bottom));
  const tableFocus = tableSeats.length ? {
    x: (tableLeft + tableRight) / 2,
    y: (tableTop + tableBottom) / 2 - 28,
    width: tableRight - tableLeft + 128,
    height: tableBottom - tableTop + 112,
  } : undefined;
  const seatedVisitors = new Map<typeof furniture[number], SeatedVisitor>();
  const occupiedInstallations = new Map<string, number>();
  const cardTables = new Set(furniture.flatMap(prop => prop.instalacion && prop.cardGame ? [prop.instalacion] : []));
  const cardDeals = new Map<string, number>();
  const activeMachines = new Map<typeof furniture[number], number>();
  const cabinetBySeat = new Map<typeof furniture[number], typeof furniture[number]>();
  const machineSprites = furniture.filter(prop => prop.imagen.startsWith('slot-pantalla-doble-'));
  for (const seat of furniture.filter(prop => prop.imagen.startsWith('taburete-alto-') && prop.instalacion)) {
    const side = seat.imagen === 'taburete-alto-respaldo' ? '-frontal' : '-trasera';
    const center = seat.left + seat.px / 2;
    let nearest = Infinity;
    for (const cabinet of machineSprites) {
      if (cabinet.instalacion !== seat.instalacion || !cabinet.imagen.endsWith(side)) continue;
      const gap = Math.abs(center - cabinet.left - cabinet.px / 2);
      if (gap >= nearest) continue;
      nearest = gap;
      cabinetBySeat.set(seat, cabinet);
    }
  }
  const cabinetGlow = makeFloorLight(true);
  const tableGlow = makeFloorLight(false);
  const floorLights = destinationEntries.filter(([, loc]) => loc.instalacion).map(([id]) => {
    const pieces = furniture.filter(p => p.instalacion === id && !isInstallationSeat(p));
    const left = Math.min(...pieces.map(p => p.left));
    const top = Math.min(...pieces.map(p => p.bottom - p.height));
    const right = Math.max(...pieces.map(p => p.left + p.px));
    const bottom = Math.max(...pieces.map(p => p.bottom));
    // Align the luminous outline to the furniture, leaving the halo outside.
    const outline = id.startsWith('grup_') ? cabinetGlow : tableGlow;
    return { id, ...outline(left, top, right - left, bottom - top) };
  });
  const viewSeatTest = document.createElement('button');
  const installationPlaques = destinationEntries.filter(([, loc]) => loc.instalacion).map(([id, loc]) => ({
    id,
    machine: id.startsWith('grup_'),
    // Keep table numbers clear of the dealers in the next row.
    x: ((loc.placa?.x ?? loc.x + 0.5) + (id.startsWith('taula_') ? 3 : 0)) * TILE_SIZE,
    y: (loc.placa?.y ?? loc.y) * TILE_SIZE,
  }));
  let opened = new Set(arrivalPlan?.guests.flatMap(({ seat }) => seat.instalacion ? [seat.instalacion] : []));
  let day: ReturnType<typeof startDayPlayback> | undefined;
  let seatedTime = 0;
  const motion = matchMedia('(prefers-reduced-motion: reduce)');

  function clearSeats() {
    seatedVisitors.clear();
    activeMachines.clear();
    occupiedInstallations.clear();
    cardDeals.clear();
  }

  function sit(seat: typeof furniture[number], sheet: SpriteSheet, index: number, since = seatedTime) {
    const view = seatView(seat.imagen);
    if (!view) return;
    const [cushionX, cushionY] = view.cushion ?? [0.5, 0.33];
    seatedVisitors.set(seat, {
      view,
      sheet,
      x: seat.left + seat.px * cushionX - sheet.renderWidth / 2,
      y: seat.bottom - seat.height * (1 - cushionY) - SEATED_HIP_Y * CASINO_CHARACTER_SCALE,
      frameOffset: index * 5,
    });
    if (seat.instalacion) {
      occupiedInstallations.set(seat.instalacion, (occupiedInstallations.get(seat.instalacion) ?? 0) + 1);
      if (cardTables.has(seat.instalacion)) {
        const firstDeal = cardDeals.get(seat.instalacion) ?? since;
        cardDeals.set(seat.instalacion, Math.min(firstDeal, since));
      }
    }
    const cabinet = cabinetBySeat.get(seat);
    if (cabinet) activeMachines.set(cabinet, since);
  }

  const arrivals = arrivalPlan ? await prepareArrivals(arrivalPlan, {
    basePath,
    scale: CASINO_CHARACTER_SCALE,
    startButton: next,
    statusBar,
    resetSeats: clearSeats,
    sit,
  }) : undefined;
  function drawSeatedVisitor(ctx: CanvasRenderingContext2D, visitor: SeatedVisitor) {
    const { x, y, view, frameOffset, sheet } = visitor;
    const { speed } = sheet.config.animations[view.animation];
    sheet.drawFrame(ctx, view.animation, Math.floor(seatedTime / speed) + frameOffset, x, y);
  }

  mv.addLayer({
    order: 5,
    render(ctx, delta) {
      seatedTime += delta;
      arrivals?.advance();
      const openedAtTime = day?.opened ?? opened;
      const staffed = day?.staffed;
      let walkers = arrivals?.walkers ?? [];
      if (day && dayVisitors) {
        seatedTime = day.minute / MINUTES_PER_SECOND;
        const scene = dayVisitors.at(day.minute, day.stepsPerSecond, day.duration);
        day.showVisitorCount(scene.seatedVisitors.length + scene.walkers.filter(walker => walker.y >= 0).length);
        clearSeats();
        for (const { route, seated, index, client } of scene.seatedVisitors) {
          sit(route.seat, seated, index, client.sentado / MINUTES_PER_SECOND);
        }
        walkers = scene.walkers;
      }
      let walkerIndex = 0;
      function drawWalkersBefore(bottom: number) {
        while (walkerIndex < walkers.length && walkers[walkerIndex].y <= bottom) {
          const { sheet, animation, frame, x, y } = walkers[walkerIndex++];
          sheet.drawFrame(ctx, animation, frame, x - sheet.renderWidth / 2, y - sheet.renderHeight);
        }
      }
      const { x, y, zoom } = mv.getCamera();
      const right = x + viewport.width / zoom;
      const lower = y + viewport.height / zoom;
      const dealersByTable = new Map<string, Citizen[]>();
      for (const citizen of mv.getCitizens()) {
        if (!citizen.visible || !citizen.dealerTable) continue;
        const dealers = dealersByTable.get(citizen.dealerTable) ?? [];
        dealers.push(citizen);
        dealersByTable.set(citizen.dealerTable, dealers);
      }
      for (const light of floorLights) {
        if (openedAtTime.has(light.id)) {
          ctx.drawImage(light.glow, light.x, light.y, light.width, light.height);
        }
      }
      for (const prop of furniture) {
        drawWalkersBefore(prop.bottom);
        const visitor = seatedVisitors.get(prop);
        if (visitor?.view.layer === 'front' && !arrivals && !(day && dayVisitors)) continue;
        const { sprite, closed, cardGame, pokerFelt, left, bottom, height, px, instalacion } = prop;
        const isTable = cardGame || prop.imagen === 'ruleta';
        const dealers = isTable && instalacion ? dealersByTable.get(instalacion) : undefined;
        if (!visitor && !dealers && (left > right || left + px < x || bottom < y || bottom - height > lower)) continue;
        const isOpen = instalacion && openedAtTime.has(instalacion);
        let dealElapsed: number | undefined;
        if (cardGame && isOpen) {
          const started = cardDeals.get(instalacion);
          dealElapsed = started === undefined ? staffed?.get(instalacion) : seatedTime - started;
        }
        const image = closed && instalacion && !isOpen ? closed
          : dealElapsed === undefined ? sprite : (pokerFelt ?? sprite);
        for (const dealer of dealers ?? []) dealer.draw(ctx);
        if (visitor?.view.layer === 'front') drawSeatedVisitor(ctx, visitor);
        ctx.drawImage(image, left, bottom - height, px, height);
        const machineStarted = activeMachines.get(prop);
        if (machineStarted !== undefined) drawActiveMachine(ctx, prop, seatedTime - machineStarted, motion.matches);
        if (dealElapsed !== undefined) {
          const drawDeal = cardGame === 'blackjack' ? drawBlackjackDeal : drawPokerDeal;
          drawDeal(ctx, prop, dealElapsed, motion.matches);
        } else if (prop.imagen === 'ruleta' && instalacion && occupiedInstallations.has(instalacion)) {
          drawActiveRoulette(ctx, prop, seatedTime, motion.matches);
        }
        // The table or machine can cover a visitor on its far side.
        if (visitor?.view.layer === 'rear') drawSeatedVisitor(ctx, visitor);
      }
      drawWalkersBefore(Infinity);
      for (const sign of world.rotulos ?? []) {
        drawPlaque(ctx, sign.x * TILE_SIZE, sign.y * TILE_SIZE, sign.texto);
      }
      if (!labels.checked) return;
      for (const { id, x: plaqueX, y: labelY, machine } of installationPlaques) {
        const plaqueY = showSeatTest && !previewCharacter && id === testGroup && seatedVisitors.size
          ? labelY - 38 : labelY;
        if (plaqueX < x - 100 || plaqueX > right + 100 || plaqueY < y - 16 || plaqueY > lower + 16) continue;
        drawInstallationState(ctx, plaqueX, plaqueY, id, openedAtTime.has(id), staffed?.has(id) ?? false,
          occupiedInstallations.get(id) ?? 0, machine, zoom);
      }
    },
  });
  if (showSeatTest || arrivals || dayVisitors) {
    mv.addLayer({
      order: 13,
      render(ctx) {
        for (const [seat, visitor] of seatedVisitors) {
          if (visitor.view.layer === 'rear' || ((arrivals || (day && dayVisitors)) && visitor.view.layer === 'front')) continue;
          drawSeatedVisitor(ctx, visitor);
          if (visitor.view.layer === 'front') {
            ctx.drawImage(seat.sprite, seat.left, seat.bottom - seat.height, seat.px, seat.height);
          }
        }
      },
    });
  }
  const { showOverview, focus, follow } = setupCamera(mv, world.walkable[0].length * TILE_SIZE,
    world.walkable.length * TILE_SIZE, world.destinos.entrada, TILE_SIZE, camera,
    viewport, container, arrivalPlan?.focus ?? tableFocus ?? dayVisitors?.focus ?? testFocus);
  followEmployee = id => {
    const employee = mv.getCitizen(id);
    if (employee) follow(() => employee.visible ? {
      x: employee.x + TILE_SIZE / 2,
      y: employee.y + TILE_SIZE - employee.spriteSheet.renderHeight / 2,
    } : undefined);
  };
  const initialView = url.searchParams.get('vista');
  for (const [id, label] of [
    ['descanso', 'Descanso'], ['camaras', 'Cámaras'], ['control_personal', 'Turnos'],
  ]) {
    const cells = world.destinos[id]?.celdas;
    if (!cells?.length) continue;
    const left = Math.min(...cells.map(cell => cell.x));
    const right = Math.max(...cells.map(cell => cell.x)) + 1;
    const top = Math.min(...cells.map(cell => cell.y));
    const bottom = Math.max(...cells.map(cell => cell.y)) + 1;
    const room = {
      x: (left + right) * TILE_SIZE / 2,
      y: (top + bottom) * TILE_SIZE / 2,
      width: (right - left + 2.5) * TILE_SIZE,
      height: (bottom - top + 2.5) * TILE_SIZE,
    };
    const button = document.createElement('button');
    button.type = 'button';
    button.dataset.casinoIcon = id;
    button.textContent = label;
    button.title = world.destinos[id].nombre;
    button.addEventListener('click', () => focus(room, true));
    rooms.append(button);
    if (initialView === id) focus(room, true);
  }
  await mv.start();
  if (!playback) {
    arrivals?.start();
    return;
  }

  function playDay() {
    day = startDayPlayback(playback!, mv, hud, statusBar, workstations, index => updateEmployeeSchedules?.(index));
  }

  const previewSeats = [...tableSeats, ...machineSeats];
  if (previewSeats.length && firstFrame) {
    const cast = previewCharacter ? previewSeats.map(() => previewCharacter)
      : [...selectCasinoVisitors(tableSeats.length), ...selectCasinoVisitors(machineSeats.length)];
    const sheets = new Map(await Promise.all([...new Set(cast)].map(async character => {
      const sheet = new SpriteSheet(casinoSeatedCharacter(character, CASINO_CHARACTER_SCALE));
      await sheet.load(basePath);
      return [character, sheet] as const;
    })));
    opened = new Set(firstFrame.abiertas);
    for (const employee of mv.getCitizens()) employee.visible = false;
    previewSeats.forEach((seat, index) => {
      sit(seat, sheets.get(cast[index])!, index);
      if (seat.instalacion) opened.add(seat.instalacion);
    });
    if (tableFocus && testFocus) {
      let showingTables = true;
      viewSeatTest.textContent = 'Ver máquinas';
      viewSeatTest.addEventListener('click', () => {
        showingTables = !showingTables;
        focus(showingTables ? tableFocus : testFocus);
        viewSeatTest.textContent = showingTables ? 'Ver máquinas' : 'Ver mesas';
      });
      actions.append(viewSeatTest);
    }
    const previewName = previewCharacter ? ` · ${previewCharacter[0].toUpperCase() + previewCharacter.slice(1)}` : '';
    statusBar.textContent = `Prueba de asiento${previewName} · ${tableSeats.length} en mesas · ${machineSeats.length} en máquinas`;
    next.disabled = false;
    next.addEventListener('click', () => {
      clearSeats();
      next.remove();
      viewSeatTest.remove();
      showOverview();
      playDay();
    }, { once: true });
  } else {
    playDay();
  }
}

function setupCamera(
  mv: Miniverse, worldWidth: number, worldHeight: number, entrance: Point,
  tileSize: number, controls: HTMLElement,
  viewport: { width: number; height: number }, container: HTMLElement, initialFocus?: CameraFocus,
) {
  const canvas = mv.getCanvas();
  const camera = mv.getCamera();
  let roomFocus: CameraFocus | undefined;
  let followTarget: (() => Point | undefined) | undefined;
  let minZoom = Math.min(viewport.width / worldWidth, viewport.height / worldHeight, MAX_ZOOM);
  canvas.tabIndex = 0;
  canvas.setAttribute('aria-label', 'Plano del casino. Usa las flechas para moverte y más o menos para acercarte o alejarte.');

  function bounded(position: number, room: number, view: number) {
    const remaining = room - view / camera.zoom;
    return remaining < 0 ? remaining / 2 : Math.max(0, Math.min(position, remaining));
  }

  function pan(x: number, y: number) {
    camera.snapTo(
      bounded(x, worldWidth, viewport.width),
      bounded(y, worldHeight, viewport.height),
    );
  }

  const overview = document.createElement('button');
  overview.dataset.casinoIcon = 'plano';
  const zoomOut = document.createElement('button');
  const zoomIn = document.createElement('button');
  zoomOut.className = zoomIn.className = 'casino-zoom';
  zoomOut.textContent = '−';
  zoomIn.textContent = '+';
  zoomOut.setAttribute('aria-label', 'Alejar cámara');
  zoomIn.setAttribute('aria-label', 'Acercar cámara');
  controls.append(zoomOut, zoomIn, overview);

  function updateControls() {
    overview.textContent = camera.zoom === minZoom ? 'Volver a la entrada' : 'Plano completo';
    zoomOut.disabled = camera.zoom === minZoom;
    zoomIn.disabled = camera.zoom === MAX_ZOOM;
  }

  function changeZoom(zoom: number, x = viewport.width / 2, y = viewport.height / 2) {
    followTarget = undefined;
    roomFocus = undefined;
    const anchor = camera.screenToWorld(x, y);
    camera.zoom = Math.max(minZoom, Math.min(MAX_ZOOM, zoom));
    pan(anchor.x - x / camera.zoom, anchor.y - y / camera.zoom);
    updateControls();
  }

  function focusEntrance() {
    followTarget = undefined;
    roomFocus = undefined;
    camera.zoom = Math.max(ENTRANCE_ZOOM, minZoom);
    pan((entrance.x + 0.5) * tileSize - viewport.width / (2 * camera.zoom),
      entrance.y * tileSize - viewport.height / (2 * camera.zoom));
    updateControls();
  }
  function showOverview() {
    followTarget = undefined;
    roomFocus = undefined;
    camera.zoom = minZoom;
    pan(0, 0);
    updateControls();
  }
  function focus(point: CameraFocus, fitOnResize = false) {
    followTarget = undefined;
    roomFocus = fitOnResize ? point : undefined;
    const fit = point.width
      ? Math.min(viewport.width / point.width, point.height ? viewport.height / point.height : MAX_ZOOM)
      : 2.15;
    camera.zoom = Math.max(minZoom, Math.min(MAX_ZOOM, fit));
    pan(point.x - viewport.width / (2 * camera.zoom), point.y - viewport.height / (2 * camera.zoom));
    updateControls();
  }
  function follow(position: () => Point | undefined) {
    const point = position();
    if (!point) return;
    followTarget = position;
    roomFocus = undefined;
    camera.zoom = Math.max(minZoom, Math.min(MAX_ZOOM, 2.15));
    updateControls();
    pan(point.x - viewport.width / (2 * camera.zoom), point.y - viewport.height / (2 * camera.zoom));
  }
  mv.addLayer({
    order: 99,
    render() {
      const point = followTarget?.();
      if (!point) {
        followTarget = undefined;
        return;
      }
      camera.setPosition(
        bounded(point.x - viewport.width / (2 * camera.zoom), worldWidth, viewport.width),
        bounded(point.y - viewport.height / (2 * camera.zoom), worldHeight, viewport.height),
      );
    },
  });
  overview.addEventListener('click', () => {
    if (camera.zoom === minZoom) focusEntrance();
    else showOverview();
  });
  zoomIn.addEventListener('click', () => changeZoom(camera.zoom * 1.3));
  zoomOut.addEventListener('click', () => changeZoom(camera.zoom / 1.3));
  canvas.addEventListener('wheel', event => {
    event.preventDefault();
    const bounds = canvas.getBoundingClientRect();
    changeZoom(camera.zoom * (event.deltaY < 0 ? 1.15 : 1 / 1.15),
      (event.clientX - bounds.left) * viewport.width / bounds.width,
      (event.clientY - bounds.top) * viewport.height / bounds.height);
  }, { passive: false });
  const view = new URLSearchParams(location.search).get('vista');
  if (view === 'plano' || view === null) showOverview();
  else focusEntrance();

  const resize = () => {
    const width = container.clientWidth;
    const height = container.clientHeight;
    if (!width || !height || (width === viewport.width && height === viewport.height)) return;
    const overviewWasActive = camera.zoom === minZoom;
    const center = camera.screenToWorld(viewport.width / 2, viewport.height / 2);
    viewport.width = width;
    viewport.height = height;
    mv.resizeViewport(width, height);
    minZoom = Math.min(width / worldWidth, height / worldHeight, MAX_ZOOM);
    if (overviewWasActive) showOverview();
    else if (roomFocus) focus(roomFocus, true);
    else {
      camera.zoom = Math.max(camera.zoom, minZoom);
      pan(center.x - width / (2 * camera.zoom), center.y - height / (2 * camera.zoom));
      updateControls();
    }
  };
  if (document.fullscreenEnabled) {
    const fullscreen = document.createElement('button');
    fullscreen.dataset.casinoIcon = 'pantalla';
    fullscreen.title = fullscreen.textContent = 'Pantalla completa';
    fullscreen.addEventListener('click', () => {
      const change = document.fullscreenElement
        ? document.exitFullscreen() : document.documentElement.requestFullscreen();
      void change.catch(error => console.warn('Pantalla completa:', error));
    });
    document.addEventListener('fullscreenchange', () => {
      fullscreen.title = fullscreen.textContent = document.fullscreenElement ? 'Salir de pantalla completa' : 'Pantalla completa';
    });
    controls.append(fullscreen);
  }
  new ResizeObserver(resize).observe(container);
  resize();
  if (view === null && initialFocus) focus(initialFocus, true);

  const arrows: Record<string, Point> = {
    ArrowLeft: { x: -1, y: 0 }, ArrowRight: { x: 1, y: 0 },
    ArrowUp: { x: 0, y: -1 }, ArrowDown: { x: 0, y: 1 },
  };
  canvas.addEventListener('keydown', event => {
    if (['+', '=', '-'].includes(event.key)) {
      event.preventDefault();
      changeZoom(camera.zoom * (event.key === '-' ? 1 / 1.3 : 1.3));
      return;
    }
    const step = arrows[event.key];
    if (!step) return;
    event.preventDefault();
    followTarget = undefined;
    roomFocus = undefined;
    pan(camera.x + step.x * tileSize, camera.y + step.y * tileSize);
  });

  let drag: { id: number; pointerX: number; pointerY: number; x: number; y: number } | null = null;
  canvas.addEventListener('pointerdown', event => {
    if (event.button !== 0 || drag) return;
    canvas.setPointerCapture(event.pointerId);
    drag = { id: event.pointerId, pointerX: event.clientX, pointerY: event.clientY, x: camera.x, y: camera.y };
  });
  canvas.addEventListener('pointermove', event => {
    if (!drag || drag.id !== event.pointerId) return;
    followTarget = undefined;
    roomFocus = undefined;
    const bounds = canvas.getBoundingClientRect();
    pan(drag.x - (event.clientX - drag.pointerX) * viewport.width / bounds.width / camera.zoom,
      drag.y - (event.clientY - drag.pointerY) * viewport.height / bounds.height / camera.zoom);
  });
  canvas.addEventListener('lostpointercapture', event => {
    if (drag?.id === event.pointerId) drag = null;
  });
  return { showOverview, focus, follow };
}
