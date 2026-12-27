import type { SpriteSheet } from '../engine/SpriteSheet';
import { facingForDelta, type Direction } from '../engine/direction';
import type { Point } from '../scene/world';
import type { Furniture } from '../scene/layout';
import timing from '../casinoTiming.json';

const { tileSize } = timing;

export type Step = { from: Point; to: Point; end: number; length: number; facing: Direction };
export type Walker = Point & { sheet: SpriteSheet; animation: string; seconds: number };

export function walkingSteps(points: Point[]): Step[] {
  const steps: Step[] = [];
  let end = 0;
  for (let i = 1; i < points.length; i++) {
    const from = points[i - 1];
    const to = points[i];
    const dx = to.x - from.x;
    const dy = to.y - from.y;
    const length = Math.hypot(dx, dy);
    if (length === 0) continue;
    end += length;
    steps.push({ from, to, end, length, facing: facingForDelta(dx, dy) });
  }
  return steps;
}

function appendSeatApproach(points: Point[], seat: Point) {
  const last = points[points.length - 1];
  const previous = points[points.length - 2];
  const dx = last.x - previous.x;
  const dy = last.y - previous.y;
  const overrun = ((last.x - seat.x) * dx + (last.y - seat.y) * dy) / (dx * dx + dy * dy);
  // Stop at the turn towards the stool if its anchor is before the last tile centre.
  if (overrun > 0 && overrun <= 1) {
    points[points.length - 1] = { x: last.x - overrun * dx, y: last.y - overrun * dy };
  }
  points.push(seat);
}

export function walkerAt(steps: Step[], distance: number, seconds: number, walking: SpriteSheet, waiting = false): Walker {
  // The cumulative distances are sorted. At a corner, face the next step.
  let first = 0;
  let last = steps.length - 1;
  while (first < last) {
    const middle = Math.floor((first + last) / 2);
    if (distance < steps[middle].end) last = middle;
    else first = middle + 1;
  }
  const step = steps[first];
  const progress = Math.min(1, 1 - (step.end - distance) / step.length);
  const { facing, from, to } = step;
  let animation = 'walk_' + facing;
  if (waiting) animation = 'idle_' + facing;
  return {
    x: from.x + (to.x - from.x) * progress,
    y: from.y + (to.y - from.y) * progress,
    sheet: walking,
    animation,
    seconds,
  };
}

// Both imported plans and the arrivals preview start just outside the entrance.
export function routeToSeat(tiles: Point[], seat: Furniture) {
  const points = [{ x: (tiles[0].x + 0.5) * tileSize, y: -tileSize / 2 }];
  for (const tile of tiles) {
    points.push({ x: (tile.x + 0.5) * tileSize, y: (tile.y + 0.5) * tileSize });
  }
  appendSeatApproach(points, { x: seat.left + seat.px / 2, y: seat.bottom });
  return points;
}

export function entranceFocus(steps: Step[], margin: number) {
  const left = Math.min(...steps.map(step => step.to.x)) - tileSize * margin;
  const right = Math.max(...steps.map(step => step.to.x)) + tileSize * margin;
  const bottom = Math.max(...steps.map(step => step.to.y)) + tileSize * 1.5;
  return { x: (left + right) / 2, y: bottom / 2, width: right - left, height: bottom };
}
