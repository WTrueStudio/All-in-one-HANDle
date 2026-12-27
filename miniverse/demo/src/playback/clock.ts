import timing from '../casinoTiming.json';
import type { Schedule } from './schedule';

export class DayClock {
  elapsed = 0;
  playing = true;
  speed = 1;

  constructor(readonly schedule: Schedule) {}

  get finished() {
    return this.elapsed === this.schedule.duration;
  }

  get frameIndex() {
    // Between shifts, keep the previous one on screen until the next starts.
    const { frames } = this.schedule;
    for (let index = frames.length - 1; index > 0; index--) {
      if (frames[index].start <= this.elapsed) return index;
    }
    return 0;
  }

  toggle() {
    if (this.finished) this.elapsed = 0;
    this.playing = !this.playing;
  }

  seek(minute: number) {
    this.elapsed = Math.max(0, Math.min(minute, this.schedule.duration));
    this.playing = false;
  }

  advance(seconds: number) {
    if (!this.playing || seconds <= 0) return false;
    const next = this.elapsed + seconds * timing.minutesPerSecond * this.speed;
    this.elapsed = Math.min(next, this.schedule.duration);
    if (this.finished) this.playing = false;
    return true;
  }
}
