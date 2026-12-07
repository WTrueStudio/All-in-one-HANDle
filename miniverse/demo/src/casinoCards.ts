export function drawCard(ctx: CanvasRenderingContext2D, x: number, y: number, width: number, height: number,
  angle: number, face?: string, horizontalScale = 1) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(angle);
  if (horizontalScale !== 1) ctx.scale(horizontalScale, 1);
  ctx.fillStyle = '#16061299';
  ctx.fillRect(-width / 2 + 1, -height / 2 + 1.5, width, height);
  ctx.fillStyle = '#f6e5c7';
  ctx.fillRect(-width / 2, -height / 2, width, height);
  if (face) {
    ctx.fillStyle = /[♥♦]/.test(face) ? '#a31b30' : '#1f2430';
    ctx.font = `bold ${Math.max(3, height * 0.39)}px sans-serif`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(face, 0, 0.5, width - 0.5);
  } else {
    ctx.fillStyle = '#522137';
    ctx.fillRect(-width * 0.36, -height * 0.38, width * 0.72, height * 0.76);
    ctx.fillStyle = '#e0b371';
    ctx.fillRect(-width * 0.11, -height * 0.18, width * 0.22, height * 0.36);
  }
  ctx.restore();
}
