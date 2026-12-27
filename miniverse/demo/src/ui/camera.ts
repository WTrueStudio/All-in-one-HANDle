import type { Renderer } from '../engine/Renderer';
import type { Citizen } from '../engine/Citizen';
import type { Staff } from '../people/staff';
import type { CameraFocus, CasinoWorld, Point } from '../scene/world';
import timing from '../casinoTiming.json';

const ENTRANCE_ZOOM = 4 / 3;
const MAX_ZOOM = 3;

function setupFullscreen(controls: HTMLElement) {
  if (!document.fullscreenEnabled) return;
  const fullscreen = controls.querySelector<HTMLButtonElement>('[data-casino-icon=pantalla]')!;
  fullscreen.hidden = false;
  fullscreen.addEventListener('click', async () => {
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else await document.documentElement.requestFullscreen();
    } catch (error) {
      console.warn('Pantalla completa', error);
    }
  });
  document.addEventListener('fullscreenchange', () => {
    let label = 'Pantalla completa';
    if (document.fullscreenElement) label = 'Salir de pantalla completa';
    fullscreen.title = fullscreen.textContent = label;
  });
}

function roomBounds(cells: Point[]): CameraFocus {
  const tileSize = timing.tileSize;
  const left = Math.min(...cells.map(cell => cell.x));
  const right = Math.max(...cells.map(cell => cell.x)) + 1;
  const top = Math.min(...cells.map(cell => cell.y));
  const bottom = Math.max(...cells.map(cell => cell.y)) + 1;
  return {
    x: (left + right) * tileSize / 2,
    y: (top + bottom) * tileSize / 2,
    width: (right - left + 2.5) * tileSize,
    height: (bottom - top + 2.5) * tileSize,
  };
}

