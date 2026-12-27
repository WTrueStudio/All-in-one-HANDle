import assert from 'node:assert/strict';
import { after, test } from 'node:test';
import { createServer } from 'vite';

const vite = await createServer({
  configFile: false,
  server: { middlewareMode: true, hmr: false, watch: null },
});
after(() => vite.close());

const { walkerAt, walkingSteps } = await vite.ssrLoadModule('/src/people/walking.ts');
const { DayClock } = await vite.ssrLoadModule('/src/playback/clock.ts');
const { prepareSchedule } = await vite.ssrLoadModule('/src/playback/schedule.ts');
const { VISITOR_CHARACTERS } = await vite.ssrLoadModule('/src/people/characters.ts');
const { prepareDayVisitors } = await vite.ssrLoadModule('/src/playback/visitors.ts');
const { rearLedCovered } = await vite.ssrLoadModule('/src/scene/effects.ts');

test('The clock pauses on seek and replays after an overnight shift', () => {
  const plan = {
    empleados: [],
    franjas: [{ id: '23:00-00:00', rutas: [] }, { id: '00:30-01:30', rutas: [] }],
  };
  const schedule = prepareSchedule(plan, new Map(), new Map());
  const clock = new DayClock(schedule);
  assert.equal(schedule.duration, 150);
  clock.seek(89);
  clock.advance(10);
  assert.equal(clock.elapsed, 89);
  assert.equal(clock.frameIndex, 0);
  clock.seek(90);
  assert.equal(clock.frameIndex, 1);
  clock.toggle();
  clock.speed = 2;
  clock.advance(10);
  assert.equal(clock.finished, true);
  assert.equal(clock.playing, false);
  clock.toggle();
  assert.equal(clock.elapsed, 0);
  assert.equal(clock.playing, true);
});

test('A walker faces the new direction exactly at the turn', () => {
  const steps = walkingSteps([{ x: 0, y: 0 }, { x: 32, y: 0 }, { x: 32, y: 48 }]);
  const sheet = {};
  assert.equal(walkerAt(steps, 31.9, 0, sheet).animation, 'walk_right');
  assert.equal(walkerAt(steps, 32, 0, sheet).animation, 'walk_down');
  assert.equal(walkerAt(steps, 32, 0, sheet, true).animation, 'idle_down');
  assert.equal(walkerAt(steps, 80, 0, sheet).y, 48);
});

test('Seeking across hours includes the full walk before and after a visit', () => {
  const sheets = new Map([[VISITOR_CHARACTERS[0], { walking: {}, seated: {} }]]);
  const seat = { index: 7, left: 0, px: 32, bottom: 112 };
  const plan = {
    clientes: [{ id: 'guest', llegada: 60, sentado: 61, seLevanta: 119, salida: 120, asiento: 7 }],
    asientosClientes: { 7: [[0, 0], [0, 1], [0, 2]] },
  };
  const schedule = { stepsPerSecond: 4, duration: 180 };
  const visitors = prepareDayVisitors(plan, [seat], schedule, sheets);
  const scene = {
    walkers: [],
    clearSeats() { this.seated = false; },
    sit() { this.seated = true; },
  };
  for (const minute of [59, 120, 59]) {
    assert.equal(visitors.update(scene, minute), 1);
    assert.equal(scene.walkers.length, 1);
    assert.equal(scene.seated, false);
  }
  assert.equal(visitors.update(scene, 61), 1);
  assert.equal(scene.seated, true);
  assert.equal(scene.walkers.length, 0);
  assert.equal(visitors.update(scene, 122), 0);
  assert.equal(scene.seated, false);
});

test('A rear light stays active when the front cabinet moves away', () => {
  const rear = { left: 0, bottom: 242, px: 138, height: 242, sprite: { width: 138, height: 242 } };
  const front = { left: -1, bottom: 322, px: 140, height: 287, sprite: { width: 140, height: 287 } };
  assert.equal(rearLedCovered(rear, [front]), true);
  front.left += 32;
  assert.equal(rearLedCovered(rear, [front]), false);
});
