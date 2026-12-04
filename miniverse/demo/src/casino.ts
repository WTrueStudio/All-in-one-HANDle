import { Miniverse, createStandardSpriteConfig } from '@miniverse/core';
import type { SceneConfig } from '@miniverse/core';

type Point = { x: number; y: number };
type Destination = Point & { nombre: string; instalacion: boolean };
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
  paseo?: Point[];
  acceso?: Point[];
  luces: (Point & { radio: number })[];
};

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
  document.querySelector('h1')!.textContent = worldSelect.selectedOptions[0]?.text ?? 'Casino';
  document.querySelector('.subtitle')!.textContent = 'Arrastra para moverte · Usa la rueda o los botones para acercarte';
  const controls = worldSelect.parentElement!;
  controls.querySelectorAll('button').forEach(button => { button.hidden = true; });
  const next = document.createElement('button');
  next.textContent = 'Siguiente franja';
  next.disabled = true;
  controls.append(next);

  const url = new URL(window.location.href);
  const shortShift = url.searchParams.get('prueba') === 'turno-corto';
  const changeTest = document.createElement('button');
  changeTest.textContent = shortShift ? 'Cargar prueba de mañana' : 'Cargar prueba de tarde';
  changeTest.addEventListener('click', () => {
    if (shortShift) url.searchParams.delete('prueba');
    else url.searchParams.set('prueba', 'turno-corto');
    window.location.assign(url.href);
  });
  controls.append(changeTest);

  const routeFile = shortShift ? 'rutas-turno-corto.json' : 'rutas.json';
  const response = await fetch(`${basePath}/${routeFile}`, { cache: 'no-store' });
  if (!response.ok || !response.headers.get('content-type')?.includes('json')) {
    throw new Error(`Genera ${routeFile} con Python siguiendo miniverse/docs/casino.md.`);
  }
  const playback: Playback = await response.json();
  if (playback.version !== 1 || playback.mapa !== world.mapa
      || playback.revisionMapa !== world.revision || !playback.franjas.length) {
    throw new Error(`Vuelve a generar ${routeFile} para usar el plano actual del casino.`);
  }

  scene.walkable = world.walkable;
  const citizens = playback.empleados.map((employee, index) => {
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
  const mv = new Miniverse({
    container,
    world: world.mapa,
    scene: 'main',
    sceneConfig: scene,
    signal: { type: 'mock', mockData: () => [] },
    autoSpawn: false,
    citizens,
    spriteSheets: Object.fromEntries(SPRITES.map(sprite => [sprite, createStandardSpriteConfig(sprite)])),
    width: VIEW_WIDTH,
    height: VIEW_HEIGHT,
    scale: 1.5,
    pixelRatio: 2,
  });
  await addFloorDetails(mv, scene, world);
  const imageNames = world.props.map(prop => prop.imagen);
  const images = new Map(await Promise.all(
    [...new Set(imageNames)].map(async name => {
      const sprite = new Image();
      sprite.src = `${assetPath}/props/${name}.png`;
      await sprite.decode();
      return [name, sprite] as const;
    }),
  ));
  const furniture = world.props.map(prop => {
    const sprite = images.get(prop.imagen)!;
    const height = prop.altoPx ?? Math.round(sprite.height * prop.px / sprite.width);
    return {
      ...prop,
      sprite,
      left: (prop.x + prop.ancho / 2) * scene.tileWidth - prop.px / 2 + (prop.offsetX ?? 0),
      bottom: (prop.y + prop.fondo) * scene.tileHeight + (prop.offsetY ?? 0),
      height,
    };
  }).sort((a, b) => a.bottom - b.bottom);
  let opened = new Set<string>();
  mv.addLayer({
    order: 5,
    render(ctx) {
      const { x, y, zoom } = mv.getCamera();
      const right = x + VIEW_WIDTH / zoom;
      const lower = y + VIEW_HEIGHT / zoom;
      for (const { sprite, left, bottom, height, px, instalacion } of furniture) {
        if (left > right || left + px < x || bottom < y || bottom - height > lower) continue;
        ctx.filter = instalacion && !opened.has(instalacion) ? 'brightness(0.73)' : 'none';
        ctx.drawImage(sprite, left, bottom - height, px, height);
      }
    },
  });
  setupCamera(mv, world.walkable[0].length * scene.tileWidth,
    world.walkable.length * scene.tileHeight, world.destinos.entrada, scene.tileHeight, controls);
  await mv.start();

  let frameIndex = -1;
  const destinations = Object.entries(world.destinos);

  function showNextFrame() {
    const frame = playback.franjas[frameIndex + 1];
    if (!frame || mv.getCitizens().some(citizen => citizen.isMoving())) return;
    frameIndex++;
    opened = new Set(frame.abiertas);
    const status = [
      `Franja ${frame.id}`,
      `${frame.distancia_total} pasos en total`,
      `${opened.size} de ${destinations.filter(([, loc]) => loc.instalacion).length} instalaciones abiertas`,
    ];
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
      next.disabled = frameIndex >= playback.franjas.length - 1
        || mv.getCitizens().some(citizen => citizen.isMoving());
    },
  });
  next.addEventListener('click', showNextFrame);
  showNextFrame();
}

function setupCamera(
  mv: Miniverse, worldWidth: number, worldHeight: number, entrance: Point,
  tileSize: number, controls: HTMLElement,
) {
  const canvas = mv.getCanvas();
  const camera = mv.getCamera();
  const minZoom = Math.min(VIEW_WIDTH / worldWidth, VIEW_HEIGHT / worldHeight);
  canvas.tabIndex = 0;
  canvas.setAttribute('aria-label', 'Plano del casino. Usa las flechas para moverte y más o menos para acercarte o alejarte.');

  function bounded(position: number, room: number, view: number) {
    const remaining = room - view / camera.zoom;
    return remaining < 0 ? remaining / 2 : Math.max(0, Math.min(position, remaining));
  }

  function pan(x: number, y: number) {
    camera.snapTo(
      bounded(x, worldWidth, VIEW_WIDTH),
      bounded(y, worldHeight, VIEW_HEIGHT),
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

  function changeZoom(zoom: number, x = VIEW_WIDTH / 2, y = VIEW_HEIGHT / 2) {
    const anchor = camera.screenToWorld(x, y);
    camera.zoom = Math.max(minZoom, Math.min(MAX_ZOOM, zoom));
    pan(anchor.x - x / camera.zoom, anchor.y - y / camera.zoom);
    updateControls();
  }

  function focusEntrance() {
    camera.zoom = ENTRANCE_ZOOM;
    pan((entrance.x + 0.5) * tileSize - VIEW_WIDTH / (4 * camera.zoom),
      entrance.y * tileSize - VIEW_HEIGHT / (2 * camera.zoom));
    updateControls();
  }
  function showOverview() {
    camera.zoom = minZoom;
    pan(0, 0);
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
      (event.clientX - bounds.left) * VIEW_WIDTH / bounds.width,
      (event.clientY - bounds.top) * VIEW_HEIGHT / bounds.height);
  }, { passive: false });
  if (new URLSearchParams(location.search).get('vista') === 'plano') showOverview();
  else focusEntrance();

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
    pan(drag.x - (event.clientX - drag.pointerX) * VIEW_WIDTH / bounds.width / camera.zoom,
      drag.y - (event.clientY - drag.pointerY) * VIEW_HEIGHT / bounds.height / camera.zoom);
  });
  canvas.addEventListener('lostpointercapture', event => {
    if (drag?.id === event.pointerId) drag = null;
  });
}
