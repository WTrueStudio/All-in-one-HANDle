interface AnimationDef {
  sheet: string;
  row: number;
  frames: number;
  speed: number;
  flipX?: boolean;
}

export interface SpriteSheetConfig {
  sheets: Record<string, string>;
  animations: Record<string, AnimationDef>;
  frameWidth: number;
  frameHeight: number;
  renderScale?: number;
}

export interface SpriteView {
  readonly ctx: CanvasRenderingContext2D;
  isVisible(left: number, top: number, width: number, height: number): boolean;
}

export class SpriteSheet {
  private readonly images = new Map<string, HTMLImageElement>();

  private constructor(readonly config: SpriteSheetConfig) {}

  static async load(config: SpriteSheetConfig) {
    const sheet = new SpriteSheet(config);
    const images = Object.entries(config.sheets);
    await Promise.all(images.map(async ([key, url]) => {
      const image = new Image();
      image.src = url;
      try {
        await image.decode();
        sheet.images.set(key, image);
      } catch {
        // Optional sheets may be missing. Callers check required poses.
      }
    }));
    return sheet;
  }

  get renderWidth(): number {
    return this.config.frameWidth * (this.config.renderScale ?? 1);
  }

  get renderHeight(): number {
    return this.config.frameHeight * (this.config.renderScale ?? 1);
  }

  getImage(sheetKey: string): HTMLImageElement | undefined {
    return this.images.get(sheetKey);
  }

  draw(view: SpriteView, animationName: string, seconds: number, x: number, y: number, offset = 0) {
    const { renderWidth, renderHeight } = this;
    if (!view.isVisible(x, y, renderWidth, renderHeight)) return;

    const { ctx } = view;
    const anim = this.config.animations[animationName];
    if (!anim) return;

    const img = this.images.get(anim.sheet);
    if (!img) return;

    const { frameWidth, frameHeight } = this.config;
    const frame = Math.floor(seconds / anim.speed) + offset;
    const sx = (frame % anim.frames) * frameWidth;
    const sy = anim.row * frameHeight;

    if (anim.flipX) {
      ctx.save();
      ctx.translate(x + renderWidth, y);
      ctx.scale(-1, 1);
      ctx.drawImage(img, sx, sy, frameWidth, frameHeight, 0, 0, renderWidth, renderHeight);
      ctx.restore();
    } else {
      ctx.drawImage(img, sx, sy, frameWidth, frameHeight, x, y, renderWidth, renderHeight);
    }
  }
}