export function setupCamera(renderer: Renderer, world: CasinoWorld, container: HTMLElement, staff: Staff) {
  const tileSize = timing.tileSize;
  const worldWidth = world.walkable[0].length * tileSize;
  const worldHeight = world.walkable.length * tileSize;
  const entrance = world.destinos.entrada;
  const controls = document.querySelector<HTMLElement>('.casino-camera-navigation')!;
  const rooms = document.querySelector<HTMLElement>('.casino-camera-rooms')!;
  const { canvas, camera, viewport } = renderer;
  let roomFocus: CameraFocus | undefined;
  let followed: Citizen | undefined;
  let minZoom = Math.min(viewport.width / worldWidth, viewport.height / worldHeight, MAX_ZOOM);
  canvas.tabIndex = 0;
  canvas.setAttribute('aria-label', 'Plano del casino. Usa las flechas para moverte y más o menos para acercarte o alejarte.');

  function bounded(position: number, room: number, view: number) {
    const remaining = room - view / camera.zoom;
    if (remaining < 0) return remaining / 2;
    return Math.max(0, Math.min(position, remaining));
  }

  function pan(x: number, y: number) {
    camera.snapTo(
      bounded(x, worldWidth, viewport.width),
      bounded(y, worldHeight, viewport.height),
    );
    renderer.requestRender();
  }

  const overview = controls.querySelector<HTMLButtonElement>('[data-casino-icon=plano]')!;
  const zoomOut = controls.querySelector<HTMLButtonElement>('#zoom-out')!;
  const zoomIn = controls.querySelector<HTMLButtonElement>('#zoom-in')!;

  function updateControls() {
    zoomOut.disabled = camera.zoom === minZoom;
    if (zoomOut.disabled) overview.textContent = 'Volver a la entrada';
    else overview.textContent = 'Plano completo';
    zoomIn.disabled = camera.zoom === MAX_ZOOM;
  }

  function releaseFocus() {
    followed = undefined;
    roomFocus = undefined;
  }

  function setView(point: Point, zoom: number, x = viewport.width / 2, y = viewport.height / 2) {
    releaseFocus();
    camera.zoom = Math.max(minZoom, Math.min(MAX_ZOOM, zoom));
    pan(point.x - x / camera.zoom, point.y - y / camera.zoom);
    updateControls();
  }

  function changeZoom(zoom: number, x = viewport.width / 2, y = viewport.height / 2) {
    // Keep the point under the cursor still when zooming with the wheel.
    setView(camera.screenToWorld(x, y), zoom, x, y);
  }

  function focusEntrance() {
    setView({ x: (entrance.x + 0.5) * tileSize, y: entrance.y * tileSize }, ENTRANCE_ZOOM);
  }

  function showOverview() {
    setView({ x: worldWidth / 2, y: worldHeight / 2 }, minZoom);
  }

  function focus(point: CameraFocus, fitOnResize = false) {
    const fit = Math.min(viewport.width / point.width, viewport.height / point.height);
    setView(point, fit);
    if (fitOnResize) roomFocus = point;
  }

  function employeeCenter(employee: Citizen) {
    return {
      x: employee.x + tileSize / 2,
      y: employee.y + tileSize - employee.spriteSheet.renderHeight / 2,
    };
  }

  function followEmployee(id: string) {
    const employee = staff.get(id);
    if (!employee?.visible) return;
    setView(employeeCenter(employee), 2.15);
    followed = employee;
  }

  renderer.addLayer({
    order: 99,
    render() {
      if (!followed?.visible) {
        followed = undefined;
        return;
      }
      const point = employeeCenter(followed);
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
    let factor = 1.15;
    if (event.deltaY >= 0) factor = 1 / factor;
    changeZoom(camera.zoom * factor,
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
    renderer.resize(width, height);
    minZoom = Math.min(width / worldWidth, height / worldHeight, MAX_ZOOM);
    if (overviewWasActive) showOverview();
    else if (roomFocus) focus(roomFocus, true);
    else {
      camera.zoom = Math.max(camera.zoom, minZoom);
      pan(center.x - width / (2 * camera.zoom), center.y - height / (2 * camera.zoom));
      updateControls();
    }
  };
  setupFullscreen(controls);
  new ResizeObserver(resize).observe(container);
  resize();

  const arrows: Record<string, Point> = {
    ArrowLeft: { x: -1, y: 0 }, ArrowRight: { x: 1, y: 0 },
    ArrowUp: { x: 0, y: -1 }, ArrowDown: { x: 0, y: 1 },
  };
  canvas.addEventListener('keydown', event => {
    if (['+', '=', '-'].includes(event.key)) {
      event.preventDefault();
      if (event.key === '-') changeZoom(camera.zoom / 1.3);
      else changeZoom(camera.zoom * 1.3);
      return;
    }
    const step = arrows[event.key];
    if (!step) return;
    event.preventDefault();
    releaseFocus();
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
    releaseFocus();
    const bounds = canvas.getBoundingClientRect();
    pan(drag.x - (event.clientX - drag.pointerX) * viewport.width / bounds.width / camera.zoom,
      drag.y - (event.clientY - drag.pointerY) * viewport.height / bounds.height / camera.zoom);
  });
  canvas.addEventListener('lostpointercapture', event => {
    if (drag?.id === event.pointerId) drag = null;
  });

  for (const [id, label] of [
    ['descanso', 'Descanso'], ['camaras', 'Cámaras'], ['control_personal', 'Turnos'],
  ]) {
    const cells = world.destinos[id]?.celdas;
    if (!cells?.length) continue;
    const room = roomBounds(cells);
    const button = document.createElement('button');
    button.type = 'button';
    button.dataset.casinoIcon = id;
    button.textContent = label;
    button.title = world.destinos[id].nombre;
    button.addEventListener('click', () => focus(room, true));
    rooms.append(button);
    if (view === id) focus(room, true);
  }

  function initialFocus(target: CameraFocus) {
    if (view === null) focus(target, true);
  }

  return { showOverview, focus, initialFocus, followEmployee };
}
