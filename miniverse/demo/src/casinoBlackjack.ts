import { drawCard } from './casinoCards';

type Table = { left: number; bottom: number; px: number; height: number };
type Spot = readonly [x: number, y: number, angle: number];

const SEATS: Spot[] = [
  [0.24, 0.31, -0.5], [0.36, 0.39, -0.25], [0.50, 0.43, 0],
  [0.64, 0.39, 0.25], [0.76, 0.31, 0.5],
];
const HANDS = [['A♥', '8♣'], ['K♣', '7♠'], ['6♦', '5♥'], ['J♦', '9♠'], ['8♦', '10♣']];
const CARD_DELAY = 0.21;
const CYCLE = 11.1;

export function drawBlackjackDeal(ctx: CanvasRenderingContext2D, table: Table, elapsed: number, reducedMotion: boolean) {
  const { left, bottom, px, height } = table;
  const top = bottom - height;
  const deckX = left + px * 0.843;
  const deckY = top + height * 0.13;
  const width = px * 0.046;
  const cardHeight = width * 1.24;
  const dealerY = 0.242;
  const time = reducedMotion ? 7.95 : elapsed % CYCLE;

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

  const roundLength = SEATS.length + 1;
  for (const [index, [x, y, angle]] of SEATS.entries()) {
    deal([x - 0.016, y - 0.013, angle - 0.08], index * CARD_DELAY, HANDS[index][0]);
    deal([x + 0.016, y + 0.013, angle + 0.08], (index + roundLength) * CARD_DELAY, HANDS[index][1]);
  }
  deal([0.457, dealerY, -0.06], SEATS.length * CARD_DELAY, '9♣');

  // The center player hits before the dealer turns over the hole card and draws on 16.
  const [centerX, centerY] = SEATS[2];
  deal([centerX + 0.049, centerY - 0.014, 0.2], 3.675, '9♥');
  const reveal = Math.max(0, Math.min(1, (time - 5.475) / 0.57));
  const scale = Math.max(0.08, Math.abs(Math.cos(Math.PI * reveal)));
  deal([0.502, dealerY, 0.04], (2 * roundLength - 1) * CARD_DELAY, reveal >= 0.5 ? '7♦' : undefined, scale);
  deal([0.547, dealerY, 0.1], 6.525, '4♠');
  ctx.restore();
}
