import { Miniverse, SpriteSheet } from '@miniverse/core';
import type { SceneConfig, SpriteSheetConfig } from '@miniverse/core';
import { planArrivals, prepareArrivals } from './arrivalPreview';
import { SEATED_HIP_Y, seatView } from './seatedPreview';
import type { SeatView } from './seatedPreview';
import { createCasinoHud, drawActiveMachine, drawActiveRoulette, drawInstallationState } from './casinoPresentation';
import { addCasinoFloor, loadCasinoProp, makeCasinoCounter } from './casinoDecor';
import { addEmployeeSchedules } from './casinoStaff';
import {
  casinoSeatedCharacter, casinoStaffCharacters, casinoStaffRole, casinoWalkingCharacter, selectCasinoVisitors, VISITOR_CHARACTERS,
} from './casinoCharacters';
import type { StaffRole } from './casinoCharacters';
import { drawPokerDeal, makePokerFelt, pokerTableSprite } from './casinoPoker';
import { blackjackTableSprite, drawBlackjackDeal } from './casinoBlackjack';

type Point = { x: number; y: number };
type CameraFocus = Point & { width?: number; height?: number };
type Destination = Point & {
  nombre: string;
  tipo?: string;
  instalacion: boolean;
  placa?: Point;
  juego?: string;
  celdas?: Point[];
};
type Route = { empleado: string; destino: string; ruta: Point[]; distancia: number | null };
type Frame = { id: string; abiertas: string[]; rutas: Route[]; distancia_total: number };
type Playback = {
  version: number;
  mapa: string;
  revisionMapa: number;
  empleados: { id: string; nombre: string; inicio: Point }[];
  franjas: Frame[];
};

const LEGACY_CHARACTERS = ['morty', 'dexter', 'nova', 'rio'];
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
type CasinoWorld = {
  mapa: string;
  revision: number;
  walkable: boolean[][];
  destinos: Record<string, Destination>;
  props: Prop[];
  alfombras?: (Point & { ancho: number; fondo: number })[];
  rotulos?: (Point & { texto: string })[];
  paseo?: Point[];
  acceso?: Point[];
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
  ctx.font = 'bold 16px Georgia, serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  const width = Math.ceil(ctx.measureText(text).width) + 18;
  const left = Math.round(x - width / 2);
  const top = Math.round(y - height / 2);
  ctx.fillStyle = 'rgba(32, 19, 20, 0.94)';
  ctx.fillRect(left, top, width, height);
  ctx.strokeStyle = '#ba9059';
  ctx.lineWidth = 1;
  ctx.strokeRect(left + 0.5, top + 0.5, width - 1, height - 1);
  ctx.fillStyle = '#f5daa6';
  ctx.fillText(text, x, y + 0.5);
}

async function loadPlayback(basePath: string, routeFile: string, world: CasinoWorld): Promise<Playback> {
  const response = await fetch(`${basePath}/${routeFile}`, { cache: 'no-store' });
  if (!response.ok || !response.headers.get('content-type')?.includes('json')) {
    throw new Error(`Genera ${routeFile} con Python siguiendo miniverse/docs/casino.md.`);
  }
  const playback: Playback = await response.json();
  if (playback.version !== 1 || playback.mapa !== world.mapa
      || playback.revisionMapa !== world.revision || !playback.franjas.length) {
    throw new Error(`Vuelve a generar ${routeFile} para usar el plano actual del casino.`);
  }
  return playback;
}

