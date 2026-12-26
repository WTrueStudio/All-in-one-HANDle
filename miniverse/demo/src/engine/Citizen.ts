import { Animator } from './Animator';
import type { SpriteSheet, SpriteSheetConfig } from '../../../packages/core/src/sprites/SpriteSheet';

type Tile = { x: number; y: number };

export type DealerPost = { installation: string; offsetY: number };

export type Workstation = {
  facing: 'down' | 'up' | 'left' | 'right';
  table?: DealerPost;
};

export interface CitizenConfig {
  id: string;
  name: string;
  position: Tile;
  sprite: SpriteSheetConfig;
}

export class Citizen {
  readonly id: string;
  readonly name: string;
  x: number;
  y: number;
  visible = true;
  dealerTable?: string;

  private readonly animator: Animator;
  private separationX = 0;
  private separationY = 0;

  constructor(config: CitizenConfig, readonly spriteSheet: SpriteSheet, private readonly tileSize: number) {
    this.id = config.id;
    this.name = config.name;
    this.x = config.position.x * tileSize;
    this.y = config.position.y * tileSize;
    this.animator = new Animator(spriteSheet);
  }

  seekRoute(path: Tile[], distance: number, seconds: number, station?: Workstation, previousTable?: DealerPost) {
    const table = station?.table;
    const staysAtTable = table && table === previousTable;
    const stepOut = staysAtTable ? 0 : previousTable?.offsetY ?? 0;
    const traveled = Math.max(0, distance - stepOut / this.tileSize);
    const index = Math.min(Math.floor(traveled), path.length - 1);
    const from = path[index];
    const to = path[index + 1];
    let animation = `idle_${station?.facing ?? 'down'}`;
    this.x = from.x * this.tileSize;
    this.y = from.y * this.tileSize;
    this.dealerTable = undefined;

    if (previousTable && distance * this.tileSize < stepOut) {
      this.y += stepOut - distance * this.tileSize;
      this.dealerTable = previousTable.installation;
      animation = 'walk_up';
    } else if (to) {
      const dx = to.x - from.x;
      const dy = to.y - from.y;
      const progress = traveled - index;
      this.x += dx * this.tileSize * progress;
      this.y += dy * this.tileSize * progress;
      animation = Math.abs(dx) > Math.abs(dy)
        ? (dx > 0 ? 'walk_right' : 'walk_left')
        : (dy > 0 ? 'walk_down' : 'walk_up');
    } else if (table) {
      const stepIn = staysAtTable ? table.offsetY : (traveled - index) * this.tileSize;
      this.y += Math.min(table.offsetY, stepIn);
      this.dealerTable = table.installation;
      if (stepIn < table.offsetY) animation = 'walk_down';
    }

    this.animator.seek(animation, seconds);
  }

  applySeparation(others: Citizen[]) {
    if (!this.visible) return;

    const minDistance = this.tileSize * 1.5;
    const coincident: Citizen[] = [];
    let pushX = 0;
    let pushY = 0;
    for (const other of others) {
      if (!other.visible) continue;
      const dx = this.x - other.x;
      const dy = this.y - other.y;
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

  draw(ctx: CanvasRenderingContext2D) {
    const { renderWidth, renderHeight } = this.spriteSheet;
    const drawX = this.x + (this.tileSize - renderWidth) / 2 + this.separationX;
    const drawY = this.y + (this.tileSize - renderHeight) + this.separationY;
    this.animator.draw(ctx, drawX, drawY);
  }
}
