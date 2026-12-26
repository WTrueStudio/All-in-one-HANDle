import type { Miniverse } from './engine';

type Point = { x: number; y: number };
type Footprint = Point & { ancho: number; fondo: number };
type Entrance = Point & { celdas?: Point[] };
type FloorPlan = {
  floor: string[][];
  walkable: boolean[][];
  destinos: Record<string, Entrance>;
  props: (Footprint & { imagen: string })[];
  alfombras?: Footprint[];
  luces: (Point & { radio: number })[];
};

export async function loadCasinoProp(name: string, basePath: string) {
  const path = name === 'bar' ? 'decor/botellero-nogal' : `props/${name}`;
  const sprite = new Image();
  sprite.src = `${basePath}/${path}.png`;
  await sprite.decode();
  return sprite;
}

function makeCanvas(width: number, height: number) {
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  return canvas;
}

function pattern(ctx: CanvasRenderingContext2D, width: number, height: number,
  paint: (tile: CanvasRenderingContext2D) => void) {
  const tile = makeCanvas(width, height);
  paint(tile.getContext('2d')!);
  return ctx.createPattern(tile, 'repeat')!;
}

function carpet(ctx: CanvasRenderingContext2D, lounge: boolean) {
  return pattern(ctx, 64, 64, tile => {
    tile.fillStyle = lounge ? '#39204b' : '#192249';
    tile.fillRect(0, 0, 64, 64);
    tile.strokeStyle = lounge ? '#542c59' : '#293765';
    tile.lineWidth = 1.5;
    for (const [x, y] of [[16, 16], [48, 48]]) {
      // Four-pointed stars woven into the casino carpet.
      tile.beginPath();
      for (let i = 0; i < 8; i++) {
        const radius = i % 2 ? 3.5 : 11;
        tile.lineTo(x + Math.cos(i * Math.PI / 4) * radius, y + Math.sin(i * Math.PI / 4) * radius);
      }
      tile.closePath();
      tile.stroke();
      tile.fillStyle = lounge ? '#b76078' : '#4a628f';
      tile.fillRect(x - 1, y - 1, 2, 2);
    }
    tile.fillStyle = lounge ? '#844268' : '#45537f';
    tile.fillRect(47, 15, 2, 2);
    tile.fillRect(15, 47, 2, 2);
  });
}

function walnut(ctx: CanvasRenderingContext2D) {
  return pattern(ctx, 128, 48, tile => {
    const colors = ['#462338', '#552439', '#4a2336', '#4f2139'];
    colors.forEach((color, row) => {
      const y = row * 12;
      const seam = (row * 32 + 29) % 128;
      tile.fillStyle = color;
      tile.fillRect(0, y, 128, 12);
      tile.fillStyle = '#321b35';
      tile.fillRect(0, y, 128, 1);
      tile.fillRect(seam, y, 1, 12);
      tile.fillStyle = '#702e45';
      tile.fillRect(0, y + 1, 128, 1);
      tile.fillStyle = '#99556866';
      tile.fillRect(seam + 4, y + 8, 24, 1);
      tile.fillRect(6, y + 4, 17, 1);
    });
  });
}

function stone(ctx: CanvasRenderingContext2D, size: number) {
  return pattern(ctx, size * 2, size * 2, tile => {
    ['#bfaa8e', '#c8b699', '#cfbc9d', '#bfa98b'].forEach((color, index) => {
      const x = (index % 2) * size;
      const y = Math.floor(index / 2) * size;
      tile.fillStyle = '#8a7563';
      tile.fillRect(x, y, size, size);
      tile.fillStyle = color;
      tile.fillRect(x + 1, y + 1, size - 1, size - 1);
      tile.strokeStyle = '#e9d8bd80';
      tile.beginPath();
      tile.moveTo(x + 3, y + size - 5);
      tile.lineTo(x + size * 0.57, y + size * 0.45);
      tile.lineTo(x + size - 3, y + 6 + index);
      tile.stroke();
    });
  });
}

function wall(ctx: CanvasRenderingContext2D, size: number) {
  return pattern(ctx, size, size, tile => {
    tile.fillStyle = '#100e29';
    tile.fillRect(0, 0, size, size);
    tile.fillStyle = '#271945';
    tile.fillRect(1, 5, size - 2, size - 13);
    tile.fillStyle = '#50306c';
    tile.fillRect(1, 5, size - 2, 2);
    tile.fillStyle = '#f89188';
    tile.fillRect(0, size - 8, size, 1);
    tile.fillStyle = '#ff4e97';
    tile.fillRect(1, 10, size - 2, 4);
    tile.fillStyle = '#ffbfc7';
    tile.fillRect(1, 11, size - 2, 1);
    tile.fillStyle = '#17141c';
    tile.fillRect(0, size - 5, size, 5);
  });
}

