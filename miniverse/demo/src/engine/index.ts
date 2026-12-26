import { Renderer } from './Renderer';
import type { RenderLayer } from './Renderer';
import { Citizen } from './Citizen';
import type { CitizenConfig } from './Citizen';
import { SpriteSheet } from '../../../packages/core/src/sprites/SpriteSheet';

interface MiniverseConfig {
  container: HTMLElement;
  basePath: string;
  width: number;
  height: number;
  tileSize: number;
  pixelRatio: number;
  citizens: CitizenConfig[];
}

export class Miniverse {
  private readonly renderer: Renderer;
  private readonly citizens: Citizen[] = [];

  constructor(private readonly config: MiniverseConfig) {
    const { container, width, height, pixelRatio } = config;
    this.renderer = new Renderer(container, width, height, pixelRatio);

    this.renderer.addLayer({
      order: 4,
      render: () => {
        const visible = this.citizens.filter(citizen => citizen.visible);
        for (const citizen of visible) citizen.applySeparation(visible);
      },
    });

    this.renderer.addLayer({
      order: 20,
      render: ctx => {
        const visible = this.citizens.filter(citizen => citizen.visible).sort((a, b) => a.y - b.y);
        for (const citizen of visible) {
          if (!citizen.dealerTable) citizen.draw(ctx);
        }
      },
    });

    this.renderer.addLayer({
      order: 30,
      render: ctx => {
        for (const citizen of this.citizens) {
          if (!citizen.visible || !citizen.name) continue;
          const labelScale = citizen.spriteSheet.config.renderScale ?? 1;
          ctx.font = `${8 * labelScale}px monospace`;
          const nameWidth = ctx.measureText(citizen.name).width;
          const tagX = citizen.x + (config.tileSize - nameWidth) / 2;
          const tagY = citizen.y - citizen.spriteSheet.renderHeight + config.tileSize - 4 * labelScale;
          ctx.fillStyle = 'rgba(0,0,0,0.6)';
          ctx.fillRect(tagX - 2 * labelScale, tagY - 8 * labelScale, nameWidth + 4 * labelScale, 12 * labelScale);
          ctx.fillStyle = '#ffffff';
          ctx.fillText(citizen.name, tagX, tagY);
        }
      },
    });
  }

  async start() {
    for (const config of this.config.citizens) {
      const sheet = new SpriteSheet(config.sprite);
      await sheet.load(this.config.basePath);
      this.citizens.push(new Citizen(config, sheet, this.config.tileSize));
    }
    this.renderer.start();
  }

  getCanvas() {
    return this.renderer.canvas;
  }

  resizeViewport(width: number, height: number) {
    this.renderer.resize(width, height);
  }

  getCamera() {
    return this.renderer.camera;
  }

  addLayer(layer: RenderLayer) {
    this.renderer.addLayer(layer);
  }

  getCitizen(id: string) {
    return this.citizens.find(citizen => citizen.id === id);
  }

  getCitizens() {
    return this.citizens;
  }
}

export { SpriteSheet };
export type { SpriteSheetConfig } from '../../../packages/core/src/sprites/SpriteSheet';
export { Pathfinder } from '../../../packages/core/src/scene/Pathfinder';
