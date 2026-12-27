import { Citizen } from '../engine/Citizen';
import type { Renderer } from '../engine/Renderer';
import { SpriteSheet } from '../engine/SpriteSheet';
import type { Playback } from '../playback/plan';
import timing from '../casinoTiming.json';
import { assignStaffModels, staffSpriteConfig } from './characters';

export type Staff = ReadonlyMap<string, Citizen>;

export async function loadStaff(employees: Playback['empleados']) {
  const staff = new Map<string, Citizen>();
  const characters = assignStaffModels(employees.map(employee => employee.id));
  const sheets = new Map<string, SpriteSheet>();
  const models = new Set(characters.values());
  await Promise.all([...models].map(async name => {
    sheets.set(name, await SpriteSheet.load(staffSpriteConfig(name)));
  }));
  const { tileSize } = timing;
  for (const { id, nombre, inicio } of employees) {
    const character = characters.get(id)!;
    staff.set(id, new Citizen(nombre, inicio, sheets.get(character)!, tileSize));
  }
  return staff;
}

export function addStaffLayers(renderer: Renderer, staff: Staff) {
  const { tileSize } = timing;
  const citizens = Array.from(staff.values());
  let visible: Citizen[] = [];
  renderer.addLayer({
    order: 4,
    render() {
      visible = citizens.filter(citizen => citizen.visible);
      for (const citizen of visible) citizen.applySeparation(visible);
    },
  });
  renderer.addLayer({
    order: 20,
    render() {
      // Dealers are drawn with their tables so the rail can cover their legs.
      visible.sort((a, b) => a.y - b.y);
      for (const citizen of visible) {
        if (!citizen.dealerTable) citizen.draw(renderer);
      }
    },
  });
  const nameWidths = new Map<Citizen, number>();
  renderer.addLayer({
    order: 30,
    render(ctx) {
      for (const citizen of citizens) {
        if (!citizen.visible || !citizen.name) continue;
        const labelScale = citizen.spriteSheet.config.renderScale ?? 1;
        ctx.font = `${8 * labelScale}px monospace`;
        let nameWidth = nameWidths.get(citizen);
        if (nameWidth === undefined) {
          nameWidth = ctx.measureText(citizen.name).width;
          nameWidths.set(citizen, nameWidth);
        }
        const tagX = citizen.x + (tileSize - nameWidth) / 2;
        const tagY = citizen.y - citizen.spriteSheet.renderHeight + tileSize - 4 * labelScale;
        if (!renderer.isVisible(tagX - 2 * labelScale, tagY - 8 * labelScale,
          nameWidth + 4 * labelScale, 12 * labelScale)) continue;
        ctx.fillStyle = 'rgba(0,0,0,0.6)';
        ctx.fillRect(tagX - 2 * labelScale, tagY - 8 * labelScale, nameWidth + 4 * labelScale, 12 * labelScale);
        ctx.fillStyle = '#ffffff';
        ctx.fillText(citizen.name, tagX, tagY);
      }
    },
  });
}
