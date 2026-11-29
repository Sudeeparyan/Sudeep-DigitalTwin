// Pure touch-control logic (docs/plans/03 §2): a floating left-thumb joystick and right-side camera drag,
// each bound to its own pointerId, so two thumbs never steal each other's input. (AI_World used one shared
// drag flag; this replaces it.) The full PUBG-style layout comes with SDT-MOB-001.

export const JOYSTICK_RADIUS = 60;
export const DEAD_ZONE = 0.12;
/** Touches starting left of this fraction of the width drive the joystick. */
export const MOVE_ZONE = 0.45;

export interface Vec { x: number; y: number }

/** Screen drag (pixels, y down) to a move vector: x right, y forward; length 0..1 with a dead zone. */
export function joystickVector(dx: number, dy: number, radius = JOYSTICK_RADIUS, deadZone = DEAD_ZONE): Vec {
  const len = Math.hypot(dx, dy) / radius;
  if (len < deadZone) return { x: 0, y: 0 };
  const scale = Math.min(1, (len - deadZone) / (1 - deadZone)) / (len * radius);
  const x = dx * scale, y = -dy * scale;
  return { x: x || 0, y: y || 0 };
}

export type PointerKind = "touch" | "mouse" | "pen";

export interface RouterEvent {
  /** Set when the move vector changed. */
  move?: Vec;
  /** Camera drag in pixels. */
  look?: Vec;
}

export class PointerRouter {
  private movePointer: number | null = null;
  private origin: Vec = { x: 0, y: 0 };
  private knob: Vec = { x: 0, y: 0 };
  private lookPointer: number | null = null;
  private last: Vec = { x: 0, y: 0 };

  down(id: number, kind: PointerKind, x: number, y: number, width: number): RouterEvent {
    if (kind !== "mouse" && x < width * MOVE_ZONE) {
      if (this.movePointer !== null) return {};
      this.movePointer = id;
      this.origin = { x, y };
      this.knob = { x, y };
      return { move: { x: 0, y: 0 } };
    }
    if (this.lookPointer === null) {
      this.lookPointer = id;
      this.last = { x, y };
    }
    return {};
  }

  move(id: number, x: number, y: number): RouterEvent {
    if (id === this.movePointer) {
      const dx = x - this.origin.x, dy = y - this.origin.y;
      const d = Math.hypot(dx, dy);
      const k = d > JOYSTICK_RADIUS ? JOYSTICK_RADIUS / d : 1;
      this.knob = { x: this.origin.x + dx * k, y: this.origin.y + dy * k };
      return { move: joystickVector(dx, dy) };
    }
    if (id === this.lookPointer) {
      const look = { x: x - this.last.x, y: y - this.last.y };
      this.last = { x, y };
      return { look };
    }
    return {};
  }

  up(id: number): RouterEvent {
    if (id === this.movePointer) {
      this.movePointer = null;
      return { move: { x: 0, y: 0 } };
    }
    if (id === this.lookPointer) this.lookPointer = null;
    return {};
  }

  reset(): void {
    this.movePointer = null;
    this.lookPointer = null;
  }

  /** For drawing the floating joystick: where it started and where the thumb is (clamped). */
  get stick(): { origin: Vec; knob: Vec } | null {
    return this.movePointer === null ? null : { origin: this.origin, knob: this.knob };
  }
}
