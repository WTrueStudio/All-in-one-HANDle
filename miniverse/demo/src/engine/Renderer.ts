import { Camera } from './Camera';

export interface RenderLayer {
  order: number;
  render(ctx: CanvasRenderingContext2D, delta: number): void;
}

export class Renderer {
  readonly canvas: HTMLCanvasElement;
  readonly camera = new Camera();
  readonly viewport = { width: 0, height: 0 };
  continuous = true;
  readonly ctx: CanvasRenderingContext2D;
  private readonly layers: RenderLayer[] = [];
  private lastTime = 0;
  private started = false;
  private framePending = false;

  constructor(container: HTMLElement, private readonly pixelRatio: number) {
    this.canvas = document.createElement('canvas');
    this.canvas.style.imageRendering = 'pixelated';
    const ctx = this.canvas.getContext('2d');
    if (!ctx) throw new Error('Could not get 2D context');
    this.ctx = ctx;
    this.resize(container.clientWidth || 768, container.clientHeight || 448);
    container.appendChild(this.canvas);
  }

  addLayer(layer: RenderLayer) {
    this.layers.push(layer);
    this.layers.sort((a, b) => a.order - b.order);
  }

  start() {
    this.started = true;
    this.requestRender();
  }

  requestRender() {
    if (!this.started || this.framePending) return;
    this.framePending = true;
    // Resuming after a pause must not advance the clock by the time spent idle.
    this.lastTime = performance.now();
    requestAnimationFrame(this.loop);
  }

  private loop = (time: number) => {
    const delta = Math.max(0, time - this.lastTime) / 1000;
    this.lastTime = time;
    this.render(delta);
    if (this.continuous || this.camera.moving) {
      requestAnimationFrame(this.loop);
    } else {
      this.framePending = false;
    }
  };

  isVisible(left: number, top: number, width: number, height: number) {
    const { x, y, zoom } = this.camera;
    return left + width >= x && top + height >= y
      && left <= x + this.viewport.width / zoom && top <= y + this.viewport.height / zoom;
  }

  private render(delta: number) {
    const { ctx, canvas } = this;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    this.camera.update();
    this.camera.apply(ctx, this.pixelRatio);

    for (const layer of this.layers) {
      ctx.save();
      layer.render(ctx, delta);
      ctx.restore();
    }
  }

  resize(width: number, height: number) {
    this.viewport.width = width;
    this.viewport.height = height;
    this.canvas.width = width * this.pixelRatio;
    this.canvas.height = height * this.pixelRatio;
    this.canvas.style.width = `${width}px`;
    this.canvas.style.height = `${height}px`;
    this.ctx.imageSmoothingEnabled = false;
    this.requestRender();
  }
}
