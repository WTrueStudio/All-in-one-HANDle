export class Camera {
  x = 0;
  y = 0;
  zoom = 1;

  private targetX = 0;
  private targetY = 0;
  private smoothing = 0.1;

  get moving() {
    return Math.abs(this.targetX - this.x) > 0.001 || Math.abs(this.targetY - this.y) > 0.001;
  }

  setPosition(x: number, y: number) {
    this.targetX = x;
    this.targetY = y;
  }

  snapTo(x: number, y: number) {
    this.x = x;
    this.y = y;
    this.targetX = x;
    this.targetY = y;
  }

  update() {
    this.x += (this.targetX - this.x) * this.smoothing;
    this.y += (this.targetY - this.y) * this.smoothing;
  }

  apply(ctx: CanvasRenderingContext2D, pixelRatio = 1) {
    const scale = this.zoom * pixelRatio;
    ctx.setTransform(scale, 0, 0, scale, -this.x * scale, -this.y * scale);
  }

  screenToWorld(screenX: number, screenY: number): { x: number; y: number } {
    return {
      x: screenX / this.zoom + this.x,
      y: screenY / this.zoom + this.y,
    };
  }
}
