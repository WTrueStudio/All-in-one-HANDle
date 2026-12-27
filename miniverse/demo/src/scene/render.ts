import type { Renderer } from '../engine/Renderer';
import type { SpriteSheet } from '../engine/SpriteSheet';
import type { Staff } from '../people/staff';
import type { Citizen } from '../engine/Citizen';
import { CHARACTER_SCALE } from '../people/characters';
import { SEATED_HIP_Y, seatView, type SeatView } from '../people/seats';
import type { Walker } from '../people/walking';
import timing from '../casinoTiming.json';
import { drawActiveMachine, drawActiveRoulette, drawInstallationState } from './effects';
import { hasDealer, type Furniture, type Layout } from './layout';
import type { CasinoWorld, Point } from './world';

type SeatedVisitor = Point & { sheet: SpriteSheet; view: SeatView; frameOffset: number };

function drawPlaque(ctx: CanvasRenderingContext2D, x: number, y: number, text: string) {
  const height = 23;
  ctx.font = '17px Silkscreen, monospace';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  const width = Math.ceil(ctx.measureText(text).width) + 18;
  const left = Math.round(x - width / 2);
  const top = Math.round(y - height / 2);
  ctx.fillStyle = '#1c1036';
  ctx.fillRect(left, top, width, height);
  ctx.strokeStyle = '#ff639a';
  ctx.lineWidth = 1;
  ctx.strokeRect(left + 0.5, top + 0.5, width - 1, height - 1);
  ctx.fillStyle = '#ffe2a6';
  ctx.fillText(text, x, y);
  ctx.fillStyle = '#ff74a4';
  ctx.fillRect(left - 3, top + 8, 6, 6);
  ctx.fillRect(left + width - 3, top + 8, 6, 6);
}

function groupDealers(staff: Staff) {
  const dealersByTable = new Map<string, Citizen[]>();
  for (const citizen of staff.values()) {
    if (!citizen.visible || !citizen.dealerTable) continue;
    const dealers = dealersByTable.get(citizen.dealerTable) ?? [];
    dealers.push(citizen);
    dealersByTable.set(citizen.dealerTable, dealers);
  }
  return dealersByTable;
}

