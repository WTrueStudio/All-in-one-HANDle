export type CardTable = {
  left: number;
  bottom: number;
  px: number;
  height: number;
};

export type Spot = readonly [x: number, y: number, angle: number];

type Deal = {
  deckX: number;
  deckY: number;
  width: number;
  height: number;
  duration: number;
  lift: number;
};

export function cardDealer(ctx: CanvasRenderingContext2D, table: CardTable, time: number, deal: Deal) {
  const { deckX, deckY, width, height, duration, lift } = deal;
  return function dealCard([x, y, angle]: Spot, delay: number, face?: string, horizontalScale = 1) {
    const progress = (time - delay) / duration;
    if (progress < 0) return;
    const travel = 1 - (1 - Math.min(1, progress)) ** 2;
    const hop = Math.sin(Math.PI * travel) * table.height * lift;
    const cardX = deckX + (table.left + table.px * x - deckX) * travel;
    const cardY = deckY + (table.bottom - table.height + table.height * y - deckY) * travel - hop;
    if (progress < 1) face = undefined;
    drawCard(ctx, cardX, cardY, width, height, angle * travel, face, horizontalScale);
  };
}

export function drawCard(ctx: CanvasRenderingContext2D, x: number, y: number, width: number, height: number,
  angle: number, face?: string, horizontalScale = 1) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(angle);
  if (horizontalScale !== 1) ctx.scale(horizontalScale, 1);
  ctx.fillStyle = '#16061299';
  ctx.fillRect(-width / 2 + 1, -height / 2 + 1.5, width, height);
  ctx.fillStyle = '#f6e5c7';
  ctx.fillRect(-width / 2, -height / 2, width, height);
  if (face) {
    ctx.fillStyle = '#1f2430';
    if (/[♥♦]/.test(face)) ctx.fillStyle = '#a31b30';
    ctx.font = `bold ${Math.max(3, height * 0.39)}px sans-serif`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(face, 0, 0.5, width - 0.5);
  } else {
    ctx.fillStyle = '#522137';
    ctx.fillRect(-width * 0.36, -height * 0.38, width * 0.72, height * 0.76);
    ctx.fillStyle = '#e0b371';
    ctx.fillRect(-width * 0.11, -height * 0.18, width * 0.22, height * 0.36);
  }
  ctx.restore();
}
