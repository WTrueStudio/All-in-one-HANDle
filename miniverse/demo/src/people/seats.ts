import type { SpriteSheetConfig } from '../engine/SpriteSheet';

const seatedRows = {
  norte: 0, noreste: 1, este: 2, sureste: 3,
  suroeste: 5, oeste: 6, noroeste: 7,
  maquinaNorte: 8, maquinaSur: 9,
} as const;

type SeatedAnimation = keyof typeof seatedRows;

export type SeatView = {
  animation: SeatedAnimation;
  // The seat's position relative to the furniture beside it.
  layer: 'rear' | 'side' | 'front';
  cushion?: readonly [x: number, y: number];
};

const seatViews: Partial<Record<string, SeatView>> = {
  'taburete-atras-derecha': { animation: 'noreste', layer: 'front' },
  'taburete-atras-izquierda': { animation: 'noroeste', layer: 'front' },
  'taburete-respaldo': { animation: 'norte', layer: 'front' },
  'taburete-casi-perfil-derecha': { animation: 'este', layer: 'side', cushion: [0.58, 0.30] },
  'taburete-casi-perfil-izquierda': { animation: 'oeste', layer: 'side', cushion: [0.42, 0.30] },
  'taburete-diagonal-derecha': { animation: 'sureste', layer: 'rear' },
  'taburete-diagonal-izquierda': { animation: 'suroeste', layer: 'rear' },
  'taburete-alto-respaldo': { animation: 'maquinaNorte', layer: 'front' },
  'taburete-alto-frente': { animation: 'maquinaSur', layer: 'rear' },
};

export const SEATED_HIP_Y = 47;

export function seatView(image: string): SeatView | undefined {
  return seatViews[image];
}

export function seatedCharacter(character: string, renderScale: number): SpriteSheetConfig {
  const animations: SpriteSheetConfig['animations'] = {};
  for (const [name, row] of Object.entries(seatedRows)) {
    animations[name] = { sheet: 'seated', row, frames: 12, speed: 0.16 };
  }
  return {
    frameWidth: 64,
    frameHeight: 64,
    renderScale,
    sheets: { seated: `/universal_assets/citizens/${character}_seated_views.png` },
    animations,
  };
}
