import type { Renderer } from '../engine/Renderer';
import type { CasinoWorld, Destination, Footprint } from './world';

export function makeCanvas(width: number, height: number) {
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  return canvas;
}

function paintRect(ctx: CanvasRenderingContext2D, color: CanvasRenderingContext2D['fillStyle'],
  x: number, y: number, width: number, height: number) {
  ctx.fillStyle = color;
  ctx.fillRect(x, y, width, height);
}

function pattern(ctx: CanvasRenderingContext2D, width: number, height: number,
  paint: (tile: CanvasRenderingContext2D) => void) {
  const tile = makeCanvas(width, height);
  paint(tile.getContext('2d')!);
  return ctx.createPattern(tile, 'repeat')!;
}

function carpet(ctx: CanvasRenderingContext2D, lounge: boolean) {
  let colors = { base: '#192249', stripe: '#293765', star: '#4a628f', dot: '#45537f' };
  if (lounge) colors = { base: '#39204b', stripe: '#542c59', star: '#b76078', dot: '#844268' };
  return pattern(ctx, 64, 64, tile => {
    paintRect(tile, colors.base, 0, 0, 64, 64);
    tile.strokeStyle = colors.stripe;
    tile.lineWidth = 1.5;
    for (const [x, y] of [[16, 16], [48, 48]]) {
      // Four-pointed stars woven into the casino carpet.
      tile.beginPath();
      for (let i = 0; i < 8; i++) {
        let radius = 11;
        if (i % 2) radius = 3.5;
        tile.lineTo(x + Math.cos(i * Math.PI / 4) * radius, y + Math.sin(i * Math.PI / 4) * radius);
      }
      tile.closePath();
      tile.stroke();
      paintRect(tile, colors.star, x - 1, y - 1, 2, 2);
    }
    tile.fillStyle = colors.dot;
    tile.fillRect(47, 15, 2, 2);
    tile.fillRect(15, 47, 2, 2);
  });
}

function walnut(ctx: CanvasRenderingContext2D) {
  return pattern(ctx, 128, 48, tile => {
    const colors = ['#462338', '#552439', '#4a2336', '#4f2139'];
    for (const [row, color] of colors.entries()) {
      const y = row * 12;
      const seam = (row * 32 + 29) % 128;
      paintRect(tile, color, 0, y, 128, 12);
      tile.fillStyle = '#321b35';
      tile.fillRect(0, y, 128, 1);
      tile.fillRect(seam, y, 1, 12);
      paintRect(tile, '#702e45', 0, y + 1, 128, 1);
      tile.fillStyle = '#99556866';
      tile.fillRect(seam + 4, y + 8, 24, 1);
      tile.fillRect(6, y + 4, 17, 1);
    }
  });
}

function stone(ctx: CanvasRenderingContext2D, size: number) {
  return pattern(ctx, size * 2, size * 2, tile => {
    const colors = ['#bfaa8e', '#c8b699', '#cfbc9d', '#bfa98b'];
    for (const [index, color] of colors.entries()) {
      const x = (index % 2) * size;
      const y = Math.floor(index / 2) * size;
      paintRect(tile, '#8a7563', x, y, size, size);
      paintRect(tile, color, x + 1, y + 1, size - 1, size - 1);
      tile.strokeStyle = '#e9d8bd80';
      tile.beginPath();
      tile.moveTo(x + 3, y + size - 5);
      tile.lineTo(x + size * 0.57, y + size * 0.45);
      tile.lineTo(x + size - 3, y + 6 + index);
      tile.stroke();
    }
  });
}

function wall(ctx: CanvasRenderingContext2D, size: number) {
  return pattern(ctx, size, size, tile => {
    paintRect(tile, '#100e29', 0, 0, size, size);
    paintRect(tile, '#271945', 1, 5, size - 2, size - 13);
    paintRect(tile, '#50306c', 1, 5, size - 2, 2);
    paintRect(tile, '#f89188', 0, size - 8, size, 1);
    paintRect(tile, '#ff4e97', 1, 10, size - 2, 4);
    paintRect(tile, '#ffbfc7', 1, 11, size - 2, 1);
    paintRect(tile, '#17141c', 0, size - 5, size, 5);
  });
}

