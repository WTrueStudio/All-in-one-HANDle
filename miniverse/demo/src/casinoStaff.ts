type StaffSchedule = {
  empleados: { id: string; nombre: string }[];
  franjas: {
    id: string;
    rutas: { empleado: string; destino: string; distancia: number | null }[];
  }[];
};

export function addEmployeeSchedules(
  container: HTMLElement, hud: HTMLElement, schedule: StaffSchedule,
  destinations: Record<string, { nombre: string }>, onTaskClick: (employee: string) => void,
) {
  const stage = document.createElement('div');
  stage.className = 'casino-stage';
  container.before(stage);

  const panel = document.createElement('aside');
  panel.id = 'casino-employee-schedule';
  panel.className = 'casino-employee-panel';
  panel.setAttribute('aria-labelledby', 'casino-employee-name');
  panel.hidden = true;
  const header = document.createElement('div');
  header.className = 'casino-employee-header';
  const title = document.createElement('div');
  const label = document.createElement('p');
  label.textContent = 'Horario y tareas';
  const heading = document.createElement('h2');
  heading.id = 'casino-employee-name';
  heading.tabIndex = -1;
  title.append(label, heading);
  const close = document.createElement('button');
  close.type = 'button';
  close.className = 'casino-schedule-icon';
  close.textContent = '×';
  close.setAttribute('aria-label', 'Cerrar horario');
  header.append(title, close);
  const timeline = document.createElement('ol');
  timeline.className = 'casino-employee-timeline';
  panel.append(header, timeline);
  stage.append(container, panel);

  const roster = document.createElement('ul');
  roster.className = 'casino-employee-roster';
  roster.setAttribute('aria-label', 'Empleados del turno');
  hud.append(roster);
  let activeFrame = -1;
  let selected: string | undefined;

  const employees = new Map(schedule.empleados.map(({ id, nombre }) => {
    const shifts = schedule.franjas.map(frame => {
      const route = frame.rutas.find(item => item.empleado === id);
      return {
        time: frame.id,
        task: route ? destinations[route.destino]?.nombre ?? route.destino : 'Sin asignación',
        route,
      };
    });
    const card = document.createElement('li');
    const info = document.createElement('div');
    const name = document.createElement('strong');
    name.textContent = nombre;
    const currentTask = document.createElement('span');
    currentTask.className = 'casino-employee-task';
    currentTask.hidden = true;
    info.append(name, currentTask);
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'casino-schedule-icon';
    button.setAttribute('aria-label', `Horario y tareas de ${nombre}`);
    button.setAttribute('aria-expanded', 'false');
    button.setAttribute('aria-controls', panel.id);
    button.title = `Horario y tareas de ${nombre}`;
    const icon = document.createElement('span');
    icon.className = 'casino-note-icon';
    icon.setAttribute('aria-hidden', 'true');
    button.append(icon);
    card.append(info, button);
    roster.append(card);
    button.addEventListener('click', () => {
      if (selected === id) {
        closeSchedule();
        return;
      }
      if (selected) employees.get(selected)?.button.setAttribute('aria-expanded', 'false');
      selected = id;
      button.setAttribute('aria-expanded', 'true');
      heading.textContent = nombre;
      renderSchedule();
      panel.hidden = false;
      panel.scrollTop = 0;
      heading.focus();
    });
    return [id, { shifts, currentTask, button }] as const;
  }));

  function closeSchedule() {
    const trigger = selected ? employees.get(selected)?.button : undefined;
    panel.hidden = true;
    selected = undefined;
    trigger?.setAttribute('aria-expanded', 'false');
    trigger?.focus();
  }
  close.addEventListener('click', closeSchedule);
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && selected && !document.fullscreenElement) closeSchedule();
  });

  function renderSchedule() {
    const employee = selected ? employees.get(selected) : undefined;
    if (!employee) return;
    timeline.replaceChildren(...employee.shifts.map(({ time, task, route }, index) => {
      const item = document.createElement('li');
      const period = document.createElement('strong');
      period.textContent = time;
      if (index === activeFrame) {
        item.setAttribute('aria-current', 'true');
        const current = document.createElement('span');
        current.className = 'casino-employee-current';
        current.textContent = 'Franja actual';
        period.append(current);
      }
      const assignment = document.createElement('button');
      assignment.type = 'button';
      assignment.className = 'casino-task-focus';
      assignment.textContent = task;
      assignment.title = 'Enfocar y seguir a este empleado';
      assignment.addEventListener('click', () => onTaskClick(selected!));
      item.append(period, assignment);
      if (route?.distancia === null) {
        const note = document.createElement('small');
        note.textContent = 'Sin ruta disponible';
        item.append(note);
      }
      return item;
    }));
  }

  return (frame: number) => {
    activeFrame = frame;
    for (const { shifts, currentTask } of employees.values()) {
      const shift = shifts[frame];
      currentTask.hidden = !shift;
      if (!shift) continue;
      const distance = shift.route?.distancia;
      const text = distance === null ? `Sin ruta a ${shift.task}`
        : distance === undefined ? shift.task : `${shift.task} · ${distance} pasos`;
      currentTask.textContent = currentTask.title = text;
    }
    renderSchedule();
  };
}
