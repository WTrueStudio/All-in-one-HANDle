import './casinoPresentation.css';

type Furniture = { left: number; bottom: number; px: number; height: number; imagen: string };

export function createCasinoHud(worldSelect: HTMLSelectElement, status: HTMLElement, compact: boolean) {
  document.documentElement.lang = 'es';
  const heading = document.querySelector('h1')!;
  const hint = document.querySelector('.subtitle')!;
  heading.textContent = worldSelect.selectedOptions[0]?.text ?? 'Casino';
  hint.textContent = 'Arrastra para moverte · Usa la rueda para acercarte';

  const header = document.createElement('header');
  header.className = 'casino-header';
  const title = document.createElement('div');
  title.className = 'casino-title';
  const selectors = document.createElement('div');
  selectors.className = 'casino-selectors';
  header.append(title, selectors);
  heading.before(header);
  title.append(heading, hint);

  const controls = worldSelect.parentElement!;
  controls.querySelectorAll('button').forEach(button => { button.hidden = true; });
  selectors.append(labelFor('Plano', worldSelect));
  if (compact) {
    const url = new URL(location.href);
    const mode = document.createElement('select');
    for (const [value, name] of [
      ['asiento', 'Mesas y máquinas'], ['llegadas', 'Llegadas de clientes'],
      ['manana', 'Turno de mañana'], ['turno-corto', 'Turno de tarde'],
    ]) mode.add(new Option(name, value));
    const currentMode = url.searchParams.get('prueba') ?? 'asiento';
    mode.value = Array.from(mode.options).some(option => option.value === currentMode) ? currentMode : 'manana';
    mode.addEventListener('change', () => {
      url.searchParams.set('prueba', mode.value);
      if (mode.value === 'asiento' || mode.value === 'llegadas') url.searchParams.delete('vista');
      location.assign(url.href);
    });
    selectors.append(labelFor('Vista', mode));
  }

  const hud = document.createElement('footer');
  hud.className = 'casino-hud';
  controls.before(hud);
  const actions = document.createElement('div');
  actions.className = 'casino-actions';
  const camera = document.createElement('div');
  camera.className = 'casino-camera';
  controls.append(actions, camera);
  const details = document.createElement('div');
  details.className = 'casino-details';
  const legend = document.createElement('ul');
  legend.className = 'casino-legend';
  legend.setAttribute('aria-label', 'Estado de las instalaciones');
  const states = compact ? [
    ['table', 'Mesa en uso'], ['machine', 'Máquina en uso'], ['staff', 'Personal en puesto'],
    ['open', 'Abierta'], ['closed', 'Cerrada'],
  ] : [['staff', 'Personal en puesto'], ['open', 'Abierta'], ['closed', 'Cerrada']];
  for (const [state, label] of states) {
    const item = document.createElement('li');
    item.className = `casino-key-${state}`;
    item.textContent = label;
    legend.append(item);
  }
  details.append(status, legend);
  hud.append(controls, details);
  return { actions, camera };
}

function labelFor(text: string, select: HTMLSelectElement) {
  const label = document.createElement('label');
  const title = document.createElement('span');
  title.textContent = text;
  label.append(title, select);
  return label;
}

