import type { SpriteSheetConfig } from '@miniverse/core';
import { seatedCharacter } from './seatedPreview';

const ASSET_PATH = '/worlds/casino/citizens';
const STAFF_CHARACTERS = ['iris', 'leo', 'mina', 'gael', 'alma', 'hugo'];
export const VISITOR_CHARACTERS = [
  'ada', 'bruno', 'celia', 'dario', 'elena', 'felix', 'gala',
  'hector', 'ines', 'joel', 'lara', 'mateo', 'nora', 'oscar',
  'amelia', 'biel', 'carla', 'demian', 'elsa', 'ferran',
  'hana', 'jan', 'maya', 'nadim', 'olivia', 'pablo',
] as const;

export function selectCasinoVisitors(count: number) {
  const shuffled = [...VISITOR_CHARACTERS];
  for (let index = shuffled.length - 1; index > 0; index--) {
    const swap = Math.floor(Math.random() * (index + 1));
    [shuffled[index], shuffled[swap]] = [shuffled[swap], shuffled[index]];
  }
  return Array.from({ length: count }, (_, index) => shuffled[index % shuffled.length]);
}

const staffRows = { personal: 0, seguridad: 4, dealer: 8, descanso: 12 } as const;
export type StaffRole = keyof typeof staffRows;

export function casinoWalkingCharacter(character: string, renderScale: number, role?: StaffRole): SpriteSheetConfig {
  const firstRow = role ? staffRows[role] : 0;
  const animations: SpriteSheetConfig['animations'] = {};
  for (const [index, direction] of ['down', 'up', 'left', 'right'].entries()) {
    const row = firstRow + index;
    animations[`walk_${direction}`] = { sheet: 'walk', row, frames: 4, speed: 0.15 };
    animations[`idle_${direction}`] = { sheet: 'walk', row, frames: 1, speed: 0.5 };
  }
  return {
    frameWidth: 64,
    frameHeight: 64,
    renderScale,
    sheets: { walk: `${ASSET_PATH}/${character}_walk.png` },
    animations,
  };
}

export function casinoSeatedCharacter(character: string, renderScale: number) {
  const custom = VISITOR_CHARACTERS.some(visitor => visitor === character);
  return seatedCharacter(character, renderScale, custom ? ASSET_PATH : undefined);
}

export function casinoStaffCharacters(ids: string[]) {
  const characters = new Map<string, string>();
  const used = new Set<number>();
  for (const id of [...ids].sort()) {
    let index = 0;
    for (const char of id) index = (index * 31 + char.charCodeAt(0)) % STAFF_CHARACTERS.length;
    if (used.size < STAFF_CHARACTERS.length) {
      while (used.has(index)) index = (index + 1) % STAFF_CHARACTERS.length;
    }
    used.add(index);
    characters.set(id, STAFF_CHARACTERS[index]);
  }
  return characters;
}

export function casinoStaffRole(destination: string, type?: string): StaffRole {
  if (destination === 'descanso') return 'descanso';
  if (type === 'seguretat' || destination.startsWith('seguretat_') || destination === 'camaras') return 'seguridad';
  if (type === 'taula' || /^(taula|mesa|blackjack|poquer)_/.test(destination)) return 'dealer';
  return 'personal';
}
