import type { SpriteSheetConfig } from './engine';
export { seatedCharacter as casinoSeatedCharacter } from './seatedPreview';

const ORIGINAL_CHARACTERS = ['morty', 'dexter', 'nova', 'rio'] as const;
export const VISITOR_CHARACTERS = [...ORIGINAL_CHARACTERS, 'lucia', 'kenji', 'amina', 'kwame'] as const;

export function selectCasinoVisitors(count: number) {
  const shuffled = [...VISITOR_CHARACTERS];
  for (let index = shuffled.length - 1; index > 0; index--) {
    const swap = Math.floor(Math.random() * (index + 1));
    [shuffled[index], shuffled[swap]] = [shuffled[swap], shuffled[index]];
  }
  return Array.from({ length: count }, (_, index) => shuffled[index % shuffled.length]);
}

export function casinoWalkingCharacter(character: string, renderScale: number): SpriteSheetConfig {
  return {
    sheets: {
      walk: `/universal_assets/citizens/${character}_walk.png`,
      actions: `/universal_assets/citizens/${character}_actions.png`,
    },
    animations: {
      idle_down: { sheet: 'actions', row: 3, frames: 4, speed: 0.5 },
      walk_down: { sheet: 'walk', row: 0, frames: 4, speed: 0.15 },
      walk_up: { sheet: 'walk', row: 1, frames: 4, speed: 0.15 },
      walk_left: { sheet: 'walk', row: 2, frames: 4, speed: 0.15 },
      walk_right: { sheet: 'walk', row: 3, frames: 4, speed: 0.15 },
    },
    frameWidth: 64,
    frameHeight: 64,
    renderScale,
  };
}

export function casinoStaffCharacter(character: string, renderScale: number): SpriteSheetConfig {
  const walking = casinoWalkingCharacter(character, renderScale);
  return {
    ...walking,
    sheets: { walk: `/universal_assets/citizens/${character}_casino_staff.png` },
    animations: {
      ...walking.animations,
      idle_down: { sheet: 'walk', row: 4, frames: 4, speed: 0.5 },
      idle_up: { sheet: 'walk', row: 1, frames: 1, speed: 0.5 },
      idle_left: { sheet: 'walk', row: 2, frames: 1, speed: 0.5 },
      idle_right: { sheet: 'walk', row: 3, frames: 1, speed: 0.5 },
    },
  };
}

export function casinoStaffCharacters(ids: string[]) {
  const characters = new Map<string, string>();
  const used = new Set<number>();
  for (const id of [...ids].sort()) {
    let index = 0;
    for (const char of id) index = (index * 31 + char.charCodeAt(0)) % ORIGINAL_CHARACTERS.length;
    if (used.size < ORIGINAL_CHARACTERS.length) {
      while (used.has(index)) index = (index + 1) % ORIGINAL_CHARACTERS.length;
    }
    used.add(index);
    characters.set(id, ORIGINAL_CHARACTERS[index]);
  }
  return characters;
}