export function drawInstallationState(
  ctx: CanvasRenderingContext2D, x: number, y: number, id: string,
  isOpen: boolean, staffed: boolean, players: number, machine: boolean,
) {
  const tone = players ? (machine ? '#66efcf' : '#ffc972') : staffed ? '#caacff' : isOpen ? '#a7e499' : '#aaa3b6';
  const active = players > 0 || staffed;
  const label = players ? `${id}  ·  ${players}` : id;
  ctx.font = 'bold 19px monospace';
  ctx.textAlign = 'left';
  ctx.textBaseline = 'middle';
  const width = Math.ceil(ctx.measureText(label).width) + 35;
  const left = Math.round(x - width / 2);
  const top = Math.round(y - 14);
  ctx.beginPath();
  ctx.roundRect(left, top, width, 28, 5);
  ctx.fillStyle = active ? '#191220' : 'rgba(24, 19, 28, .9)';
  ctx.fill();
  ctx.lineWidth = active ? 2 : 1;
  ctx.strokeStyle = active ? tone : '#5c4c61';
  ctx.stroke();
  ctx.fillStyle = tone;
  ctx.beginPath();
  if (active) ctx.roundRect(left + 8, y - 5, 10, 10, 2);
  else ctx.arc(left + 13, y, 4, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillText(label, left + 25, y + 1);
}

export function drawActiveMachine(ctx: CanvasRenderingContext2D, prop: Furniture, elapsed: number, reducedMotion: boolean) {
  const { left, bottom, px, height, imagen } = prop;
  const top = bottom - height;
  const front = imagen.endsWith('-frontal');
  const x = left + px * (front ? 0.12 : 0.18);
  const y = top + height * (front ? 0.39 : 0.11);
  const width = px * (front ? 0.76 : 0.64);
  const screenHeight = height * (front ? 0.18 : 0.04);
  ctx.fillStyle = '#082a30';
  ctx.strokeStyle = '#66efcf';
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.roundRect(x, y, width, screenHeight, 3);
  ctx.fill();
  ctx.stroke();

  if (!front) {
    ctx.fillStyle = '#66efcf';
    ctx.fillRect(x + width * 0.2, y + screenHeight * 0.42, width * 0.6, screenHeight * 0.16);
    return;
  }

  ctx.save();
  ctx.clip();
  const cellWidth = width / 3;
  const row = screenHeight * 0.7;
  const phase = reducedMotion ? 0 : elapsed % 3.2;
  const startingDigit = Math.round(left + bottom) % 10;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = `bold ${Math.round(cellWidth * 0.96)}px monospace`;
  for (let reel = 0; reel < 3; reel++) {
    const travel = Math.min(phase, 1 + reel * 0.19) * (8 - reel);
    const number = Math.floor(travel);
    const offset = (travel - number) * row;
    const center = x + (reel + 0.5) * cellWidth;
    if (reel > 0) {
      ctx.fillStyle = '#267168';
      ctx.fillRect(x + reel * cellWidth, y + 2, 1, screenHeight - 4);
    }
    ctx.fillStyle = '#b7ffee';
    for (let digit = -1; digit <= 1; digit++) {
      ctx.fillText(String((10 + startingDigit + number - digit + reel * 3) % 10), center,
        y + screenHeight / 2 + digit * row + offset);
    }
  }
  ctx.restore();
}

export function drawActiveTable(ctx: CanvasRenderingContext2D, prop: Furniture, elapsed: number, reducedMotion: boolean) {
  const { left, bottom, px, height, imagen } = prop;
  const x = left + px * 0.5;
  const y = bottom - height * 0.68;
  const radius = Math.max(4, px * 0.028);
  ctx.save();
  ctx.strokeStyle = '#ffcb79';
  ctx.lineWidth = Math.max(2, px * 0.017);
  ctx.shadowColor = '#ffb34e';
  ctx.shadowBlur = 9;
  ctx.beginPath();
  ctx.ellipse(x, y, px * 0.42, height * 0.23, 0, 0, Math.PI * 2);
  ctx.stroke();
  ctx.shadowBlur = 0;
  if (imagen.includes('ruleta')) {
    const phase = reducedMotion ? 0 : elapsed * 5;
    ctx.fillStyle = '#fff2bb';
    ctx.beginPath();
    ctx.arc(left + px * (0.25 + 0.13 * Math.cos(phase)), y + height * 0.14 * Math.sin(phase), radius * 0.6, 0, Math.PI * 2);
    ctx.fill();
  } else {
    const lift = reducedMotion ? 0 : (1 + Math.sin(elapsed * 4)) * radius * 0.35;
    for (const [index, color] of ['#ffcc6c', '#fff1cb', '#ff966b'].entries()) {
      ctx.fillStyle = color;
      ctx.beginPath();
      ctx.ellipse(x + radius * (index - 1) * 2.4, y + height * 0.1 - lift, radius, radius * 0.57, 0, 0, Math.PI * 2);
      ctx.fill();
    }
  }
  ctx.restore();
}
