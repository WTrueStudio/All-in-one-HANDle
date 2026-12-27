export type Direction = 'down' | 'up' | 'left' | 'right';

export function facingForDelta(dx: number, dy: number): Direction {
  if (Math.abs(dx) > Math.abs(dy)) {
    if (dx > 0) return 'right';
    return 'left';
  }
  if (dy < 0) return 'up';
  return 'down';
}
