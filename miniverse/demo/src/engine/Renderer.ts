import { Camera } from '../../../packages/core/src/renderer/Camera';

export interface RenderLayer {
  order: number;
  render(ctx: CanvasRenderingContext2D, delta: number): void;
}

export class Renderer {
  readonly canvas: HTMLCanvasElement;
  readonly ctx: CanvasRenderingContext2D;
  readonly camera: Camera;

  private layers: RenderLayer[] = [];
  private lastTime = 0;

  constructor(container: HTMLElement, width: number, height: number, private readonly pixelRatio: number) {
    this.canvas = document.createElement('canvas');
    this.canvas.width = width * pixelRatio;
    this.canvas.height = height * pixelRatio;
    this.canvas.style.imageRendering = 'pixelated';
    this.canvas.style.width = `${width}px`;
    this.canvas.style.height = `${height}px`;

    const ctx = this.canvas.getContext('2d');
    if (!ctx) throw new Error('Could not get 2D context');
    this.ctx = ctx;
    this.ctx.imageSmoothingEnabled = false;

    this.camera = new Camera();
    container.appendChild(this.canvas);
  }

  addLayer(layer: RenderLayer) {
    this.layers.push(layer);
    this.layers.sort((a, b) => a.order - b.order);
  }

  start() {
    this.lastTime = performance.now();
    const loop = (time: number) => {
      const delta = (time - this.lastTime) / 1000;
      this.lastTime = time;
      this.render(delta);
      requestAnimationFrame(loop);
    };
    requestAnimationFrame(loop);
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
    this.canvas.width = width * this.pixelRatio;
    this.canvas.height = height * this.pixelRatio;
    this.canvas.style.width = `${width}px`;
    this.canvas.style.height = `${height}px`;
    this.ctx.imageSmoothingEnabled = false;
  }
}
