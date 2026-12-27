export type Point = { x: number; y: number };
export type CameraFocus = Point & { width: number; height: number };
export type Destination = Point & {
  nombre: string;
  instalacion: boolean;
  placa?: Point;
  juego?: string;
  llocCrupier?: Point;
  celdas?: Point[];
};

export type Footprint = Point & { ancho: number; fondo: number };

export type Prop = Footprint & {
  imagen: string;
  px: number;
  altoPx?: number;
  offsetX?: number;
  offsetY?: number;
  instalacion?: string;
};
export type CasinoWorld = {
  mapa: 'casino';
  revision: number;
  floor: string[][];
  walkable: boolean[][];
  destinos: Record<string, Destination>;
  props: Prop[];
  alfombras?: Footprint[];
  rotulos?: (Point & { texto: string })[];
  luces: (Point & { radio: number })[];
};
