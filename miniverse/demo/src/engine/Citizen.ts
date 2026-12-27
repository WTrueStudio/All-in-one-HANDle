import { facingForDelta, type Direction } from './direction';
import type { SpriteSheet, SpriteView } from './SpriteSheet';

type Tile = { x: number; y: number };
export type DealerPost = { installation: string; offsetY: number };
export type Workstation = { facing: Direction; table?: DealerPost };

export class Citizen {
  x: number;
  y: number;
  visible = true;
  dealerTable?: string;

  private animation = 'idle_down';
  private seconds = 0;
  private separationX = 0;
  private separationY = 0;
  private walking = false;

  constructor(readonly name: string, start: Tile, readonly spriteSheet: SpriteSheet, private readonly tileSize: number) {
    this.x = start.x * tileSize;
    this.y = start.y * tileSize;
  }

  seekRoute(path: Tile[], distance: number, seconds: number, station?: Workstation, previousTable?: DealerPost) {
    const table = station?.table;
    const staysAtTable = table && table === previousTable;
    let stepOut = 0;
    if (previousTable && !staysAtTable) stepOut = previousTable.offsetY;
    const traveled = Math.max(0, distance - stepOut / this.tileSize);
    const index = Math.min(Math.floor(traveled), path.length - 1);
    const from = path[index];
    const to = path[index + 1];
    const previous = path[index - 1];
    let facing: Direction = 'down';
    if (station) facing = station.facing;
    else if (previous) facing = facingForDelta(from.x - previous.x, from.y - previous.y);
    this.walking = false;
    this.x = from.x * this.tileSize;
    this.y = from.y * this.tileSize;
    this.dealerTable = undefined;

    if (previousTable && distance * this.tileSize < stepOut) {
      this.y += stepOut - distance * this.tileSize;
      this.dealerTable = previousTable.installation;
      this.walking = true;
      facing = 'up';
    } else if (to) {
      const dx = to.x - from.x;
      const dy = to.y - from.y;
      const progress = traveled - index;
      this.x += dx * this.tileSize * progress;
      this.y += dy * this.tileSize * progress;
      this.walking = true;
      facing = facingForDelta(dx, dy);
    } else if (table) {
      let stepIn = (traveled - index) * this.tileSize;
      if (staysAtTable) stepIn = table.offsetY;
      this.y += Math.min(table.offsetY, stepIn);
      this.dealerTable = table.installation;
      this.walking = stepIn < table.offsetY;
      if (this.walking) facing = 'down';
    }

    this.animation = 'idle_' + facing;
    if (this.walking) this.animation = 'walk_' + facing;
    this.seconds = seconds;
  }

  applySeparation(others: Citizen[]) {
    if (this.walking) {
      this.separationX = 0;
      this.separationY = 0;
      return;
    }

    const minDistance = this.tileSize * 1.5;
    const coincident: Citizen[] = [];
    let pushX = 0;
    let pushY = 0;
    for (const other of others) {
      if (!other.visible || other.walking) continue;
      const dx = this.x - other.x;
      const dy = this.y - other.y;
      if (Math.abs(dx) >= minDistance || Math.abs(dy) >= minDistance) continue;
      const distance = Math.hypot(dx, dy);
      if (distance <= 0.01) {
        coincident.push(other);
      } else if (!this.dealerTable && distance < minDistance) {
        const strength = (minDistance - distance) / minDistance;
        pushX += (dx / distance) * strength;
        pushY += (dy / distance) * strength;
      }
    }

    // Give staff sharing a position the same offsets whenever the viewer seeks here.
    if (coincident.length > 1) {
      const angle = 2 * Math.PI * coincident.indexOf(this) / coincident.length;
      pushX += Math.cos(angle);
      pushY += Math.sin(angle);
    }
    const maxOffset = this.tileSize / 2;
    this.separationX = Math.max(-maxOffset, Math.min(maxOffset, pushX * maxOffset));
    this.separationY = Math.max(-maxOffset, Math.min(maxOffset, pushY * maxOffset));
  }

  draw(view: SpriteView) {
    const { renderWidth, renderHeight } = this.spriteSheet;
    const drawX = this.x + (this.tileSize - renderWidth) / 2 + this.separationX;
    const drawY = this.y + (this.tileSize - renderHeight) + this.separationY;
    this.spriteSheet.draw(view, this.animation, this.seconds, drawX, drawY);
  }
}
