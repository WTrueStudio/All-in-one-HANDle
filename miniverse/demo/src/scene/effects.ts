import type { Furniture } from './layout';

// Pixel coordinates in the original cabinet sprites. All four models share this opaque panel.
const rearLed = { x: 62, y: 42, width: 14, height: 3 };
const frontPanel = { left: 56, top: 5, right: 84, bottom: 20 };

export function rearLedCovered(rear: Furniture, fronts: Furniture[]) {
  const scaleX = rear.px / rear.sprite.width;
  const scaleY = rear.height / rear.sprite.height;
  const left = rear.left + rearLed.x * scaleX;
  const top = rear.bottom - rear.height + rearLed.y * scaleY;
  const right = left + rearLed.width * scaleX;
  const bottom = top + rearLed.height * scaleY;

  for (const front of fronts) {
    if (front.instalacion !== rear.instalacion || front.bottom <= rear.bottom) continue;
    const pixelWidth = front.px / front.sprite.width;
    const pixelHeight = front.height / front.sprite.height;
    const panelTop = front.bottom - front.height;
    const coversWidth = left >= front.left + frontPanel.left * pixelWidth
      && right <= front.left + frontPanel.right * pixelWidth;
    const coversHeight = top >= panelTop + frontPanel.top * pixelHeight
      && bottom <= panelTop + frontPanel.bottom * pixelHeight;
    if (coversWidth && coversHeight) return true;
  }
  return false;
}

type InstallationState = {
  id: string;
  machine: boolean;
  isOpen: boolean;
  staffed: boolean;
  players: number;
};

function labelColor({ players, machine, staffed, isOpen }: InstallationState) {
  if (players && machine) return '#66efcf';
  if (players) return '#ffc972';
  if (staffed) return '#caacff';
  if (isOpen) return '#a7e499';
  return '#aaa3b6';
}

export function drawInstallationState(
  ctx: CanvasRenderingContext2D, x: number, y: number, zoom: number, state: InstallationState,
) {
  const { id, machine, isOpen, staffed, players } = state;
  const tone = labelColor(state);
  const active = players > 0 || staffed;
  const number = id.split('_').pop();
  let prefix = 'Mesa ';
  if (machine) prefix = 'Grupo ';
  if (zoom < .55) prefix = prefix[0];
  let label = prefix + number;
  if (players) label += '  ·  ' + players;
  ctx.save();
  ctx.translate(x, y);
  const scale = Math.min(1.48, Math.max(.74, .55 / zoom));
  ctx.scale(scale, scale);
  ctx.font = '700 19px Space, sans-serif';
  ctx.textAlign = 'left';
  ctx.textBaseline = 'middle';
  const width = Math.ceil(ctx.measureText(label).width) + 35;
  const left = Math.round(-width / 2);
  const top = -14;
  ctx.beginPath();
  ctx.roundRect(left, top, width, 28, 5);
  ctx.fillStyle = '#0b132def';
  ctx.lineWidth = 1;
  if (active) {
    ctx.fillStyle = '#070e29';
    ctx.lineWidth = 2;
  }
  ctx.fill();
  ctx.strokeStyle = tone;
  if (!active && !isOpen) ctx.strokeStyle = '#4a5276';
  ctx.stroke();
  ctx.fillStyle = tone;
  ctx.beginPath();
  if (active) ctx.roundRect(left + 8, -5, 10, 10, 2);
  else ctx.arc(left + 13, 0, 4, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillText(label, left + 25, 1);
  ctx.restore();
}

export function drawActiveMachine(ctx: CanvasRenderingContext2D,
  prop: Furniture, elapsed: number, reducedMotion: boolean) {
  if (reducedMotion) return;

  const { left, bottom, px, height, imagen, sprite } = prop;
  const top = bottom - height;
  const scaleX = px / sprite.width;
  const scaleY = height / sprite.height;
  const cycleLength = 4.8;
  const cycle = Math.floor(elapsed / cycleLength);
  const phase = elapsed % cycleLength;

  if (imagen.endsWith('-trasera')) {
    if (phase >= 1.8) return;
    // Pulse the status LED already painted on the rear cabinet.
    const { x, y, width, height: ledHeight } = rearLed;
    ctx.save();
    ctx.filter = `brightness(${1 + 0.65 * Math.sin(phase * Math.PI / 1.8)})`;
    ctx.drawImage(sprite, x, y, width, ledHeight,
      left + x * scaleX, top + y * scaleY, width * scaleX, ledHeight * scaleY);
    ctx.restore();
    return;
  }

  // The front sprite has five columns and three rows inside its lower display.
  // Scroll crops from this cabinet so its symbols and palette stay intact.
  const panelTop = 117;
  const rowHeight = 12;
  const stripHeight = 3 * rowHeight;
  const columnWidth = 102 / 5;
  for (let reel = 0; reel < 5; reel++) {
    const sourceX = 19 + reel * columnWidth;
    const destX = left + sourceX * scaleX;
    const destY = top + panelTop * scaleY;
    const rowsPerSpin = 1 + reel % 2;
    const time = Math.min(1, phase / (1.1 + reel * 0.18));
    const travel = (6 + rowsPerSpin) * (1 - (1 - time) ** 3);
    const offset = Math.floor(((cycle * rowsPerSpin + travel) * rowHeight) % stripHeight);
    const remaining = stripHeight - offset;
    ctx.drawImage(sprite, sourceX, panelTop + offset, columnWidth, remaining,
      destX, destY, columnWidth * scaleX, remaining * scaleY);
    if (offset > 0) {
      ctx.drawImage(sprite, sourceX, panelTop, columnWidth, offset,
        destX, destY + remaining * scaleY, columnWidth * scaleX, offset * scaleY);
    }
  }
}

export function drawActiveRoulette(ctx: CanvasRenderingContext2D, prop: Furniture, elapsed: number, reducedMotion: boolean) {
  const { left, bottom, px, height } = prop;
  // Coordinates of the numbered pockets in the 96 x 58 roulette sprite.
  const scaleX = px / 96;
  const scaleY = height / 58;
  let phase = elapsed * 5;
  if (reducedMotion) phase = 0;
  const x = left + (30.5 + 14 * Math.cos(phase)) * scaleX;
  const y = bottom - height + (20.5 + 9.5 * Math.sin(phase)) * scaleY;
  const radius = Math.max(1, 1.25 * Math.min(scaleX, scaleY));
  ctx.save();
  ctx.fillStyle = '#fff2bb';
  ctx.beginPath();
  ctx.arc(x, y, radius, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
}
