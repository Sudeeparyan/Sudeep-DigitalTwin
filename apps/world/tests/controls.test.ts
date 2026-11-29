import { describe, expect, it } from "vitest";
import { JOYSTICK_RADIUS, joystickVector, PointerRouter } from "../src/domain/controls";

describe("joystick", () => {
  it("has a dead zone", () => {
    expect(joystickVector(3, -3)).toEqual({ x: 0, y: 0 });
  });
  it("maps up to forward and clamps to length 1", () => {
    const v = joystickVector(0, -300);
    expect(v.y).toBeCloseTo(1);
    expect(v.x).toBe(0);
    const d = joystickVector(500, 500);
    expect(Math.hypot(d.x, d.y)).toBeCloseTo(1);
  });
  it("grows smoothly from the edge of the dead zone", () => {
    const small = joystickVector(JOYSTICK_RADIUS * 0.2, 0);
    expect(small.x).toBeGreaterThan(0);
    expect(small.x).toBeLessThan(0.15);
  });
});

describe("two thumbs at once", () => {
  const WIDTH = 390;

  it("keeps move and look on separate pointers", () => {
    const r = new PointerRouter();
    r.down(1, "touch", 60, 700, WIDTH); // left thumb
    r.down(2, "touch", 300, 600, WIDTH); // right thumb
    const m = r.move(1, 60, 640);
    expect(m.move!.y).toBeCloseTo(1);
    expect(m.look).toBeUndefined();
    const l = r.move(2, 320, 590);
    expect(l.look).toEqual({ x: 20, y: -10 });
    expect(l.move).toBeUndefined();
    // lifting the right thumb leaves the joystick working
    expect(r.up(2)).toEqual({});
    expect(r.move(1, 120, 700).move!.x).toBeGreaterThan(0.9);
    expect(r.up(1)).toEqual({ move: { x: 0, y: 0 } });
    expect(r.stick).toBeNull();
  });

  it("ignores a second finger on the joystick side", () => {
    const r = new PointerRouter();
    r.down(1, "touch", 60, 700, WIDTH);
    r.down(3, "touch", 80, 500, WIDTH);
    expect(r.move(3, 80, 300)).toEqual({});
  });

  it("uses the mouse for the camera on either side", () => {
    const r = new PointerRouter();
    r.down(7, "mouse", 20, 20, WIDTH);
    expect(r.move(7, 30, 20).look).toEqual({ x: 10, y: 0 });
  });

  it("clamps the drawn knob to the joystick radius", () => {
    const r = new PointerRouter();
    r.down(1, "touch", 100, 700, 1000);
    r.move(1, 400, 700);
    expect(r.stick!.knob).toEqual({ x: 100 + JOYSTICK_RADIUS, y: 700 });
  });
});
