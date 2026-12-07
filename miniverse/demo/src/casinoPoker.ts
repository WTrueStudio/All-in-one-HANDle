import { drawCard } from './casinoCards';

type PokerTable = { imagen: string; left: number; bottom: number; px: number; height: number };
type Spot = readonly [x: number, y: number, angle: number];

const COMPACT_SEATS: Spot[] = [
  [0.20, 0.30, -0.75], [0.17, 0.43, -1.2], [0.24, 0.57, -0.7],
  [0.39, 0.62, -0.12], [0.61, 0.62, 0.12],
  [0.76, 0.57, 0.7], [0.83, 0.43, 1.2], [0.80, 0.30, 0.75],
];
const WIDE_SEATS: Spot[] = [
  [0.31, 0.28, 0.2], [0.50, 0.27, 0], [0.69, 0.28, -0.2],
  [0.69, 0.51, 0.2], [0.50, 0.51, 0], [0.31, 0.51, -0.2],
];
const BOARD = ['A♠', '7♥', 'J♣', 'K♦', '3♠'];
const CYCLE = 11.4;

export function pokerTableSprite(image: string) {
  return image === 'poquer' || image === 'mesa-plano-poquer';
}

export function makePokerFelt(sprite: HTMLImageElement, wide: boolean) {
  const surface = document.createElement('canvas');
  surface.width = sprite.width;
  surface.height = sprite.height;
  const ctx = surface.getContext('2d')!;
  ctx.drawImage(sprite, 0, 0);

  // The idle sprite has a printed board. Restore its felt only while cards are animated.
  const [left, top, right, bottom] = wide ? [0.346, 0.325, 0.635, 0.435] : [0.287, 0.297, 0.731, 0.480];
  const x = Math.floor(left * sprite.width);
  const y = Math.floor(top * sprite.height);
  const width = Math.ceil(right * sprite.width) - x;
  const height = Math.ceil(bottom * sprite.height) - y;
  const trim = ctx.getImageData(x, y, width, height);
  const above = ctx.getImageData(x, y - 1, width, 1).data;
  const below = ctx.getImageData(x, y + height, width, 1).data;
  for (let row = 0; row < height; row++) {
    const mix = (row + 1) / (height + 1);
    for (let channel = 0; channel < above.length; channel++) {
      trim.data[row * above.length + channel] = above[channel] * (1 - mix) + below[channel] * mix;
    }
  }
  ctx.putImageData(trim, x, y);
  return surface;
}

export function drawPokerDeal(ctx: CanvasRenderingContext2D, table: PokerTable, elapsed: number, reducedMotion: boolean) {
  const { left, bottom, px, height } = table;
  const top = bottom - height;
  const wide = table.imagen === 'mesa-plano-poquer';
  const seats = wide ? WIDE_SEATS : COMPACT_SEATS;
  const deckX = left + px * (wide ? 0.73 : 0.50);
  const deckY = top + height * (wide ? 0.43 : 0.22);
  const width = px * (wide ? 0.049 : 0.042);
  const cardHeight = width * 1.25;
  const time = reducedMotion ? 7.8 : elapsed % CYCLE;

  if (!wide) {
    drawCard(ctx, deckX, deckY + 1.5, width, cardHeight, -0.15);
    drawCard(ctx, deckX, deckY, width, cardHeight, -0.15);
  }

  ctx.save();
  ctx.globalAlpha *= Math.max(0, Math.min(1, (CYCLE - time) / 0.35));
  function deal(spot: Spot, delay: number, face?: string) {
    const progress = (time - delay) / 0.51;
    if (progress < 0) return;
    const travel = 1 - (1 - Math.min(1, progress)) ** 2;
    const x = deckX + (left + px * spot[0] - deckX) * travel;
    const hop = Math.sin(Math.PI * travel) * height * 0.075;
    const y = deckY + (top + height * spot[1] - deckY) * travel - hop;
    drawCard(ctx, x, y, width, cardHeight, spot[2] * travel, progress >= 1 ? face : undefined);
  }

  for (const [index, [x, y, angle]] of seats.entries()) {
    deal([x - 0.012, y, angle - 0.12], index * 0.195);
    deal([x + 0.012, y + 0.01, angle + 0.12], (seats.length + index) * 0.195);
  }
  for (const [index, face] of BOARD.entries()) {
    const delay = [3.825, 4.035, 4.245, 5.475, 6.675][index];
    deal([0.38 + index * 0.06, wide ? 0.385 : 0.315, 0], delay, face);
  }
  ctx.restore();
}