function controlTiles(ctx: CanvasRenderingContext2D, size: number) {
  return pattern(ctx, size * 2, size * 2, tile => {
    tile.fillStyle = '#172328';
    tile.fillRect(0, 0, size * 2, size * 2);
    ['#2b393e', '#2f3d41', '#303c40', '#28373b'].forEach((color, index) => {
      const x = (index % 2) * size;
      const y = Math.floor(index / 2) * size;
      tile.fillStyle = color;
      tile.fillRect(x + 1, y + 1, size - 1, size - 1);
      tile.fillStyle = '#455459';
      tile.fillRect(x + 1, y + 1, size - 1, 1);
    });
  });
}

function drawRug(ctx: CanvasRenderingContext2D, rug: Footprint, weave: CanvasPattern, size: number) {
  const [x, y, width, depth] = [rug.x, rug.y, rug.ancho, rug.fondo].map(value => value * size);
  ctx.beginPath();
  ctx.roundRect(x, y, width, depth, 15);
  ctx.fillStyle = weave;
  ctx.fill();
  ctx.fillStyle = '#a8165055';
  ctx.fill();
  ctx.strokeStyle = '#271c26';
  ctx.lineWidth = 6;
  ctx.stroke();
  ctx.strokeStyle = '#ffb874';
  ctx.lineWidth = 2;
  ctx.stroke();
  ctx.beginPath();
  ctx.roundRect(x + 7, y + 7, width - 14, depth - 14, 9);
  ctx.strokeStyle = '#db679b';
  ctx.lineWidth = 1;
  ctx.stroke();
}

function drawEntrance(ctx: CanvasRenderingContext2D, entrance: Entrance, size: number) {
  const cells = entrance.celdas;
  if (!cells?.length) return;
  const left = Math.min(...cells.map(cell => cell.x)) * size;
  const right = (Math.max(...cells.map(cell => cell.x)) + 1) * size;
  const end = (Math.max(...cells.map(cell => cell.y)) + 1) * size;
  const width = right - left;
  ctx.fillStyle = stone(ctx, size);
  ctx.fillRect(left, 0, width, end);

  const shade = ctx.createLinearGradient(left, 0, right, 0);
  shade.addColorStop(0, '#30231dbb');
  shade.addColorStop(0.13, '#39261e30');
  shade.addColorStop(0.5, '#39261e00');
  shade.addColorStop(0.87, '#39261e30');
  shade.addColorStop(1, '#30231dbb');
  ctx.fillStyle = shade;
  ctx.fillRect(left, 0, width, end);
  ctx.strokeStyle = '#73553e';
  ctx.lineWidth = 3;
  ctx.strokeRect(left + 5, -4, width - 10, end + 2);

  // The wall caps continue the north wall down both sides of the passage.
  const wallTop = size * 0.75;
  for (const [x, innerEdge] of [[left - size, left - 3], [right, right + 1]]) {
    ctx.fillStyle = '#211c24';
    ctx.fillRect(x, wallTop, size, end - wallTop);
    ctx.fillStyle = '#423138';
    ctx.fillRect(x + 4, wallTop, size - 8, end - wallTop - 8);
    ctx.fillStyle = '#272128';
    ctx.fillRect(x + 8, wallTop, size - 16, end - wallTop - 12);
    ctx.fillStyle = '#a17a52';
    ctx.fillRect(innerEdge, wallTop, 2, end - wallTop - 6);
    for (let y = size * 2; y < end - size / 2; y += size * 1.5) {
      ctx.fillStyle = '#322630';
      ctx.fillRect(x + 4, y, size - 8, 2);
      ctx.fillStyle = '#584044';
      ctx.fillRect(x + 4, y + 2, size - 8, 1);
    }
    ctx.fillStyle = '#715141';
    ctx.fillRect(x + 2, end - 7, size - 4, 2);
  }

  const centerX = left + width / 2;
  const centerY = end - size * 1.4;
  ctx.fillStyle = '#7e1942';
  ctx.fillRect(centerX - 40, 0, 80, end);
  ctx.strokeStyle = '#ffbd71';
  ctx.lineWidth = 2;
  ctx.strokeRect(centerX - 36, -4, 72, end - 3);
  ctx.strokeStyle = '#d34862';
  ctx.strokeRect(centerX - 31, -2, 62, end - 10);
  ctx.save();
  ctx.translate(centerX, centerY);
  for (let side = 0; side < 4; side++) {
    ctx.fillStyle = '#ffdf91';
    ctx.fillRect(-2, -24, 4, 24);
    ctx.fillRect(-5, -12, 10, 12);
    ctx.fillRect(-8, -8, 16, 8);
    ctx.fillStyle = '#f7796d';
    ctx.fillRect(12, -14, 3, 3);
    ctx.rotate(Math.PI / 2);
  }
  ctx.restore();
}

