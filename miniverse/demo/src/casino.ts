import { Renderer } from './engine/Renderer';
import { addStaffLayers, loadStaff } from './people/staff';
import type { Playback } from './playback/plan';
import { addCasinoFloor } from './scene/decor';
import { buildLayout } from './scene/layout';
import { addCasinoScene } from './scene/render';
import type { CasinoWorld } from './scene/world';
import { setupCamera } from './ui/camera';
import timing from './casinoTiming.json';

export async function createCasino(world: CasinoWorld, basePath: string, employees: Playback['empleados']) {
  const container = document.getElementById('miniverse-container')!;
  const statusBar = document.getElementById('status-bar')!;
  const renderer = new Renderer(container, 2);
  addCasinoFloor(renderer, world, timing.tileSize);
  const layout = await buildLayout(world, basePath);
  const staff = await loadStaff(employees);
  addStaffLayers(renderer, staff);
  const scene = addCasinoScene(renderer, world, layout, staff);
  const camera = setupCamera(renderer, world, container, staff);
  return { renderer, scene, layout, camera, world, statusBar, staff };
}

export type Casino = Awaited<ReturnType<typeof createCasino>>;
