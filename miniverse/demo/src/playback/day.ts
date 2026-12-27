import type { Casino } from '../casino';
import { loadVisitorSheets } from '../people/characters';
import { setupPlayback } from '../ui/playback';
import { addEmployeeSchedules } from '../ui/staff';
import { DayClock } from './clock';
import type { Playback } from './plan';
import { positionStaff, prepareSchedule } from './schedule';
import { prepareDayVisitors, type DayVisitors } from './visitors';

export async function prepareDay(casino: Casino, plan: Playback) {
  const { camera, world, layout, staff, renderer, scene, statusBar } = casino;
  const schedule = prepareSchedule(plan, staff, layout.workstations);
  const updateSchedules = addEmployeeSchedules(plan, world.destinos, staff, camera.followEmployee);
  let visitors: DayVisitors | undefined;
  if (plan.clientes?.length) {
    const sheets = await loadVisitorSheets();
    visitors = prepareDayVisitors(plan, layout.seats, schedule, sheets);
    camera.initialFocus(visitors.focus);
  }

  return function startDay() {
    const clock = new DayClock(schedule);
    const controls = setupPlayback(statusBar, clock, Boolean(visitors), refresh);
    let activeIndex = -1;

    function refresh() {
      const index = clock.frameIndex;
      const frame = schedule.frames[index];
      if (index !== activeIndex) {
        activeIndex = index;
        scene.opened = new Set(frame.abiertas);
        updateSchedules(index);
        controls.showFrame(index);
      }

      positionStaff(frame, clock.elapsed, schedule.stepsPerSecond, scene.staffed);
      const inside = visitors?.update(scene, clock.elapsed);
      controls.update(frame.end, inside);
      renderer.continuous = clock.playing;
      renderer.requestRender();
    }

    renderer.addLayer({
      order: -1,
      render(_ctx, delta) {
        if (clock.advance(delta)) refresh();
      },
    });
    refresh();
  };
}