function drawBarFloor(ctx: CanvasRenderingContext2D, plan: FloorPlan, wood: CanvasPattern, size: number) {
  const bar = plan.props.filter(prop => prop.imagen === 'bar' || prop.imagen === 'retorno-bar');
  if (!bar.length) return;
  const left = (Math.min(...bar.map(prop => prop.x)) - 1) * size;
  const top = (Math.min(...bar.map(prop => prop.y)) - 1) * size;
  const right = (Math.max(...bar.map(prop => prop.x + prop.ancho)) + 1) * size;
  const bottom = (Math.max(...bar.map(prop => prop.y + prop.fondo)) + 2) * size;
  const mat = new Path2D();
  const corner = 14;
  mat.moveTo(left + corner, top);
  mat.lineTo(right - corner, top);
  mat.lineTo(right, top + corner);
  mat.lineTo(right, bottom - corner);
  mat.lineTo(right - corner, bottom);
  mat.lineTo(left + corner, bottom);
  mat.lineTo(left, bottom - corner);
  mat.lineTo(left, top + corner);
  mat.closePath();
  ctx.fillStyle = wood;
  ctx.fill(mat);
  ctx.fillStyle = '#271f2885';
  ctx.fill(mat);
  ctx.strokeStyle = '#2b2029';
  ctx.lineWidth = 9;
  ctx.stroke(mat);
  ctx.strokeStyle = '#937252';
  ctx.lineWidth = 2;
  ctx.stroke(mat);
}

export function addCasinoFloor(mv: Miniverse, plan: FloorPlan, size: number) {
  const grid = plan.floor;
  const floor = makeCanvas(grid[0].length * size, grid.length * size);
  const ctx = floor.getContext('2d')!;
  const wood = walnut(ctx);
  const loungeCarpet = carpet(ctx, true);
  const materials = new Map([
    ['moqueta', carpet(ctx, false)], ['vestibulo', loungeCarpet],
    ['pasillo', wood], ['pared', wall(ctx, size)],
    ['madera-descanso', wood], ['baldosa-control', controlTiles(ctx, size)],
  ]);
  const zones = new Map([...materials.keys()].map(name => [name, new Path2D()]));
  const trim = new Path2D();
  grid.forEach((row, y) => row.forEach((key, x) => {
    const left = x * size;
    const top = y * size;
    zones.get(key)?.rect(left, top, size, size);
    if (key !== 'pasillo') return;
    if (grid[y - 1]?.[x] !== key) { trim.moveTo(left, top + 2); trim.lineTo(left + size, top + 2); }
    if (grid[y + 1]?.[x] !== key) { trim.moveTo(left, top + size - 2); trim.lineTo(left + size, top + size - 2); }
    if (row[x - 1] !== key) { trim.moveTo(left + 2, top); trim.lineTo(left + 2, top + size); }
    if (row[x + 1] !== key) { trim.moveTo(left + size - 2, top); trim.lineTo(left + size - 2, top + size); }
  }));
  for (const [key, material] of materials) {
    ctx.fillStyle = material;
    ctx.fill(zones.get(key)!);
  }
  ctx.strokeStyle = '#181028';
  ctx.lineWidth = 9;
  ctx.stroke(trim);
  ctx.shadowColor = '#ff4484';
  ctx.shadowBlur = 10;
  ctx.strokeStyle = '#fcb068';
  ctx.lineWidth = 2;
  ctx.stroke(trim);
  ctx.shadowBlur = 0;
  drawEntrance(ctx, plan.destinos.entrada, size);
  drawBarFloor(ctx, plan, wood, size);
  for (const rug of plan.alfombras ?? []) drawRug(ctx, rug, loungeCarpet, size);

  for (const { x, y, radio } of plan.luces) {
    const centerX = x * size;
    const centerY = y * size;
    const radius = radio * size;
    const pool = ctx.createRadialGradient(centerX, centerY, 0, centerX, centerY, radius);
    const light = radio >= 5.4 ? '49, 175, 255' : radio < 4 ? '255, 108, 141' : '255, 181, 91';
    pool.addColorStop(0, `rgba(${light}, .32)`);
    pool.addColorStop(0.55, `rgba(${light}, .12)`);
    pool.addColorStop(1, `rgba(${light}, 0)`);
    ctx.fillStyle = pool;
    ctx.fillRect(centerX - radius, centerY - radius, radius * 2, radius * 2);
  }
  // Show the actual A* grid on the floor, underneath furniture and characters.
  const navigationLines = new Path2D();
  plan.walkable.forEach((row, y) => row.forEach((walkable, x) => {
    if (!walkable) return;
    const left = x * size + 0.5;
    const top = y * size + 0.5;
    const right = left + size;
    const bottom = top + size;
    navigationLines.moveTo(left, bottom);
    navigationLines.lineTo(left, top);
    navigationLines.lineTo(right, top);
    if (!row[x + 1]) {
      navigationLines.moveTo(right, top);
      navigationLines.lineTo(right, bottom);
    }
    if (!plan.walkable[y + 1]?.[x]) {
      navigationLines.moveTo(left, bottom);
      navigationLines.lineTo(right, bottom);
    }
  }));
  ctx.lineWidth = 1;
  ctx.strokeStyle = 'rgba(230, 238, 255, .055)';
  ctx.stroke(navigationLines);
  mv.addLayer({ order: 1, render: context => context.drawImage(floor, 0, 0) });
}