function controlTiles(ctx: CanvasRenderingContext2D, size: number) {
  return pattern(ctx, size * 2, size * 2, tile => {
    paintRect(tile, '#172328', 0, 0, size * 2, size * 2);
    const colors = ['#2b393e', '#2f3d41', '#303c40', '#28373b'];
    for (const [index, color] of colors.entries()) {
      const x = (index % 2) * size;
      const y = Math.floor(index / 2) * size;
      paintRect(tile, color, x + 1, y + 1, size - 1, size - 1);
      paintRect(tile, '#455459', x + 1, y + 1, size - 1, 1);
    }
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

function drawEntrance(ctx: CanvasRenderingContext2D, entrance: Destination, size: number) {
  const cells = entrance.celdas;
  if (!cells?.length) return;
  const left = Math.min(...cells.map(cell => cell.x)) * size;
  const right = (Math.max(...cells.map(cell => cell.x)) + 1) * size;
  const end = (Math.max(...cells.map(cell => cell.y)) + 1) * size;
  const width = right - left;
  paintRect(ctx, stone(ctx, size), left, 0, width, end);

  const shade = ctx.createLinearGradient(left, 0, right, 0);
  shade.addColorStop(0, '#30231dbb');
  shade.addColorStop(0.13, '#39261e30');
  shade.addColorStop(0.5, '#39261e00');
  shade.addColorStop(0.87, '#39261e30');
  shade.addColorStop(1, '#30231dbb');
  paintRect(ctx, shade, left, 0, width, end);
  ctx.strokeStyle = '#73553e';
  ctx.lineWidth = 3;
  ctx.strokeRect(left + 5, -4, width - 10, end + 2);

  // The wall caps continue the north wall down both sides of the passage.
  const wallTop = size * 0.75;
  for (const [x, innerEdge] of [[left - size, left - 3], [right, right + 1]]) {
    paintRect(ctx, '#211c24', x, wallTop, size, end - wallTop);
    paintRect(ctx, '#423138', x + 4, wallTop, size - 8, end - wallTop - 8);
    paintRect(ctx, '#272128', x + 8, wallTop, size - 16, end - wallTop - 12);
    paintRect(ctx, '#a17a52', innerEdge, wallTop, 2, end - wallTop - 6);
    for (let y = size * 2; y < end - size / 2; y += size * 1.5) {
      paintRect(ctx, '#322630', x + 4, y, size - 8, 2);
      paintRect(ctx, '#584044', x + 4, y + 2, size - 8, 1);
    }
    paintRect(ctx, '#715141', x + 2, end - 7, size - 4, 2);
  }

  const centerX = left + width / 2;
  const centerY = end - size * 1.4;
  paintRect(ctx, '#7e1942', centerX - 40, 0, 80, end);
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
    paintRect(ctx, '#f7796d', 12, -14, 3, 3);
    ctx.rotate(Math.PI / 2);
  }
  ctx.restore();
}

function drawBarFloor(ctx: CanvasRenderingContext2D, plan: CasinoWorld, wood: CanvasPattern, size: number) {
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

function drawNavigationGrid(ctx: CanvasRenderingContext2D, walkable: boolean[][], size: number) {
  const navigationLines = new Path2D();
  for (const [y, row] of walkable.entries()) {
    for (const [x, open] of row.entries()) {
      if (!open) continue;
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
      if (!walkable[y + 1]?.[x]) {
        navigationLines.moveTo(left, bottom);
        navigationLines.lineTo(right, bottom);
      }
    }
  }
  ctx.lineWidth = 1;
  ctx.strokeStyle = 'rgba(230, 238, 255, .055)';
  ctx.stroke(navigationLines);
}

export function addCasinoFloor(renderer: Renderer, plan: CasinoWorld, size: number) {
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
  const zones = new Map<string, Path2D>();
  for (const name of materials.keys()) zones.set(name, new Path2D());
  const trim = new Path2D();
  function border(x: number, y: number, endX: number, endY: number) {
    trim.moveTo(x, y);
    trim.lineTo(endX, endY);
  }
  for (const [y, row] of grid.entries()) {
    for (const [x, key] of row.entries()) {
      const left = x * size;
      const top = y * size;
      const bottom = top + size;
      const right = left + size;
      zones.get(key)?.rect(left, top, size, size);
      if (key !== 'pasillo') continue;
      if (grid[y - 1]?.[x] !== key) border(left, top + 2, right, top + 2);
      if (grid[y + 1]?.[x] !== key) border(left, bottom - 2, right, bottom - 2);
      if (row[x - 1] !== key) border(left + 2, top, left + 2, bottom);
      if (row[x + 1] !== key) border(right - 2, top, right - 2, bottom);
    }
  }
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
    let light = '255, 181, 91';
    if (radio >= 5.4) light = '49, 175, 255';
    else if (radio < 4) light = '255, 108, 141';
    pool.addColorStop(0, `rgba(${light}, .32)`);
    pool.addColorStop(0.55, `rgba(${light}, .12)`);
    pool.addColorStop(1, `rgba(${light}, 0)`);
    paintRect(ctx, pool, centerX - radius, centerY - radius, radius * 2, radius * 2);
  }
  drawNavigationGrid(ctx, plan.walkable, size);
  renderer.addLayer({ order: 1, render: context => context.drawImage(floor, 0, 0) });
}

// Bake the neon spill once for each shape. Only open installations light the floor.
export function makeFloorLight(machine: boolean) {
  const width = 308, height = 210, margin = 56;
  const sprite = makeCanvas(width + margin * 2, height + margin * 2);
  const ctx = sprite.getContext('2d')!;
  let outline = { color: '#ff588f', blur: 32, width: 6, radius: height / 2 };
  if (machine) outline = { color: '#6dbaae66', blur: 9, width: 2, radius: 19 };
  ctx.shadowColor = outline.color;
  ctx.shadowBlur = outline.blur;
  ctx.lineWidth = outline.width;
  ctx.strokeStyle = outline.color;
  ctx.beginPath();
  ctx.roundRect(margin, margin, width, height, outline.radius);
  ctx.stroke();
  if (!machine) {
    ctx.shadowBlur = 10;
    ctx.lineWidth = 2;
    ctx.strokeStyle = '#ffc688';
    ctx.stroke();
  }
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
  let counterHeight = height * 0.52;
  let length = width;
  if (side) {
    counterHeight = height - 7;
    length = height;
  }
  const panelHeight = height - counterHeight;
  paintRect(ctx, '#15121866', 2, 6, width - 2, height - 6);
  const face = ctx.createLinearGradient(0, counterHeight, 0, height);
  face.addColorStop(0, '#533a35');
  face.addColorStop(1, '#2b1d23');
  paintRect(ctx, face, 1, 3, width - 2, height - 5);
  let stone;
  if (side) stone = ctx.createLinearGradient(0, 0, width, 0);
  else stone = ctx.createLinearGradient(0, 0, 0, counterHeight);
  stone.addColorStop(0, '#2e4744');
  stone.addColorStop(0.45, '#3e5a53');
  stone.addColorStop(1, '#253b38');
  paintRect(ctx, stone, 0, 0, width, counterHeight + 1);
  paintRect(ctx, '#a6926577', 0, 1, width, 1);
  ctx.strokeStyle = '#98aaa07a';
  for (let vein = 0; vein < length - 12; vein += 31) {
    let x = 4 + vein;
    let y = counterHeight * (0.25 + vein % 3 / 5);
    if (side) {
      x = 5 + vein % 11;
      y = vein + 8;
    }
    ctx.beginPath();
    ctx.moveTo(x, y + 5);
    ctx.lineTo(x + 7, y + 3);
    ctx.lineTo(x + 11, y - 2);
    ctx.lineTo(x + 16, y - 4);
    ctx.stroke();
  }
  paintRect(ctx, '#bc9b6b', 0, counterHeight, width, 2);
  paintRect(ctx, '#2a1c24', 0, counterHeight + 2, width, 2);
  if (!side) {
    const panels = Math.max(1, Math.round(width / 38));
    const section = width / panels;
    for (let index = 0; index < panels; index++) {
      const x = index * section + 3;
      const y = counterHeight + 6;
      ctx.strokeStyle = '#b4895d70';
      ctx.strokeRect(x, y, section - 6, panelHeight - 12);
      paintRect(ctx, '#bb946e36', x + 2, y + 2, section - 10, 1);
    }
  }
  paintRect(ctx, '#92704d', 2, height - 5, width - 4, 2);
  return canvas;
}
