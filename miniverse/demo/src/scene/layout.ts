import type { Workstation } from '../engine/Citizen';
import { seatView } from '../people/seats';
import timing from '../casinoTiming.json';
import { makeCanvas, makeCasinoCounter, makeFloorLight } from './decor';
import { rearLedCovered } from './effects';
import { drawBlackjackDeal } from './blackjack';
import type { CardTable } from './cards';
import { drawPokerDeal, makePokerFelt } from './poker';
import type { CasinoWorld, Prop } from './world';

const TILE_SIZE = timing.tileSize;

type CardGame = {
  drawDeal(ctx: CanvasRenderingContext2D, table: CardTable, elapsed: number, reducedMotion: boolean): void;
  felt?: HTMLCanvasElement;
};

type Texture = {
  sprite: HTMLImageElement;
  closed?: HTMLCanvasElement;
  seat?: HTMLCanvasElement;
  closedSeat?: HTMLCanvasElement;
  cardGame?: CardGame;
};

export type Furniture = Prop & {
  index: number;
  left: number;
  bottom: number;
  height: number;
  sprite: HTMLImageElement | HTMLCanvasElement;
  closed?: HTMLCanvasElement;
  cardGame?: CardGame;
};

function isInstallationSeat(prop: Prop) {
  return Boolean(prop.instalacion) && prop.imagen.startsWith('taburete-');
}

function filterSprite(sprite: HTMLImageElement | HTMLCanvasElement, filter: string) {
  const image = makeCanvas(sprite.width, sprite.height);
  const ctx = image.getContext('2d')!;
  ctx.filter = filter;
  ctx.drawImage(sprite, 0, 0);
  return image;
}

async function loadTextures(props: Prop[], basePath: string) {
  const names = new Set<string>();
  const installations = new Set<string>();
  const stools = new Set<string>();
  for (const prop of props) {
    // The counters are drawn to fit each desk and bar.
    if (prop.imagen === 'mostrador-bar' || prop.imagen === 'retorno-bar') continue;
    names.add(prop.imagen);
    if (prop.instalacion) installations.add(prop.imagen);
    if (isInstallationSeat(prop)) stools.add(prop.imagen);
  }

  const textures = new Map<string, Texture>();
  const closedFilter = 'grayscale(1) brightness(0.64) sepia(0.35) hue-rotate(184deg) saturate(2)';
  async function loadTexture(name: string) {
    let path = 'props/' + name;
    if (name === 'bar') path = 'decor/botellero-nogal';
    const sprite = new Image();
    sprite.src = `${basePath}/${path}.png`;
    await sprite.decode();

    const texture: Texture = { sprite };
    if (installations.has(name)) texture.closed = filterSprite(sprite, closedFilter);
    if (stools.has(name)) {
      texture.seat = filterSprite(sprite, 'brightness(1.6) saturate(1.12)');
      texture.closedSeat = filterSprite(texture.seat, closedFilter);
    }
    if (name === 'blackjack') texture.cardGame = { drawDeal: drawBlackjackDeal };
    if (name === 'poquer') texture.cardGame = { drawDeal: drawPokerDeal, felt: makePokerFelt(sprite) };
    textures.set(name, texture);
  }

  await Promise.all([...names].map(loadTexture));
  return textures;
}

function positionFurniture(props: Prop[], textures: Map<string, Texture>) {
  const furniture: Furniture[] = [];
  for (const [index, prop] of props.entries()) {
    const texture = textures.get(prop.imagen);
    let image: Furniture['sprite'] | undefined = texture?.sprite;
    let closed = texture?.closed;
    if (isInstallationSeat(prop)) {
      image = texture?.seat;
      closed = texture?.closedSeat;
    }

    let px = prop.px;
    if (prop.imagen === 'bar') px = prop.ancho * TILE_SIZE;
    let height = prop.altoPx;
    if (height === undefined) {
      height = prop.fondo * TILE_SIZE;
      if (image) height = Math.round(image.height * px / image.width);
    }
    const sprite = image ?? makeCasinoCounter(px, height, prop.imagen === 'retorno-bar');
    furniture.push({
      ...prop, index, px, height, sprite, closed,
      cardGame: texture?.cardGame,
      left: (prop.x + prop.ancho / 2) * TILE_SIZE - px / 2 + (prop.offsetX ?? 0),
      bottom: (prop.y + prop.fondo) * TILE_SIZE + (prop.offsetY ?? 0),
    });
  }
  // Keep the original index for the seat IDs in Python's routes.
  return furniture.sort((a, b) => a.bottom - b.bottom);
}