export async function startCasino(
  container: HTMLElement,
  statusBar: HTMLElement,
  worldSelect: HTMLSelectElement,
  scene: SceneConfig,
  world: CasinoWorld,
  basePath: string,
  assetPath: string,
) {
  document.body.classList.add('casino');
  const compact = world.mapa === 'casino';
  const { actions, camera, hud } = createCasinoHud(worldSelect, statusBar, compact);
  const next = document.createElement('button');
  next.className = 'casino-primary';
  next.textContent = 'Siguiente franja';
  next.disabled = true;
  actions.append(next);

  const url = new URL(window.location.href);
  const test = url.searchParams.get('prueba');
  const showArrivals = compact && test === 'llegadas';
  const previewCharacter = [...LEGACY_CHARACTERS, ...VISITOR_CHARACTERS]
    .find(sprite => sprite === url.searchParams.get('personaje'));
  const shortShift = test === 'turno-corto';
  const showSeatTest = compact && (test === null || test === 'asiento');
  if (showArrivals) {
    next.textContent = 'Iniciar llegadas';
  } else if (!compact) {
    const changeTest = document.createElement('button');
    changeTest.textContent = shortShift ? 'Cargar prueba de mañana' : 'Cargar prueba de tarde';
    changeTest.addEventListener('click', () => {
      url.searchParams.set('prueba', shortShift ? 'manana' : 'turno-corto');
      window.location.assign(url.href);
    });
    actions.append(changeTest);
  }
  const playback = showArrivals ? undefined : await loadPlayback(
    basePath, shortShift ? 'rutas-turno-corto.json' : 'rutas.json', world,
  );
  let followEmployee: ((id: string) => void) | undefined;
  const updateEmployeeSchedules = playback && addEmployeeSchedules(
    container, hud, playback, world.destinos, id => followEmployee?.(id),
  );

  scene.walkable = world.walkable;
  const employees = playback?.empleados ?? [];
  const staffCharacters = casinoStaffCharacters(employees.map(employee => employee.id));
  const uniforms = new Map<string, { config: SpriteSheetConfig; sheet?: SpriteSheet }>();
  const renderScale = compact ? CASINO_CHARACTER_SCALE : 1;
  function getUniformKey(employee: string, role: StaffRole) {
    const character = staffCharacters.get(employee)!;
    const key = `${character}:${role}`;
    if (!uniforms.has(key)) uniforms.set(key, { config: casinoWalkingCharacter(character, renderScale, role) });
    return key;
  }
  const citizens = employees.map((employee, index) => {
    const position = `empleado_${index}`;
    scene.locations[position] = { ...employee.inicio, label: employee.nombre };
    const rest = world.destinos.descanso;
    const startsOnBreak = rest && employee.inicio.x === rest.x && employee.inicio.y === rest.y;
    return {
      agentId: employee.id,
      name: employee.nombre,
      position,
      moveSpeed: 4,
      sprite: getUniformKey(employee.id, startsOnBreak ? 'descanso' : 'personal'),
      externalMovement: true,
    };
  });
  const viewport = { width: VIEW_WIDTH, height: VIEW_HEIGHT };
  const mv = new Miniverse({
    container,
    world: world.mapa,
    scene: 'main',
    sceneConfig: { ...scene, tiles: {} },
    signal: { type: 'mock', mockData: () => [] },
    autoSpawn: false,
    citizens,
    spriteSheets: Object.fromEntries([...uniforms].map(([key, { config }]) => [key, config])),
    width: VIEW_WIDTH,
    height: VIEW_HEIGHT,
    scale: 1,
    pixelRatio: 2,
  });
  addCasinoFloor(mv, scene, world);
  const isInstallationSeat = (prop: Prop) => compact
    && Boolean(prop.instalacion) && prop.imagen.startsWith('taburete-');
  const counters = new Set(['mostrador-bar', 'retorno-bar']);
  const imageNames = new Set(world.props.map(prop => prop.imagen).filter(name => !counters.has(name)));
  const installationImages = new Set(world.props.filter(prop => prop.instalacion).map(prop => prop.imagen));
  const seatImages = new Set(world.props.filter(isInstallationSeat).map(prop => prop.imagen));
  const closedFilter = world.mapa === 'casino' ? 'grayscale(1) brightness(0.53)' : 'brightness(0.73)';
  const images = new Map(await Promise.all(
    [...imageNames].map(async name => {
      const sprite = await loadCasinoProp(name, assetPath);
      // Cache the palettes so the furniture layer draws without per-frame filters.
      const closed = installationImages.has(name) ? filterSprite(sprite, closedFilter) : undefined;
      const seat = seatImages.has(name) ? filterSprite(sprite, 'brightness(1.6) saturate(1.12)') : undefined;
      const closedSeat = seat ? filterSprite(seat, closedFilter) : undefined;
      const cardGame = pokerTableSprite(name) ? 'poker' : blackjackTableSprite(name) ? 'blackjack' : undefined;
      const pokerFelt = cardGame === 'poker' ? makePokerFelt(sprite, name === 'mesa-plano-poquer') : undefined;
      return [name, { sprite, closed, seat, closedSeat, cardGame, pokerFelt }] as const;
    }),
  ));
  const furniture = world.props.map(prop => {
    const imagesForProp = images.get(prop.imagen);
    const installationSeat = isInstallationSeat(prop);
    const image = installationSeat ? imagesForProp?.seat : imagesForProp?.sprite;
    const closed = installationSeat ? imagesForProp?.closedSeat : imagesForProp?.closed;
    const px = prop.imagen === 'bar' ? prop.ancho * scene.tileWidth
      : prop.imagen === 'palmera-dorada' ? Math.round(prop.px * 1.25) : prop.px;
    const height = prop.altoPx ?? Math.round(image ? image.height * px / image.width : prop.fondo * scene.tileHeight);
    const sprite = image ?? makeCasinoCounter(px, height, prop.imagen === 'retorno-bar');
    return {
      ...prop,
      px,
      sprite,
      closed,
      cardGame: imagesForProp?.cardGame,
      pokerFelt: imagesForProp?.pokerFelt,
      left: (prop.x + prop.ancho / 2) * scene.tileWidth - px / 2 + (prop.offsetX ?? 0),
      bottom: (prop.y + prop.fondo) * scene.tileHeight + (prop.offsetY ?? 0),
      height,
    };
  }).sort((a, b) => a.bottom - b.bottom);
  const arrivalPlan = showArrivals ? planArrivals(furniture.filter(prop => isInstallationSeat(prop) && seatView(prop.imagen)),
    world.walkable, world.destinos.entrada, scene.tileWidth, scene.tileHeight) : undefined;
  const firstFrame = playback?.franjas[0];
  const machineRoute = firstFrame?.rutas.find(route => route.destino.startsWith('grup_'));
  const testGroup = machineRoute?.destino ?? firstFrame?.abiertas.find(id => id.startsWith('grup_')) ?? 'grup_1';
  const testSeats = showSeatTest ? furniture.filter(prop =>
    prop.instalacion === testGroup && prop.imagen === 'taburete-alto-respaldo') : [];
  const testSeat = testSeats[testSeats.length - 1];
  const destinationEntries = Object.entries(world.destinos);
  const rearTestSeats = showSeatTest ? furniture.filter(prop =>
    prop.instalacion === testGroup && prop.imagen === 'taburete-alto-frente') : [];
  const rearTestSeat = rearTestSeats[rearTestSeats.length - 1];
  const testTables = new Set(['poquer', 'blackjack', 'ruleta'].map(game =>
    destinationEntries.find(([id, loc]) => loc.juego === game && firstFrame?.abiertas.includes(id))?.[0]
      ?? destinationEntries.find(([, loc]) => loc.juego === game)?.[0]));
  const tableSeats = showSeatTest ? furniture.filter(prop =>
    prop.instalacion && testTables.has(prop.instalacion) && prop.imagen.startsWith('taburete-')) : [];
  const testFocus = testSeat ? {
    x: testSeat.left + testSeat.px / 2,
    y: rearTestSeat ? (rearTestSeat.bottom + testSeat.bottom) / 2 - 36 : testSeat.bottom - testSeat.height,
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
  const viewSeatTest = document.createElement('button');
  const installationPlaques = destinationEntries.filter(([, loc]) => loc.instalacion).map(([id, loc]) => ({
    id,
    machine: id.startsWith('grup_') || id.startsWith('maquinas_'),
    x: (loc.placa?.x ?? loc.x + 0.5) * scene.tileWidth,
    y: (loc.placa?.y ?? loc.y) * scene.tileHeight,
  }));
  let opened = new Set(arrivalPlan?.guests.flatMap(({ seat }) => seat.instalacion ? [seat.instalacion] : []));
  let staffRoutes: Route[] = [];
  let seatedTime = 0;
  const motion = matchMedia('(prefers-reduced-motion: reduce)');

  function clearSeats() {
    seatedVisitors.clear();
    activeMachines.clear();
    occupiedInstallations.clear();
    cardDeals.clear();
  }

  function sit(seat: typeof furniture[number], sheet: SpriteSheet, index: number) {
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
      if (cardTables.has(seat.instalacion) && !cardDeals.has(seat.instalacion)) {
        cardDeals.set(seat.instalacion, seatedTime);
      }
    }
    const cabinet = cabinetBySeat.get(seat);
    if (cabinet) activeMachines.set(cabinet, seatedTime);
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
      const staffed = new Set(staffRoutes.filter(route => !mv.getCitizen(route.empleado)?.isMoving())
        .map(route => route.destino));
      for (const id of staffed) {
        if (cardTables.has(id) && !cardDeals.has(id)) cardDeals.set(id, seatedTime);
      }
      const walkers = arrivals?.walkers ?? [];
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
      for (const prop of furniture) {
        drawWalkersBefore(prop.bottom);
        const visitor = seatedVisitors.get(prop);
        if (visitor?.view.layer === 'front' && !arrivals) continue;
        const { sprite, closed, cardGame, pokerFelt, left, bottom, height, px, instalacion } = prop;
        if (!visitor && (left > right || left + px < x || bottom < y || bottom - height > lower)) continue;
        const isOpen = instalacion && opened.has(instalacion);
        const dealStarted = cardGame && isOpen ? cardDeals.get(instalacion) : undefined;
        const image = closed && instalacion && !isOpen ? closed
          : dealStarted === undefined ? sprite : (pokerFelt ?? sprite);
        if (visitor?.view.layer === 'front') drawSeatedVisitor(ctx, visitor);
        ctx.drawImage(image, left, bottom - height, px, height);
        const machineStarted = activeMachines.get(prop);
        if (machineStarted !== undefined) drawActiveMachine(ctx, prop, seatedTime - machineStarted, motion.matches);
        if (dealStarted !== undefined) {
          const drawDeal = cardGame === 'blackjack' ? drawBlackjackDeal : drawPokerDeal;
          drawDeal(ctx, prop, seatedTime - dealStarted, motion.matches);
        } else if (prop.imagen === 'ruleta' && instalacion && occupiedInstallations.has(instalacion)) {
          drawActiveRoulette(ctx, prop, seatedTime, motion.matches);
        }
        // The table or machine can cover a visitor on its far side.
        if (visitor?.view.layer === 'rear') drawSeatedVisitor(ctx, visitor);
      }
      drawWalkersBefore(Infinity);
      for (const sign of world.rotulos ?? []) {
        drawPlaque(ctx, sign.x * scene.tileWidth, sign.y * scene.tileHeight, sign.texto);
      }
      for (const { id, x: plaqueX, y: plaqueY, machine } of installationPlaques) {
        if (plaqueX < x - 100 || plaqueX > right + 100 || plaqueY < y - 16 || plaqueY > lower + 16) continue;
        drawInstallationState(ctx, plaqueX, plaqueY, id, opened.has(id), staffed.has(id),
          occupiedInstallations.get(id) ?? 0, machine);
      }
    },
  });
  if (showSeatTest || arrivals) {
    mv.addLayer({
      order: 13,
      render(ctx) {
        for (const [seat, visitor] of seatedVisitors) {
          if (visitor.view.layer === 'rear' || (arrivals && visitor.view.layer === 'front')) continue;
          drawSeatedVisitor(ctx, visitor);
          if (visitor.view.layer === 'front') {
            ctx.drawImage(seat.sprite, seat.left, seat.bottom - seat.height, seat.px, seat.height);
          }
        }
      },
    });
  }
  const { showOverview, focus, follow } = setupCamera(mv, world.walkable[0].length * scene.tileWidth,
    world.walkable.length * scene.tileHeight, world.destinos.entrada, scene.tileHeight, camera,
    viewport, container, arrivalPlan?.focus ?? tableFocus ?? testFocus);
  followEmployee = id => {
    const employee = mv.getCitizen(id);
    if (employee) follow(() => ({ x: employee.x + employee.spriteSheet.renderWidth / 2, y: employee.y + employee.spriteSheet.renderHeight / 2 }));
  };
  const initialView = url.searchParams.get('vista');
  for (const [id, label] of [
    ['descanso', 'Sala de descanso'], ['camaras', 'Sala de cámaras'], ['control_personal', 'Control de torns'],
  ]) {
    const cells = compact ? world.destinos[id]?.celdas : undefined;
    if (!cells?.length) continue;
    const left = Math.min(...cells.map(cell => cell.x));
    const right = Math.max(...cells.map(cell => cell.x)) + 1;
    const top = Math.min(...cells.map(cell => cell.y));
    const bottom = Math.max(...cells.map(cell => cell.y)) + 1;
    const room = {
      x: (left + right) * scene.tileWidth / 2,
      y: (top + bottom) * scene.tileHeight / 2,
      width: (right - left + 2.5) * scene.tileWidth,
      height: (bottom - top + 2.5) * scene.tileHeight,
    };
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = label;
    button.addEventListener('click', () => focus(room, true));
    camera.append(button);
    if (initialView === id) focus(room, true);
  }
  await mv.start();
  if (!playback) {
    next.disabled = false;
    return;
  }

  const frames = playback.franjas;
  for (const { agentId, sprite } of citizens) uniforms.get(sprite)!.sheet = mv.getCitizen(agentId)!.spriteSheet;
  for (const frame of frames) {
    for (const { empleado, destino } of frame.rutas) {
      getUniformKey(empleado, casinoStaffRole(destino, world.destinos[destino]?.tipo));
    }
  }
  await Promise.all([...uniforms.values()].map(async outfit => {
    if (outfit.sheet) return;
    const sheet = new SpriteSheet(outfit.config);
    await sheet.load(basePath);
    if (sheet.getImage('walk')) outfit.sheet = sheet;
  }));
  let frameIndex = -1;
  let ready = false;
  function showNextFrame() {
    const frame = frames[frameIndex + 1];
    if (!ready || !frame || mv.getCitizens().some(citizen => citizen.isMoving())) return;
    if (seatedVisitors.size) {
      clearSeats();
      for (const employee of mv.getCitizens()) employee.visible = true;
      viewSeatTest.remove();
      next.textContent = 'Siguiente franja';
      showOverview();
    }
    frameIndex++;
    updateEmployeeSchedules?.(frameIndex);
    opened = new Set(frame.abiertas);
    cardDeals.clear();
    staffRoutes = frame.rutas.filter(route => route.distancia !== null && opened.has(route.destino));
    const status = [
      `Franja ${frame.id}`,
      `${frame.distancia_total} pasos en total`,
    ];
    if (compact) {
      const tables = frame.abiertas.filter(id => id.startsWith('taula_')).length;
      status.push(`${tables} mesas abiertas · ${opened.size - tables} grupos abiertos`);
    } else {
      status.push(`${opened.size} de ${installationPlaques.length} instalaciones abiertas`);
    }
    for (const route of frame.rutas) {
      const citizen = mv.getCitizen(route.empleado)!;
      const destination = world.destinos[route.destino];
      const task = route.distancia === null ? `Sin ruta a ${destination.nombre}` : destination.nombre;
      const role = casinoStaffRole(route.destino, destination.tipo);
      const uniform = uniforms.get(getUniformKey(route.empleado, role))?.sheet;
      if (uniform) citizen.setSpriteSheet(uniform);
      citizen.updateState('idle', task, 1);
      citizen.walkTo(route.ruta);
    }
    statusBar.replaceChildren(...status.map(label => {
      const span = document.createElement('span');
      span.textContent = label;
      return span;
    }));
    next.disabled = true;
  }

  mv.addLayer({
    order: 30,
    render() {
      next.disabled = !ready || frameIndex >= frames.length - 1
        || mv.getCitizens().some(citizen => citizen.isMoving());
    },
  });
  next.addEventListener('click', showNextFrame);
  const machineSeats = [testSeat, rearTestSeat].filter(seat => seat !== undefined);
  const previewSeats = [...tableSeats, ...machineSeats];
  if (previewSeats.length && firstFrame) {
    const cast = previewCharacter ? previewSeats.map(() => previewCharacter) : selectCasinoVisitors(previewSeats.length);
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
    next.textContent = 'Iniciar simulación';
    ready = true;
    next.disabled = false;
  } else {
    ready = true;
    showNextFrame();
  }
}