export function addCasinoScene(renderer: Renderer, world: CasinoWorld, layout: Layout, staff: Staff) {
  const { furniture, cabinetBySeat, cardTables, installations } = layout;
  const labels = document.querySelector<HTMLInputElement>('#show-labels')!;
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  labels.addEventListener('change', () => renderer.requestRender());
  motion.addEventListener('change', () => renderer.requestRender());
  document.fonts.addEventListener('loadingdone', () => renderer.requestRender());
  const seatedVisitors = new Map<Furniture, SeatedVisitor>();
  const occupiedInstallations = new Map<string, number>();
  const activeMachines = new Map<Furniture, number>();
  const cardDeals = new Map<string, number>();
  const scene = {
    opened: new Set<string>(),
    staffed: new Map<string, number>(),
    walkers: [] as Walker[],
    seconds: 0,
    seatPreview: false,
    raisedPlaque: '',
    clearSeats,
    sit,
  };

  function clearSeats() {
    seatedVisitors.clear();
    activeMachines.clear();
    occupiedInstallations.clear();
    cardDeals.clear();
  }

  function sit(seat: Furniture, sheet: SpriteSheet, index: number, since = scene.seconds) {
    const view = seatView(seat.imagen);
    if (!view) return;
    const [cushionX, cushionY] = view.cushion ?? [0.5, 0.33];
    seatedVisitors.set(seat, {
      view,
      sheet,
      x: seat.left + seat.px * cushionX - sheet.renderWidth / 2,
      y: seat.bottom - seat.height * (1 - cushionY) - SEATED_HIP_Y * CHARACTER_SCALE,
      frameOffset: index * 5,
    });
    if (seat.instalacion) {
      occupiedInstallations.set(seat.instalacion, (occupiedInstallations.get(seat.instalacion) ?? 0) + 1);
      if (cardTables.has(seat.instalacion)) {
        const firstDeal = cardDeals.get(seat.instalacion) ?? since;
        cardDeals.set(seat.instalacion, Math.min(firstDeal, since));
      }
    }
    const cabinet = cabinetBySeat.get(seat);
    if (cabinet) activeMachines.set(cabinet, since);
  }

  function drawSeatedVisitor(visitor: SeatedVisitor) {
    const { x, y, view, frameOffset, sheet } = visitor;
    sheet.draw(renderer, view.animation, scene.seconds, x, y, frameOffset);
  }

  function drawFurniture(ctx: CanvasRenderingContext2D, prop: Furniture) {
    const { sprite, closed, cardGame, left, bottom, height, px, instalacion } = prop;
    const { opened, staffed, seconds } = scene;
    let dealElapsed: number | undefined;
    let image = sprite;
    if (instalacion && !opened.has(instalacion)) {
      image = closed ?? sprite;
    } else if (instalacion && cardGame) {
      const started = cardDeals.get(instalacion);
      if (started === undefined) dealElapsed = staffed.get(instalacion);
      else dealElapsed = seconds - started;
      if (dealElapsed !== undefined) image = cardGame.felt ?? sprite;
    }

    ctx.drawImage(image, left, bottom - height, px, height);
    const machineStarted = activeMachines.get(prop);
    if (machineStarted !== undefined) drawActiveMachine(ctx, prop, seconds - machineStarted, motion.matches);
    if (cardGame && dealElapsed !== undefined) {
      cardGame.drawDeal(ctx, prop, dealElapsed, motion.matches);
    } else if (prop.imagen === 'ruleta' && instalacion && occupiedInstallations.has(instalacion)) {
      drawActiveRoulette(ctx, prop, seconds, motion.matches);
    }
  }

  renderer.addLayer({
    order: 5,
    render(ctx, delta) {
      if (scene.seatPreview) scene.seconds += delta;
      const { walkers, opened, staffed } = scene;
      let walkerIndex = 0;
      function drawWalkersBefore(bottom: number) {
        while (walkerIndex < walkers.length && walkers[walkerIndex].y <= bottom) {
          const { sheet, animation, seconds, x, y } = walkers[walkerIndex++];
          const left = x - sheet.renderWidth / 2;
          const top = y - sheet.renderHeight;
          sheet.draw(renderer, animation, seconds, left, top);
        }
      }
      const dealersByTable = groupDealers(staff);
      for (const { id, light } of installations) {
        if (!opened.has(id) || !renderer.isVisible(light.x, light.y, light.width, light.height)) continue;
        ctx.drawImage(light.glow, light.x, light.y, light.width, light.height);
      }

      for (const prop of furniture) {
        drawWalkersBefore(prop.bottom);
        const visitor = seatedVisitors.get(prop);
        if (scene.seatPreview && visitor?.view.layer === 'front') continue;
        const { left, bottom, height, px, instalacion } = prop;
        // A character can still be visible when the table or stool is outside the camera.
        if (instalacion && hasDealer(prop)) {
          const dealers = dealersByTable.get(instalacion);
          if (dealers) {
            for (const dealer of dealers) dealer.draw(renderer);
          }
        }
        if (visitor?.view.layer === 'front') drawSeatedVisitor(visitor);
        if (renderer.isVisible(left, bottom - height, px, height)) drawFurniture(ctx, prop);
        if (visitor?.view.layer === 'rear') drawSeatedVisitor(visitor);
      }

      drawWalkersBefore(Infinity);
      for (const sign of world.rotulos ?? []) {
        drawPlaque(ctx, sign.x * timing.tileSize, sign.y * timing.tileSize, sign.texto);
      }
      if (!labels.checked) return;
      for (const { id, x, y, machine } of installations) {
        let plaqueY = y;
        if (id === scene.raisedPlaque && seatedVisitors.size) plaqueY -= 38;
        if (!renderer.isVisible(x - 100, plaqueY - 16, 200, 32)) continue;
        drawInstallationState(ctx, x, plaqueY, renderer.camera.zoom, {
          id, machine,
          isOpen: opened.has(id),
          staffed: staffed.has(id),
          players: occupiedInstallations.get(id) ?? 0,
        });
      }
    },
  });

  renderer.addLayer({
    order: 13,
    render(ctx) {
      for (const [seat, visitor] of seatedVisitors) {
        if (visitor.view.layer === 'rear') continue;
        if (visitor.view.layer === 'front' && !scene.seatPreview) continue;
        drawSeatedVisitor(visitor);
        if (visitor.view.layer === 'front' && renderer.isVisible(seat.left, seat.bottom - seat.height, seat.px, seat.height)) {
          ctx.drawImage(seat.sprite, seat.left, seat.bottom - seat.height, seat.px, seat.height);
        }
      }
    },
  });
  return scene;
}

export type CasinoScene = ReturnType<typeof addCasinoScene>;
