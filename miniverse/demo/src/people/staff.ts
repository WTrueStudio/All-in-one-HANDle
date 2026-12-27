import { Citizen } from '../engine/Citizen';
import type { Renderer } from '../engine/Renderer';
import { SpriteSheet } from '../engine/SpriteSheet';
import type { Playback } from '../playback/plan';
import timing from '../casinoTiming.json';
import { casinoStaffCharacter, casinoStaffCharacters } from './characters';

export type Staff = ReadonlyMap<string, Citizen>;

export async function loadStaff(renderer: Renderer, employees: Playback['empleados']) {
  const staff = new Map<string, Citizen>();
  const characters = casinoStaffCharacters(employees.map(employee => employee.id));
  const { tileSize } = timing;
  for (const { id, nombre, inicio } of employees) {
    const character = characters.get(id)!;
    const sheet = await SpriteSheet.load(casinoStaffCharacter(character));
    staff.set(id, new Citizen(nombre, inicio, sheet, tileSize));
  }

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
    render(ctx) {
      // Dealers are drawn with their tables so the rail can cover their legs.
      visible.sort((a, b) => a.y - b.y);
      for (const citizen of visible) {
        if (!citizen.dealerTable) citizen.draw(ctx);
      }
    },
  });
  renderer.addLayer({
    order: 30,
    render(ctx) {
      for (const citizen of citizens) {
        if (!citizen.visible || !citizen.name) continue;
        const labelScale = citizen.spriteSheet.config.renderScale ?? 1;
        ctx.font = `${8 * labelScale}px monospace`;
        const nameWidth = ctx.measureText(citizen.name).width;
        const tagX = citizen.x + (tileSize - nameWidth) / 2;
        const tagY = citizen.y - citizen.spriteSheet.renderHeight + tileSize - 4 * labelScale;
        ctx.fillStyle = 'rgba(0,0,0,0.6)';
        ctx.fillRect(tagX - 2 * labelScale, tagY - 8 * labelScale, nameWidth + 4 * labelScale, 12 * labelScale);
        ctx.fillStyle = '#ffffff';
        ctx.fillText(citizen.name, tagX, tagY);
      }
    },
  });
  return staff;
}
