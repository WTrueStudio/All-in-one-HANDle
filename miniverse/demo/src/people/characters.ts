import { SpriteSheet, type SpriteSheetConfig } from '../engine/SpriteSheet';
import { seatedCharacter } from './seats';

export const CHARACTER_SCALE = 1.5;
const ORIGINAL_CHARACTERS = ['morty', 'dexter', 'nova', 'rio'] as const;
export const VISITOR_CHARACTERS = [...ORIGINAL_CHARACTERS, 'lucia', 'kenji', 'amina', 'kwame'] as const;

export function selectCasinoVisitors(count: number) {
  const shuffled = [...VISITOR_CHARACTERS];
  for (let index = shuffled.length - 1; index > 0; index--) {
    const swap = Math.floor(Math.random() * (index + 1));
    [shuffled[index], shuffled[swap]] = [shuffled[swap], shuffled[index]];
  }
  const cast = [];
  for (let index = 0; index < count; index++) {
    cast.push(shuffled[index % shuffled.length]);
  }
  return cast;
}

function walkingSpriteConfig(character: string): SpriteSheetConfig {
  // The left-facing sheets for Dexter and Rio contain a right-facing frame.
  const mirrorLeft = character === 'dexter' || character === 'rio';
  const left = { sheet: 'walk', row: 2, flipX: mirrorLeft };
  if (mirrorLeft) left.row = 3;
  return {
    sheets: {
      walk: `/universal_assets/citizens/${character}_walk.png`,
      actions: `/universal_assets/citizens/${character}_actions.png`,
    },
    animations: {
      idle_down: { sheet: 'actions', row: 3, frames: 4, speed: 0.5 },
      idle_up: { sheet: 'walk', row: 1, frames: 1, speed: 0.5 },
      idle_left: { ...left, frames: 1, speed: 0.5 },
      idle_right: { sheet: 'walk', row: 3, frames: 1, speed: 0.5 },
      walk_down: { sheet: 'walk', row: 0, frames: 4, speed: 0.15 },
      walk_up: { sheet: 'walk', row: 1, frames: 4, speed: 0.15 },
      walk_left: { ...left, frames: 4, speed: 0.15 },
      walk_right: { sheet: 'walk', row: 3, frames: 4, speed: 0.15 },
    },
    frameWidth: 64,
    frameHeight: 64,
    renderScale: CHARACTER_SCALE,
  };
}

export function staffSpriteConfig(character: string): SpriteSheetConfig {
  const walking = walkingSpriteConfig(character);
  return {
    ...walking,
    sheets: { walk: `/universal_assets/citizens/${character}_casino_staff.png` },
    animations: {
      ...walking.animations,
      idle_down: { sheet: 'walk', row: 4, frames: 4, speed: 0.5 },
    },
  };
}

export function assignStaffModels(ids: string[]) {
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

export function loadSeatedCharacter(name: string) {
  return SpriteSheet.load(seatedCharacter(name, CHARACTER_SCALE));
}

export type VisitorSheets = { walking: SpriteSheet; seated: SpriteSheet };

export async function loadVisitorSheets() {
  const sheets = new Map<string, VisitorSheets>();
  await Promise.all(VISITOR_CHARACTERS.map(async name => {
    const [walking, seated] = await Promise.all([
      SpriteSheet.load(walkingSpriteConfig(name)),
      loadSeatedCharacter(name),
    ]);
    if (!walking.getImage('walk') || !seated.getImage('seated')) {
      throw new Error(`Faltan sprites de ${name} para reproducir las llegadas.`);
    }
    sheets.set(name, { walking, seated });
  }));
  return sheets;
}
