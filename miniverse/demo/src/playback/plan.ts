import type { CasinoWorld, Point } from '../scene/world';

export type VisitorTimeline = {
  clientes: {
    id: string;
    llegada: number;
    sentado: number;
    seLevanta: number;
    salida: number;
    asiento: number;
  }[];
  asientosClientes: Record<number, [number, number][]>;
};

export type Route = { empleado: string; destino: string | null; ruta: Point[]; distancia: number | null };
export type Frame = { id: string; abiertas: string[]; rutas: Route[]; distancia_total: number };

export type Playback = {
  version: number;
  mapa: string;
  revisionMapa: number;
  empleados: { id: string; nombre: string; inicio: Point }[];
  franjas: Frame[];
} & Partial<VisitorTimeline>;

export async function readPlan(name: string): Promise<Playback> {
  const response = await fetch('/api/planes?' + new URLSearchParams({ archivo: name }));
  const result = await response.json();
  if (!response.ok) throw new Error(result.error ?? 'No se pudo cargar el plan.');
  return result;
}

export async function loadPlayback(basePath: string, mode: string, world: CasinoWorld): Promise<Playback> {
  let routeFile = 'rutas.json';
  if (mode === 'plan-equipo') routeFile = 'rutas-equipo.json';
  if (mode === 'turno-corto') routeFile = 'rutas-turno-corto.json';

  const response = await fetch(`${basePath}/${routeFile}`, { cache: 'no-store' });
  if (!response.ok || !response.headers.get('content-type')?.includes('json')) {
    if (routeFile === 'rutas-equipo.json') {
      throw new Error('Carga el plan con iniciar-miniverse.cmd "ruta-del-plan.json".');
    }
    throw new Error(`Genera ${routeFile} con Python siguiendo miniverse/docs/casino.md.`);
  }
  const playback: Playback = await response.json();
  if (playback.version !== 1 || playback.mapa !== world.mapa
      || playback.revisionMapa !== world.revision || !playback.franjas?.length) {
    throw new Error(`Vuelve a generar ${routeFile} para usar el plano actual del casino.`);
  }
  return playback;
}
