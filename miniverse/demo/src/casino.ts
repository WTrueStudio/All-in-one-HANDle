import { Miniverse, SpriteSheet, createStandardSpriteConfig } from '@miniverse/core';
import type { SceneConfig } from '@miniverse/core';
import { planArrivals, prepareArrivals } from './arrivalPreview';
import { SEATED_HIP_Y, seatView, seatedCharacter } from './seatedPreview';
import type { SeatView } from './seatedPreview';

type Point = { x: number; y: number };
type CameraFocus = Point & { width?: number; height?: number };
type Destination = Point & {
  nombre: string;
  instalacion: boolean;
  placa?: Point;
  juego?: string;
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

const SPRITES = ['morty', 'dexter', 'nova', 'rio'];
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

function drawPlaque(ctx: CanvasRenderingContext2D, x: number, y: number, text: string, open?: boolean) {
  const isUnit = open !== undefined;
  const height = isUnit ? 28 : 23;
  ctx.font = isUnit ? 'bold 21px monospace' : 'bold 16px Georgia, serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  const width = Math.ceil(ctx.measureText(text).width) + (isUnit ? 28 : 18);
  const left = Math.round(x - width / 2);
  const top = Math.round(y - height / 2);
  ctx.fillStyle = 'rgba(32, 19, 20, 0.94)';
  ctx.fillRect(left, top, width, height);
  ctx.strokeStyle = isUnit && !open ? '#787473' : '#ba9059';
  ctx.lineWidth = 1;
  ctx.strokeRect(left + 0.5, top + 0.5, width - 1, height - 1);
  if (isUnit) {
    ctx.fillStyle = open ? '#a7e499' : '#a9a7a5';
    ctx.fillRect(left + 7, Math.round(y) - 4, 8, 8);
  }
  ctx.fillStyle = isUnit && !open ? '#d2d0ce' : '#f5daa6';
  ctx.fillText(text, x + (isUnit ? 7 : 0), y + 0.5);
}

function carpetPath(points: Point[], tileSize: number, closed: boolean) {
  const path = new Path2D();
  const midpoint = (a: Point, b: Point) => ({
    x: (a.x + b.x) * tileSize / 2,
    y: (a.y + b.y) * tileSize / 2,
  });
  const first = points[0];
  const last = points[points.length - 1];
  const start = closed ? midpoint(last, first) : { x: first.x * tileSize, y: first.y * tileSize };
  path.moveTo(start.x, start.y);
  for (let i = closed ? 0 : 1; i < (closed ? points.length : points.length - 1); i++) {
    const point = points[i];
    const end = midpoint(point, points[(i + 1) % points.length]);
    path.quadraticCurveTo(point.x * tileSize, point.y * tileSize, end.x, end.y);
  }
  if (closed) path.closePath();
  else path.lineTo(last.x * tileSize, last.y * tileSize);
  return path;
}

async function addFloorDetails(mv: Miniverse, scene: SceneConfig, world: CasinoWorld) {
  if (world.paseo && world.acceso) {
    const texture = new Image();
    texture.src = scene.tiles.pasillo;
    await texture.decode();
    const loop = carpetPath(world.paseo, scene.tileWidth, true);
    const entrance = carpetPath(world.acceso, scene.tileWidth, false);
    let pattern: CanvasPattern | null = null;
    mv.addLayer({
      order: 1,
      render(ctx) {
        pattern ??= ctx.createPattern(texture, 'repeat');
        if (!pattern) return;
        ctx.strokeStyle = pattern;
        ctx.lineWidth = scene.tileWidth * 2.8;
        ctx.lineJoin = 'round';
        ctx.stroke(loop);
        ctx.stroke(entrance);
      },
    });
  }

  const width = world.walkable[0].length * scene.tileWidth;
  const height = world.walkable.length * scene.tileHeight;
  const ambient = document.createElement('canvas');
  ambient.width = width / 4;
  ambient.height = height / 4;
  const lighting = ambient.getContext('2d')!;
  lighting.scale(0.25, 0.25);
  lighting.fillStyle = 'rgba(255, 164, 107, 0.13)';
  lighting.fillRect(0, 0, width, height);
  for (const light of world.luces) {
    const x = light.x * scene.tileWidth;
    const y = light.y * scene.tileHeight;
    const radius = light.radio * scene.tileWidth;
    const pool = lighting.createRadialGradient(x, y, 0, x, y, radius);
    pool.addColorStop(0, 'rgba(255, 194, 109, 0.24)');
    pool.addColorStop(0.52, 'rgba(255, 155, 79, 0.09)');
    pool.addColorStop(1, 'rgba(255, 155, 79, 0)');
    lighting.fillStyle = pool;
    lighting.fillRect(x - radius, y - radius, radius * 2, radius * 2);
  }
  mv.addLayer({
    order: 2,
    render(ctx) {
      ctx.globalCompositeOperation = 'screen';
      ctx.imageSmoothingEnabled = true;
      ctx.drawImage(ambient, 0, 0, width, height);
    },
  });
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
  const fillViewport = world.mapa === 'casino';
  document.body.classList.toggle('casino-viewport', fillViewport);
  document.querySelector('h1')!.textContent = worldSelect.selectedOptions[0]?.text ?? 'Casino';
  document.querySelector('.subtitle')!.textContent = 'Arrastra para moverte · Usa la rueda o los botones para acercarte';
  const controls = worldSelect.parentElement!;
  if (fillViewport) {
    // Keep the HUD outside the normal viewport and overlay it in browser fullscreen.
    const hud = document.createElement('div');
    hud.className = 'casino-hud';
    controls.before(hud);
    hud.append(controls, statusBar);
  }
  controls.querySelectorAll('button').forEach(button => { button.hidden = true; });
  const next = document.createElement('button');
  next.textContent = 'Siguiente franja';
  next.disabled = true;
  controls.append(next);

  const url = new URL(window.location.href);
  const test = url.searchParams.get('prueba');
  const showArrivals = fillViewport && test === 'llegadas';
  const previewCharacter = SPRITES.find(sprite => sprite === url.searchParams.get('personaje')) ?? 'morty';
  const shortShift = test === 'turno-corto';
  const showSeatTest = fillViewport && (test === null || test === 'asiento');
  if (showArrivals) {
    next.textContent = 'Iniciar llegadas';
  } else {
    const changeTest = document.createElement('button');
    changeTest.textContent = shortShift ? 'Cargar prueba de mañana' : 'Cargar prueba de tarde';
    changeTest.addEventListener('click', () => {
      url.searchParams.set('prueba', shortShift ? 'manana' : 'turno-corto');
      window.location.assign(url.href);
    });
    controls.append(changeTest);
  }
  const playback = showArrivals ? undefined : await loadPlayback(
    basePath, shortShift ? 'rutas-turno-corto.json' : 'rutas.json', world,
  );

  scene.walkable = world.walkable;
  const citizens = (playback?.empleados ?? []).map((employee, index) => {
    const position = `empleado_${index}`;
    scene.locations[position] = { ...employee.inicio, label: employee.nombre };
    return {
      agentId: employee.id,
      name: employee.nombre,
      position,
      moveSpeed: 4,
      sprite: SPRITES[index % SPRITES.length],
      externalMovement: true,
    };
  });
  const viewport = { width: VIEW_WIDTH, height: VIEW_HEIGHT };
  const mv = new Miniverse({
    container,
    world: world.mapa,
    scene: 'main',
    sceneConfig: scene,
    signal: { type: 'mock', mockData: () => [] },
    autoSpawn: false,
    citizens,
    spriteSheets: Object.fromEntries(SPRITES.map(sprite => [sprite, {
      ...createStandardSpriteConfig(sprite),
      renderScale: world.mapa === 'casino' ? CASINO_CHARACTER_SCALE : 1,
    }])),
    width: VIEW_WIDTH,
    height: VIEW_HEIGHT,
    scale: fillViewport ? 1 : 1.5,
    pixelRatio: 2,
  });
  await addFloorDetails(mv, scene, world);
  const isInstallationSeat = (prop: Prop) => world.mapa === 'casino'
    && Boolean(prop.instalacion) && prop.imagen.startsWith('taburete-');
  const imageNames = new Set(world.props.map(prop => prop.imagen));
  const installationImages = new Set(world.props.filter(prop => prop.instalacion).map(prop => prop.imagen));
  const seatImages = new Set(world.props.filter(isInstallationSeat).map(prop => prop.imagen));
  const closedFilter = world.mapa === 'casino' ? 'grayscale(1) brightness(0.53)' : 'brightness(0.73)';
  const images = new Map(await Promise.all(
    [...imageNames].map(async name => {
      const sprite = new Image();
      sprite.src = `${assetPath}/props/${name}.png`;
      await sprite.decode();
      // Cache the palettes so the furniture layer draws without per-frame filters.
      const closed = installationImages.has(name) ? filterSprite(sprite, closedFilter) : undefined;
      const seat = seatImages.has(name) ? filterSprite(sprite, 'brightness(1.6) saturate(1.12)') : undefined;
      const closedSeat = seat ? filterSprite(seat, closedFilter) : undefined;
      return [name, { sprite, closed, seat, closedSeat }] as const;
    }),
  ));
  const furniture = world.props.map(prop => {
    const imagesForProp = images.get(prop.imagen)!;
    const installationSeat = isInstallationSeat(prop);
    const sprite = installationSeat ? imagesForProp.seat! : imagesForProp.sprite;
    const closed = installationSeat ? imagesForProp.closedSeat : imagesForProp.closed;
    const height = prop.altoPx ?? Math.round(sprite.height * prop.px / sprite.width);
    return {
      ...prop,
      sprite,
      closed,
      left: (prop.x + prop.ancho / 2) * scene.tileWidth - prop.px / 2 + (prop.offsetX ?? 0),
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
  const seatedSheet = new SpriteSheet(seatedCharacter(previewCharacter, CASINO_CHARACTER_SCALE));
  const seatedVisitors = new Map<typeof furniture[number], SeatedVisitor>();
  const viewSeatTest = document.createElement('button');
  const installationPlaques = destinationEntries.flatMap(([id, loc]) =>
    loc.placa ? [{ id, ...loc.placa }] : []);
  let opened = new Set(arrivalPlan?.guests.flatMap(({ seat }) => seat.instalacion ? [seat.instalacion] : []));
  let seatedTime = 0;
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
  }

  const arrivals = arrivalPlan ? await prepareArrivals(arrivalPlan, {
    basePath,
    scale: CASINO_CHARACTER_SCALE,
    startButton: next,
    statusBar,
    resetSeats: () => seatedVisitors.clear(),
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
        const { sprite, closed, left, bottom, height, px, instalacion } = prop;
        if (!visitor && (left > right || left + px < x || bottom < y || bottom - height > lower)) continue;
        const image = closed && instalacion && !opened.has(instalacion) ? closed : sprite;
        if (visitor?.view.layer === 'front') drawSeatedVisitor(ctx, visitor);
        ctx.drawImage(image, left, bottom - height, px, height);
        // The table or machine can cover a visitor on its far side.
        if (visitor?.view.layer === 'rear') drawSeatedVisitor(ctx, visitor);
      }
      drawWalkersBefore(Infinity);
      for (const sign of world.rotulos ?? []) {
        drawPlaque(ctx, sign.x * scene.tileWidth, sign.y * scene.tileHeight, sign.texto);
      }
      for (const plaque of installationPlaques) {
        drawPlaque(ctx, plaque.x * scene.tileWidth, plaque.y * scene.tileHeight,
          plaque.id, opened.has(plaque.id));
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
  const { showOverview, focus } = setupCamera(mv, world.walkable[0].length * scene.tileWidth,
    world.walkable.length * scene.tileHeight, world.destinos.entrada, scene.tileHeight, controls,
    viewport, fillViewport ? container : undefined, arrivalPlan?.focus ?? tableFocus ?? testFocus);
  await mv.start();
  if (!playback) {
    next.disabled = false;
    return;
  }

  const frames = playback.franjas;
  let frameIndex = -1;
  let ready = false;
  function showNextFrame() {
    const frame = frames[frameIndex + 1];
    if (!ready || !frame || mv.getCitizens().some(citizen => citizen.isMoving())) return;
    if (seatedVisitors.size) {
      seatedVisitors.clear();
      for (const employee of mv.getCitizens()) employee.visible = true;
      viewSeatTest.remove();
      next.textContent = 'Siguiente franja';
      showOverview();
    }
    frameIndex++;
    opened = new Set(frame.abiertas);
    const status = [
      `Franja ${frame.id}`,
      `${frame.distancia_total} pasos en total`,
    ];
    if (installationPlaques.length) {
      const tables = frame.abiertas.filter(id => id.startsWith('taula_')).length;
      status.push(`Mesas abiertas ${tables} · Grupos abiertos ${opened.size - tables}`,
        'Verde: abierto · Gris: cerrado');
    } else {
      status.push(`${opened.size} de ${destinationEntries.filter(([, loc]) => loc.instalacion).length} instalaciones abiertas`);
    }
    for (const route of frame.rutas) {
      const citizen = mv.getCitizen(route.empleado)!;
      const destination = world.destinos[route.destino];
      const task = route.distancia === null ? `Sin ruta a ${destination.nombre}` : destination.nombre;
      citizen.updateState('idle', task, 1);
      citizen.walkTo(route.ruta);
      status.push(`${citizen.name} · ${task}${route.distancia === null ? '' : ` (${route.distancia} pasos)`}`);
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
    await seatedSheet.load(basePath);
    opened = new Set(firstFrame.abiertas);
    for (const employee of mv.getCitizens()) employee.visible = false;
    previewSeats.forEach((seat, index) => {
      sit(seat, seatedSheet, index);
      if (seat.instalacion) opened.add(seat.instalacion);
    });
    if (tableFocus && testFocus) {
      let showingTables = true;
      viewSeatTest.textContent = 'Ver prueba de máquinas';
      viewSeatTest.addEventListener('click', () => {
        showingTables = !showingTables;
        focus(showingTables ? tableFocus : testFocus);
        viewSeatTest.textContent = showingTables ? 'Ver prueba de máquinas' : 'Ver prueba de mesas';
      });
      controls.append(viewSeatTest);
    }
    const previewName = previewCharacter[0].toUpperCase() + previewCharacter.slice(1);
    statusBar.textContent = `Prueba de asiento · ${previewName} · ${tableSeats.length} en mesas · ${machineSeats.length} en máquinas`;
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
    const anchor = camera.screenToWorld(x, y);
    camera.zoom = Math.max(minZoom, Math.min(MAX_ZOOM, zoom));
    pan(anchor.x - x / camera.zoom, anchor.y - y / camera.zoom);
    updateControls();
  }

  function focusEntrance() {
    camera.zoom = Math.max(ENTRANCE_ZOOM, minZoom);
    pan((entrance.x + 0.5) * tileSize - viewport.width / ((container ? 2 : 4) * camera.zoom),
      entrance.y * tileSize - viewport.height / (2 * camera.zoom));
    updateControls();
  }
  function showOverview() {
    camera.zoom = minZoom;
    pan(0, 0);
    updateControls();
  }
  function focus(point: CameraFocus) {
    const fit = point.width
      ? Math.min(viewport.width / point.width, point.height ? viewport.height / point.height : MAX_ZOOM)
      : 2.15;
    camera.zoom = Math.max(minZoom, Math.min(MAX_ZOOM, fit));
    pan(point.x - viewport.width / (2 * camera.zoom), point.y - viewport.height / (2 * camera.zoom));
    updateControls();
  }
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
    const bounds = canvas.getBoundingClientRect();
    pan(drag.x - (event.clientX - drag.pointerX) * viewport.width / bounds.width / camera.zoom,
      drag.y - (event.clientY - drag.pointerY) * viewport.height / bounds.height / camera.zoom);
  });
  canvas.addEventListener('lostpointercapture', event => {
    if (drag?.id === event.pointerId) drag = null;
  });
  return { showOverview, focus };
}
