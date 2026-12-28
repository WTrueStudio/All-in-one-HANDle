import type { Staff } from '../people/staff';
import type { Frame, Playback } from '../playback/plan';
import type { Destination } from '../scene/world';

function shiftFor(frame: Frame, id: string, destinations: Record<string, Destination>) {
  const route = frame.rutas.find(item => item.empleado === id);
  const destination = route?.destino;
  let task = 'Sin asignación';
  if (destination === null) task = 'Fuera de turno';
  else if (destination) task = destinations[destination]?.nombre ?? destination;

  let description = task;
  if (destination && route) {
    if (route.distancia === null) description = `Sin ruta a ${task}`;
    else if (route.distancia !== undefined) description = `${task} · ${route.distancia} pasos`;
  }
  return { time: frame.id, task, description, onDuty: destination != null, unavailable: route?.distancia === null };
}

export function addEmployeeSchedules(
  plan: Playback, destinations: Record<string, Destination>, staff: Staff, onTaskClick: (id: string) => void,
) {
  const panel = document.getElementById('casino-employee-schedule')!;
  const heading = document.getElementById('casino-employee-name')!;
  const timeline = panel.querySelector('ol')!;
  const roster = document.querySelector<HTMLDetailsElement>('.casino-staff')!;
  const list = roster.querySelector('ul')!;
  const card = document.querySelector<HTMLTemplateElement>('#employee-card')!;
  const row = document.querySelector<HTMLTemplateElement>('#shift-row')!;
  roster.hidden = false;

  let activeFrame = -1;
  let selected: string | undefined;
  const employees = new Map<string, {
    button: HTMLButtonElement;
    currentTask: HTMLElement;
    shifts: ReturnType<typeof shiftFor>[];
  }>();

  for (const [index, { id, nombre }] of plan.empleados.entries()) {
    const item = card.content.cloneNode(true) as DocumentFragment;
    const button = item.querySelector('button')!;
    const currentTask = item.querySelector<HTMLElement>('.casino-employee-task')!;
    const portrait = item.querySelector<HTMLElement>('.casino-person-portrait')!;
    const employee = staff.get(id)!;
    portrait.style.backgroundImage = `url("${employee.spriteSheet.config.sheets.walk}")`;
    item.querySelector('strong')!.textContent = nombre;
    currentTask.id = `casino-assignment-${index}`;
    button.title = `Horario y tareas de ${nombre}`;
    button.setAttribute('aria-label', button.title);
    button.setAttribute('aria-describedby', currentTask.id);
    button.addEventListener('click', () => openSchedule(id, nombre));
    list.append(item);

    const shifts = plan.franjas.map(frame => shiftFor(frame, id, destinations));
    employees.set(id, { shifts, currentTask, button });
  }

  function openSchedule(id: string, name: string) {
    if (selected === id) return closeSchedule();
    if (selected) employees.get(selected)!.button.setAttribute('aria-expanded', 'false');
    selected = id;
    employees.get(id)!.button.setAttribute('aria-expanded', 'true');
    heading.textContent = name;
    renderSchedule(id);
    panel.hidden = false;
    const current = timeline.querySelector<HTMLElement>('[aria-current="true"]');
    timeline.scrollTop = 0;
    if (current) timeline.scrollTop = current.offsetTop - (timeline.clientHeight - current.offsetHeight) / 2;
    heading.focus();
  }

  function closeSchedule() {
    if (!selected) return;
    const trigger = employees.get(selected)!.button;
    panel.hidden = true;
    selected = undefined;
    trigger.setAttribute('aria-expanded', 'false');
    if (roster.open) trigger.focus();
    else roster.querySelector('summary')!.focus();
  }
  panel.querySelector('button')!.addEventListener('click', closeSchedule);
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && !document.fullscreenElement) closeSchedule();
  });

  function renderSchedule(id: string) {
    timeline.replaceChildren();
    for (const [index, shift] of employees.get(id)!.shifts.entries()) {
      const fragment = row.content.cloneNode(true) as DocumentFragment;
      const item = fragment.querySelector('li')!;
      const period = item.querySelector('strong')!;
      period.textContent = shift.time;
      if (index === activeFrame) {
        item.setAttribute('aria-current', 'true');
        const current = document.createElement('span');
        current.className = 'casino-employee-current';
        current.textContent = 'Franja actual';
        period.append(current);
      }
      const assignment = item.querySelector('button')!;
      assignment.textContent = shift.task;
      assignment.disabled = !shift.onDuty;
      assignment.addEventListener('click', () => {
        onTaskClick(id);
        if (matchMedia('(max-width: 640px)').matches) closeSchedule();
      });
      if (shift.unavailable) {
        const note = document.createElement('small');
        note.textContent = 'Sin ruta disponible';
        item.append(note);
      }
      timeline.append(fragment);
    }
  }

  return (frame: number) => {
    activeFrame = frame;
    for (const { shifts, currentTask, button } of employees.values()) {
      const shift = shifts[frame];
      currentTask.hidden = !shift;
      button.classList.toggle('is-on-duty', shift?.onDuty ?? false);
      if (!shift) continue;
      currentTask.textContent = currentTask.title = shift.description;
    }
    if (selected) renderSchedule(selected);
  };
}
