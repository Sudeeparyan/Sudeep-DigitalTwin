import { describe, expect, it } from "vitest";
import { CORE, DESK_PADS, PLAZA_RADIUS } from "../src/domain/layout";
import { clipForBody, NO_INTENT, PLAYER_RADIUS, RUN_SPEED, spawnBody, STEP, stepBody, type Body, type MoveIntent } from "../src/domain/physics";

function run(body: Body, intent: Partial<MoveIntent>, seconds: number) {
  const full = { ...NO_INTENT, ...intent };
  for (let t = 0; t < seconds; t += STEP) stepBody(body, full);
}

describe("movement", () => {
  it("walks forward away from the camera (north from spawn)", () => {
    const b = spawnBody();
    run(b, { forward: 1 }, 0.5);
    expect(b.z).toBeLessThan(11);
    expect(Math.abs(b.x)).toBeLessThan(0.01);
    expect(clipForBody(b)).toBe("Running");
  });

  it("steers relative to the camera yaw", () => {
    const b = spawnBody();
    run(b, { forward: 1, camYaw: Math.PI / 2 }, 0.5); // camera east of the player: forward is west
    expect(b.x).toBeLessThan(-1);
  });

  it("does not move faster diagonally", () => {
    const b = spawnBody();
    run(b, { forward: 1, right: 1 }, 1);
    expect(b.speed).toBeLessThanOrEqual(RUN_SPEED + 1e-6);
  });

  it("cannot walk into the core", () => {
    const b = spawnBody();
    run(b, { forward: 1, run: true }, 4);
    expect(Math.hypot(b.x - CORE.x, b.z - CORE.z)).toBeGreaterThanOrEqual(CORE.r + PLAYER_RADIUS - 1e-6);
  });

  it("cannot walk off the plaza", () => {
    const b = spawnBody();
    run(b, { forward: -1, run: true }, 8);
    expect(Math.hypot(b.x, b.z)).toBeLessThanOrEqual(PLAZA_RADIUS - PLAYER_RADIUS + 1e-6);
    expect(b.y).toBe(0);
  });

  it("jumps and lands", () => {
    const b = spawnBody();
    stepBody(b, { ...NO_INTENT, jump: true });
    expect(b.grounded).toBe(false);
    expect(clipForBody(b)).toBe("Jump");
    let top = 0;
    for (let i = 0; i < 120; i++) { stepBody(b, NO_INTENT); top = Math.max(top, b.y); }
    expect(top).toBeGreaterThan(1.2);
    expect(b.grounded).toBe(true);
    expect(b.y).toBe(0);
  });

  it("can jump over a desk pad's collider but not walk through it", () => {
    const pad = DESK_PADS[0];
    const walking = { ...spawnBody(), x: pad.x, z: pad.z + 3, heading: Math.PI };
    run(walking, { forward: 1 }, 1);
    expect(Math.hypot(walking.x - pad.x, walking.z - pad.z)).toBeGreaterThanOrEqual(pad.r + PLAYER_RADIUS - 1e-6);
    const high = { ...spawnBody(), x: pad.x, z: pad.z + 0.01, y: pad.top + 0.5, grounded: false };
    stepBody(high, NO_INTENT);
    expect(Math.hypot(high.x - pad.x, high.z - pad.z)).toBeLessThan(0.5);
  });

  it("is deterministic", () => {
    const a = spawnBody(), b = spawnBody();
    run(a, { forward: 1, right: 0.4 }, 2);
    run(b, { forward: 1, right: 0.4 }, 2);
    expect(a).toEqual(b);
  });
});
