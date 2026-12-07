import { drawCard } from './casinoCards';

type Table = { imagen: string; left: number; bottom: number; px: number; height: number };
type Spot = readonly [x: number, y: number, angle: number];

const COMPACT_SEATS: Spot[] = [
  [0.24, 0.31, -0.5], [0.36, 0.39, -0.25], [0.50, 0.43, 0],
  [0.64, 0.39, 0.25], [0.76, 0.31, 0.5],
];
const WIDE_SEATS: Spot[] = [
  [0.27, 0.275, -0.5], [0.38, 0.34, -0.25], [0.50, 0.37, 0],
  [0.62, 0.34, 0.25], [0.73, 0.275, 0.5],
];
const HANDS = [['A♥', '8♣'], ['K♣', '7♠'], ['6♦', '5♥'], ['J♦', '9♠'], ['8♦', '10♣']];
const CARD_DELAY = 0.21;
const CYCLE = 11.1;

export function blackjackTableSprite(image: string) {
  return image === 'blackjack' || image === 'mesa-plano-blackjack';
}

export function drawBlackjackDeal(ctx: CanvasRenderingContext2D, table: Table, elapsed: number, reducedMotion: boolean) {
  const { left, bottom, px, height } = table;
  const top = bottom - height;
  const wide = table.imagen === 'mesa-plano-blackjack';
  const seats = wide ? WIDE_SEATS : COMPACT_SEATS;
  const deckX = left + px * (wide ? 0.8 : 0.843);
  const deckY = top + height * (wide ? 0.17 : 0.13);
  const width = px * (wide ? 0.058 : 0.046);
  const cardHeight = width * 1.24;
  const dealerY = wide ? 0.224 : 0.242;
  const time = reducedMotion ? 7.95 : elapsed % CYCLE;

  if (wide) {
    drawCard(ctx, deckX, deckY + 1, width, cardHeight, -0.2);
    drawCard(ctx, deckX, deckY, width, cardHeight, -0.2);
  }

  ctx.save();
  ctx.globalAlpha *= Math.min(1, (CYCLE - time) / 0.4);
  function deal([x, y, angle]: Spot, delay: number, face?: string, horizontalScale = 1) {
    const progress = (time - delay) / 0.465;
    if (progress < 0) return;
    const travel = 1 - (1 - Math.min(1, progress)) ** 2;
    const cardX = deckX + (left + px * x - deckX) * travel;
    const cardY = deckY + (top + height * y - deckY) * travel - Math.sin(Math.PI * travel) * height * 0.05;
    drawCard(ctx, cardX, cardY, width, cardHeight, angle * travel, progress >= 1 ? face : undefined, horizontalScale);
  }

  const roundLength = seats.length + 1;
  for (const [index, [x, y, angle]] of seats.entries()) {
    deal([x - 0.016, y - 0.013, angle - 0.08], index * CARD_DELAY, HANDS[index][0]);
    deal([x + 0.016, y + 0.013, angle + 0.08], (index + roundLength) * CARD_DELAY, HANDS[index][1]);
  }
  deal([0.457, dealerY, -0.06], seats.length * CARD_DELAY, '9♣');

  // The center player hits before the dealer turns over the hole card and draws on 16.
  const [centerX, centerY] = seats[2];
  deal([centerX + 0.049, centerY - 0.014, 0.2], 3.675, '9♥');
  const reveal = Math.max(0, Math.min(1, (time - 5.475) / 0.57));
  const scale = Math.max(0.08, Math.abs(Math.cos(Math.PI * reveal)));
  deal([0.502, dealerY, 0.04], (2 * roundLength - 1) * CARD_DELAY, reveal >= 0.5 ? '7♦' : undefined, scale);
  deal([0.547, dealerY, 0.1], 6.525, '4♠');
  ctx.restore();
}
