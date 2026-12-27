import { cardDealer, drawCard, type Spot } from './cards';
import { makeCanvas } from './decor';
import type { Furniture } from './layout';

const SEATS: Spot[] = [
  [0.20, 0.30, -0.75], [0.17, 0.43, -1.2], [0.24, 0.57, -0.7],
  [0.39, 0.62, -0.12], [0.61, 0.62, 0.12],
  [0.76, 0.57, 0.7], [0.83, 0.43, 1.2], [0.80, 0.30, 0.75],
];
const BOARD = ['A♠', '7♥', 'J♣', 'K♦', '3♠'];
const CYCLE = 11.4;

export function makePokerFelt(sprite: HTMLImageElement) {
  const surface = makeCanvas(sprite.width, sprite.height);
  const ctx = surface.getContext('2d', { willReadFrequently: true })!;
  ctx.drawImage(sprite, 0, 0);

  // The idle sprite has a printed board. Restore its felt only while cards are animated.
  const [left, top, right, bottom] = [0.287, 0.297, 0.731, 0.480];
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

export function drawPokerDeal(ctx: CanvasRenderingContext2D, table: Furniture, elapsed: number, reducedMotion: boolean) {
  const { left, bottom, px, height } = table;
  const top = bottom - height;
  const deckX = left + px * 0.50;
  const deckY = top + height * 0.22;
  const width = px * 0.042;
  const cardHeight = width * 1.25;
  let time = elapsed % CYCLE;
  if (reducedMotion) time = 7.8;

  drawCard(ctx, deckX, deckY + 1.5, width, cardHeight, -0.15);
  drawCard(ctx, deckX, deckY, width, cardHeight, -0.15);

  ctx.save();
  ctx.globalAlpha *= Math.max(0, Math.min(1, (CYCLE - time) / 0.35));
  const deal = cardDealer(ctx, table, time, {
    deckX, deckY, width, height: cardHeight, duration: 0.51, lift: 0.075,
  });

  for (const [index, [x, y, angle]] of SEATS.entries()) {
    deal([x - 0.012, y, angle - 0.12], index * 0.195);
    deal([x + 0.012, y + 0.01, angle + 0.12], (SEATS.length + index) * 0.195);
  }
  for (const [index, face] of BOARD.entries()) {
    const delay = [3.825, 4.035, 4.245, 5.475, 6.675][index];
    deal([0.38 + index * 0.06, 0.315, 0], delay, face);
  }
  ctx.restore();
}