export function hasDealer(prop: Furniture) {
  return prop.cardGame !== undefined || prop.imagen === 'ruleta';
}

function buildWorkstations(world: CasinoWorld, furniture: Furniture[]) {
  const workstations = new Map<string, Workstation>();
  for (const [id, loc] of Object.entries(world.destinos)) {
    if (id.startsWith('grup_')) workstations.set(id, { facing: 'up' });
    if (id.startsWith('supervisor_')) workstations.set(id, { facing: 'left' });
    if (id.startsWith('seguretat_')) {
      if (loc.x < world.destinos.entrada.x) workstations.set(id, { facing: 'right' });
      else workstations.set(id, { facing: 'left' });
    }
  }
  for (const prop of furniture) {
    if (!prop.instalacion || !hasDealer(prop)) continue;
    const loc = world.destinos[prop.instalacion];
    const tileBottom = ((loc.llocCrupier ?? loc).y + 1) * TILE_SIZE;
    const tableTop = prop.bottom - prop.height;
    // Put the dealer behind the rail, with their hips just above the tabletop.
    const offsetY = Math.max(0, tableTop + TILE_SIZE - tileBottom);
    workstations.set(prop.instalacion, { facing: 'down', table: { installation: prop.instalacion, offsetY } });
  }
  return workstations;
}

function matchMachines(seats: Furniture[], furniture: Furniture[]) {
  const cabinetBySeat = new Map<Furniture, Furniture>();
  const cabinets = furniture.filter(prop => prop.imagen.startsWith('slot-pantalla-doble-'));
  const fronts = cabinets.filter(prop => prop.imagen.endsWith('-frontal'));
  for (const seat of seats) {
    if (!seat.imagen.startsWith('taburete-alto-')) continue;
    let side = '-trasera';
    if (seat.imagen === 'taburete-alto-respaldo') side = '-frontal';
    const center = seat.left + seat.px / 2;
    let nearest = Infinity;
    let match: Furniture | undefined;
    for (const cabinet of cabinets) {
      if (cabinet.instalacion !== seat.instalacion || !cabinet.imagen.endsWith(side)) continue;
      const gap = Math.abs(center - cabinet.left - cabinet.px / 2);
      if (gap >= nearest) continue;
      nearest = gap;
      match = cabinet;
    }
    if (!match) continue;
    if (side === '-trasera' && rearLedCovered(match, fronts)) continue;
    cabinetBySeat.set(seat, match);
  }
  return cabinetBySeat;
}

export function furnitureBounds(pieces: Furniture[]) {
  let left = Infinity;
  let top = Infinity;
  let right = -Infinity;
  let bottom = -Infinity;
  for (const piece of pieces) {
    left = Math.min(left, piece.left);
    top = Math.min(top, piece.bottom - piece.height);
    right = Math.max(right, piece.left + piece.px);
    bottom = Math.max(bottom, piece.bottom);
  }
  return { left, top, right, bottom };
}

function buildInstallations(world: CasinoWorld, furniture: Furniture[]) {
  const installations = [];
  const cabinetGlow = makeFloorLight(true);
  const tableGlow = makeFloorLight(false);
  for (const [id, loc] of Object.entries(world.destinos)) {
    if (!loc.instalacion) continue;
    const machine = id.startsWith('grup_');
    const pieces = furniture.filter(prop => prop.instalacion === id && !isInstallationSeat(prop));
    const { left, top, right, bottom } = furnitureBounds(pieces);
    let outline = tableGlow;
    if (machine) outline = cabinetGlow;

    // Keep table numbers clear of the dealers in the next row.
    let x = loc.placa?.x ?? loc.x + 0.5;
    if (id.startsWith('taula_')) x += 3;
    const y = loc.placa?.y ?? loc.y;
    installations.push({
      id, machine, x: x * TILE_SIZE, y: y * TILE_SIZE,
      light: outline(left, top, right - left, bottom - top),
    });
  }
  return installations;
}

export async function buildLayout(world: CasinoWorld, basePath: string) {
  const textures = await loadTextures(world.props, basePath);
  const furniture = positionFurniture(world.props, textures);
  const seats = furniture.filter(prop => isInstallationSeat(prop) && seatView(prop.imagen));
  const cardTables = new Set<string>();
  for (const prop of furniture) {
    if (prop.instalacion && prop.cardGame) cardTables.add(prop.instalacion);
  }
  return {
    furniture, seats, cardTables,
    workstations: buildWorkstations(world, furniture),
    cabinetBySeat: matchMachines(seats, furniture),
    installations: buildInstallations(world, furniture),
  };
}

export type Layout = Awaited<ReturnType<typeof buildLayout>>;