// Bake the neon spill once for each shape. Only open installations light the floor.
export function makeFloorLight(machine: boolean) {
  const width = 308, height = 210, margin = 56;
  const sprite = makeCanvas(width + margin * 2, height + margin * 2);
  const ctx = sprite.getContext('2d')!;
  const color = machine ? '#1eead9' : '#ff588f';
  ctx.shadowColor = color;
  ctx.shadowBlur = 32;
  ctx.lineWidth = 6;
  ctx.strokeStyle = color;
  ctx.beginPath();
  ctx.roundRect(margin, margin, width, height, machine ? 19 : height / 2);
  ctx.stroke();
  ctx.shadowBlur = 10;
  ctx.lineWidth = 2;
  ctx.strokeStyle = machine ? '#a3fff7' : '#ffc688';
  ctx.stroke();
  return (left: number, top: number, w: number, h: number) => ({
    glow: sprite,
    x: left - margin * w / width, y: top - margin * h / height,
    width: sprite.width * w / width, height: sprite.height * h / height,
  });
}

export function makeCasinoCounter(width: number, height: number, side: boolean) {
  const canvas = makeCanvas(Math.round(width * 2), Math.round(height * 2));
  const ctx = canvas.getContext('2d')!;
  ctx.scale(2, 2);
  const counterHeight = side ? height - 7 : height * 0.52;
  const panelHeight = height - counterHeight;
  ctx.fillStyle = '#15121866';
  ctx.fillRect(2, 6, width - 2, height - 6);
  const face = ctx.createLinearGradient(0, counterHeight, 0, height);
  face.addColorStop(0, '#533a35');
  face.addColorStop(1, '#2b1d23');
  ctx.fillStyle = face;
  ctx.fillRect(1, 3, width - 2, height - 5);
  const stone = ctx.createLinearGradient(0, 0, side ? width : 0, side ? 0 : counterHeight);
  stone.addColorStop(0, '#2e4744');
  stone.addColorStop(0.45, '#3e5a53');
  stone.addColorStop(1, '#253b38');
  ctx.fillStyle = stone;
  ctx.fillRect(0, 0, width, counterHeight + 1);
  ctx.fillStyle = '#a6926577';
  ctx.fillRect(0, 1, width, 1);
  ctx.strokeStyle = '#98aaa07a';
  for (let vein = 0; vein < (side ? height : width) - 12; vein += 31) {
    const x = side ? 5 + vein % 11 : 4 + vein;
    const y = side ? vein + 8 : counterHeight * (0.25 + vein % 3 / 5);
    ctx.beginPath();
    ctx.moveTo(x, y + 5);
    ctx.lineTo(x + 7, y + 3);
    ctx.lineTo(x + 11, y - 2);
    ctx.lineTo(x + 16, y - 4);
    ctx.stroke();
  }
  ctx.fillStyle = '#bc9b6b';
  ctx.fillRect(0, counterHeight, width, 2);
  ctx.fillStyle = '#2a1c24';
  ctx.fillRect(0, counterHeight + 2, width, 2);
  if (!side) {
    const panels = Math.max(1, Math.round(width / 38));
    const section = width / panels;
    for (let index = 0; index < panels; index++) {
      const x = index * section + 3;
      const y = counterHeight + 6;
      ctx.strokeStyle = '#b4895d70';
      ctx.strokeRect(x, y, section - 6, panelHeight - 12);
      ctx.fillStyle = '#bb946e36';
      ctx.fillRect(x + 2, y + 2, section - 10, 1);
    }
  }
  ctx.fillStyle = '#92704d';
  ctx.fillRect(2, height - 5, width - 4, 2);
  return canvas;
}
