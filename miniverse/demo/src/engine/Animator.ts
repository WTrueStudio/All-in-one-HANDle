import type { SpriteSheet } from '../../../packages/core/src/sprites/SpriteSheet';

export class Animator {
  private animation = 'idle_down';
  private frame = 0;

  constructor(private readonly spriteSheet: SpriteSheet) {}

  seek(animation: string, seconds: number) {
    this.animation = animation;
    const definition = this.spriteSheet.config.animations[animation];
    this.frame = definition ? Math.floor(seconds / definition.speed) : 0;
  }

  draw(ctx: CanvasRenderingContext2D, x: number, y: number) {
    this.spriteSheet.drawFrame(ctx, this.animation, this.frame, x, y);
  }
}