function setupCamera(
  mv: Miniverse, worldWidth: number, worldHeight: number, entrance: Point,
  tileSize: number, controls: HTMLElement,
  viewport: { width: number; height: number }, container?: HTMLElement, initialFocus?: CameraFocus,
) {
  const canvas = mv.getCanvas();
  const camera = mv.getCamera();
  let roomFocus: CameraFocus | undefined;
  let followTarget: (() => Point) | undefined;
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
    pan((entrance.x + 0.5) * tileSize - viewport.width / ((container ? 2 : 4) * camera.zoom),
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
  function follow(position: () => Point) {
    followTarget = position;
    roomFocus = undefined;
    camera.zoom = Math.max(minZoom, Math.min(MAX_ZOOM, 2.15));
    updateControls();
    const point = position();
    pan(point.x - viewport.width / (2 * camera.zoom), point.y - viewport.height / (2 * camera.zoom));
  }
  mv.addLayer({
    order: 99,
    render() {
      if (!followTarget) return;
      const point = followTarget();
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
  if (view === 'plano' || (container && view === null)) showOverview();
  else focusEntrance();

  if (container) {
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
      fullscreen.textContent = 'Pantalla completa';
      fullscreen.addEventListener('click', () => {
        const change = document.fullscreenElement
          ? document.exitFullscreen() : document.documentElement.requestFullscreen();
        void change.catch(error => console.warn('Pantalla completa:', error));
      });
      document.addEventListener('fullscreenchange', () => {
        fullscreen.textContent = document.fullscreenElement ? 'Salir de pantalla completa' : 'Pantalla completa';
      });
      controls.append(fullscreen);
    }
    new ResizeObserver(resize).observe(container);
    resize();
  }
  if (view === null && initialFocus) focus(initialFocus);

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
