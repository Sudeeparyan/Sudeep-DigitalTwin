// Deterministic character movement on the Nexus plaza (fixed step 1/60 s). Ported and reduced from the
// owner's AI_World (apps/world/src/world/physics.ts): same speeds and camera-relative steering. Gliding,
// lifts and the temple-run mode come with SDT-MOB-*.
import { CORE, DESK_PADS, PLAZA_RADIUS, SPAWN, type Circle } from "./layout";

export const STEP = 1 / 60;
export const WALK_SPEED = 1.8;
export const RUN_SPEED = 5.2;
export const SPRINT_SPEED = 8.6;
export const GRAVITY = 24;
export const JUMP_SPEED = 8.5;
export const PLAYER_RADIUS = 0.45;

export interface Body {
  x: number; y: number; z: number; vy: number;
  /** Radians; 0 faces +z. */
  heading: number;
  grounded: boolean;
  speed: number;
}

export interface MoveIntent {
  /** -1..1, away from the camera is positive. */
  forward: number;
  /** -1..1, to the camera's right is positive. */
  right: number;
  run: boolean;
  walk: boolean;
  /** True for the one step in which jump was pressed. */
  jump: boolean;
  camYaw: number;
}

export const NO_INTENT: Readonly<MoveIntent> = { forward: 0, right: 0, run: false, walk: false, jump: false, camYaw: 0 };

export const COLLIDERS: readonly Circle[] = [CORE, ...DESK_PADS];

export function spawnBody(): Body {
  return { x: SPAWN.x, y: 0, z: SPAWN.z, vy: 0, heading: SPAWN.heading, grounded: true, speed: 0 };
}

export function stepBody(b: Body, intent: Readonly<MoveIntent>, dt = STEP): void {
  let f = intent.forward;
  let r = intent.right;
  const len = Math.hypot(f, r);
  if (len > 1) { f /= len; r /= len; }
  const moving = len > 0.05;
  const target = moving ? (intent.run ? SPRINT_SPEED : intent.walk ? WALK_SPEED : RUN_SPEED) * Math.min(1, len) : 0;
  b.speed += (target - b.speed) * Math.min(1, dt * (b.grounded ? 10 : 4));

  if (moving) {
    // Camera-relative: forward is away from the camera, which sits at +camYaw behind the player.
    const sin = Math.sin(intent.camYaw), cos = Math.cos(intent.camYaw);
    const dx = -sin * f + cos * r;
    const dz = -cos * f - sin * r;
    let diff = Math.atan2(dx, dz) - b.heading;
    diff = Math.atan2(Math.sin(diff), Math.cos(diff));
    b.heading += diff * Math.min(1, dt * 12);
  }

  let nx = b.x + Math.sin(b.heading) * b.speed * dt;
  let nz = b.z + Math.cos(b.heading) * b.speed * dt;

  // Round obstacles push the body out (you can pass over one by jumping above its top).
  for (const c of COLLIDERS) {
    if (b.y >= c.top) continue;
    const dx = nx - c.x, dz = nz - c.z;
    const d = Math.hypot(dx, dz);
    const reach = c.r + PLAYER_RADIUS;
    if (d < reach) {
      const ux = d > 1e-6 ? dx / d : 0, uz = d > 1e-6 ? dz / d : 1;
      nx = c.x + ux * reach;
      nz = c.z + uz * reach;
    }
  }
  // The plaza edge: nobody falls off the Nexus.
  const edge = PLAZA_RADIUS - PLAYER_RADIUS;
  const dc = Math.hypot(nx, nz);
  if (dc > edge) { nx *= edge / dc; nz *= edge / dc; }
  b.x = nx;
  b.z = nz;

  if (intent.jump && b.grounded) {
    b.vy = JUMP_SPEED;
    b.grounded = false;
  }
  b.vy -= GRAVITY * dt;
  b.y += b.vy * dt;
  if (b.y <= 0) {
    b.y = 0;
    b.vy = 0;
    b.grounded = true;
  }
}

export type BodyClip = "Idle" | "Walking" | "Running" | "Sprinting" | "Jump";

export function clipForBody(b: Body): BodyClip {
  if (!b.grounded) return "Jump";
  if (b.speed > 6.9) return "Sprinting";
  if (b.speed > 3.0) return "Running";
  if (b.speed > 0.35) return "Walking";
  return "Idle";
}
