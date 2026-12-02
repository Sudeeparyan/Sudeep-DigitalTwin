import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import {
  CAMERA_PITCH_MAX,
  CAMERA_PITCH_MIN,
  MAX_LOOK_SENSITIVITY,
  MIN_LOOK_SENSITIVITY,
  MIN_TOUCH_TARGET_PX,
  MOBILE_DEAD_ZONE,
  MOBILE_JOYSTICK_RADIUS,
  MOBILE_MOVE_ZONE_RATIO,
  MobileControlsController,
  SPRINT_LOCK_THRESHOLD_RATIO,
  computeStickVector,
  computeThumbArcLayout,
  findOverlappingTargets,
  type SafeAreaInsets,
} from "../src/core/mobileControls.ts";
import { MobileTouchHud } from "../src/hud/MobileTouchHud.tsx";
import { analyzeFiles } from "../src/hud/theme/antiSlop.ts";

const TEST_DIR = path.dirname(fileURLToPath(import.meta.url));
const APP_DIR = path.resolve(TEST_DIR, "..");

describe("floating left thumbstick math", () => {
  it("respects the 0.12 dead-zone and returns exact zero inside it", () => {
    const inside = MOBILE_JOYSTICK_RADIUS * (MOBILE_DEAD_ZONE - 0.02);
    expect(computeStickVector(inside, 0)).toEqual({ x: 0, y: 0 });
    expect(computeStickVector(0, -inside)).toEqual({ x: 0, y: 0 });
  });

  it("applies a smooth quadratic sensitivity curve from dead-zone edge to full radius", () => {
    const halfLinearDist = MOBILE_JOYSTICK_RADIUS * (MOBILE_DEAD_ZONE + 0.5 * (1 - MOBILE_DEAD_ZONE));
    const mid = computeStickVector(0, -halfLinearDist);
    // Quadratic curve: t = 0.5 -> 0.5^2 = 0.25
    expect(mid.x).toBe(0);
    expect(mid.y).toBeCloseTo(0.25, 4);

    const full = computeStickVector(0, -MOBILE_JOYSTICK_RADIUS);
    expect(full.x).toBe(0);
    expect(full.y).toBeCloseTo(1, 5);

    // Beyond radius clamps magnitude to 1
    const over = computeStickVector(300, -300);
    expect(Math.hypot(over.x, over.y)).toBeCloseTo(1, 5);
    expect(over.x).toBeCloseTo(Math.SQRT1_2, 5);
    expect(over.y).toBeCloseTo(Math.SQRT1_2, 5);
  });
});

describe("simultaneous 3-touch PUBG/Free-Fire sequence (portrait 390x844 & landscape 844x390)", () => {
  const VIEWPORTS = [
    { name: "portrait 390x844", width: 390, height: 844 },
    { name: "landscape 844x390", width: 844, height: 390 },
  ] as const;

  for (const vp of VIEWPORTS) {
    it(`tracks left stick + right camera drag + Jump concurrently with zero interference at ${vp.name}`, () => {
      const haptics: number[] = [];
      const ctrl = new MobileControlsController({
        viewportWidth: vp.width,
        viewportHeight: vp.height,
        onHaptic: (ms) => haptics.push(ms),
      });

      const leftStartX = Math.round(vp.width * 0.2);
      const leftStartY = Math.round(vp.height * 0.72);
      const rightStartX = Math.round(vp.width * 0.68);
      const rightStartY = Math.round(vp.height * 0.45);

      // Touch 1 (pointerId=1): floating left stick down & drag forward-right
      ctrl.handlePointerDown({
        pointerId: 1,
        pointerType: "touch",
        clientX: leftStartX,
        clientY: leftStartY,
        viewportWidth: vp.width,
        viewportHeight: vp.height,
      });
      ctrl.handlePointerMove({
        pointerId: 1,
        pointerType: "touch",
        clientX: leftStartX + 30,
        clientY: leftStartY - 52,
      });

      // Touch 2 (pointerId=2): right-half camera drag concurrently
      ctrl.handlePointerDown({
        pointerId: 2,
        pointerType: "touch",
        clientX: rightStartX,
        clientY: rightStartY,
        viewportWidth: vp.width,
        viewportHeight: vp.height,
      });
      const lookEv = ctrl.handlePointerMove({
        pointerId: 2,
        pointerType: "touch",
        clientX: rightStartX + 44,
        clientY: rightStartY - 22,
      });
      expect(lookEv.lookChanged).toBe(true);
      expect(lookEv.lookDelta.yaw).toBeLessThan(0);
      expect(lookEv.lookDelta.pitch).toBeLessThan(0);

      // Touch 3 (pointerId=3): Jump button tap concurrently while moving AND turning camera
      const jumpEv = ctrl.pressAction("jump", 3, 12345);
      expect(jumpEv.actionTriggered).toBe("jump");
      expect(haptics).toContain(12);

      // Verify all 3 pointers are tracked simultaneously without clobbering
      const snap = ctrl.getSnapshot();
      expect(snap.activePointerCount).toBe(3);
      expect(snap.movePointerId).toBe(1);
      expect(snap.lookPointerId).toBe(2);
      expect(snap.actions.jump.pressed).toBe(true);
      expect(snap.actions.jump.pointerId).toBe(3);
      expect(snap.actions.jump.lastTriggeredAt).toBe(12345);
      expect(snap.actions.jump.triggerCount).toBe(1);
      expect(snap.move.y).toBeGreaterThan(0.5);
      expect(snap.move.x).toBeGreaterThan(0.2);

      // Stray 4th finger on left half & 5th finger on right half must NOT hijack active pointers
      ctrl.handlePointerDown({
        pointerId: 9,
        pointerType: "touch",
        clientX: leftStartX + 10,
        clientY: leftStartY - 10,
      });
      ctrl.handlePointerDown({
        pointerId: 10,
        pointerType: "touch",
        clientX: rightStartX + 20,
        clientY: rightStartY + 20,
      });
      expect(ctrl.getSnapshot().movePointerId).toBe(1);
      expect(ctrl.getSnapshot().lookPointerId).toBe(2);

      // Action pointer moving or releasing must NEVER disturb stick or camera
      ctrl.handlePointerMove({
        pointerId: 3,
        pointerType: "touch",
        clientX: rightStartX + 100,
        clientY: rightStartY + 100,
      });
      ctrl.handlePointerUp(3);
      expect(ctrl.getSnapshot().actions.jump.pressed).toBe(false);
      expect(ctrl.getSnapshot().movePointerId).toBe(1);
      expect(ctrl.getSnapshot().lookPointerId).toBe(2);

      // Read MoveIntent: carries simultaneous movement, updated camera yaw/pitch, and edge-triggered jump
      const intent1 = ctrl.readMoveIntent();
      expect(intent1.forward).toBeGreaterThan(0.5);
      expect(intent1.right).toBeGreaterThan(0.2);
      expect(intent1.jump).toBe(true);
      expect(intent1.camYaw).not.toBe(0);

      // Next tick consumes jump edge cleanly while movement & look keep flowing
      const intent2 = ctrl.readMoveIntent();
      expect(intent2.jump).toBe(false);
      expect(intent2.forward).toBeGreaterThan(0.5);

      // Lifting camera look pointer (2) leaves left stick (1) working smoothly
      ctrl.handlePointerUp(2);
      expect(ctrl.getSnapshot().lookPointerId).toBeNull();
      expect(ctrl.getSnapshot().movePointerId).toBe(1);

      const continuedMove = ctrl.handlePointerMove({
        pointerId: 1,
        pointerType: "touch",
        clientX: leftStartX + 60,
        clientY: leftStartY,
      });
      expect(continuedMove.moveChanged).toBe(true);
      expect(continuedMove.move.x).toBeCloseTo(1, 4);

      // Lifting left stick (1) resets movement to zero
      ctrl.handlePointerUp(1);
      expect(ctrl.getSnapshot().stick).toBeNull();
      expect(ctrl.getSnapshot().move).toEqual({ x: 0, y: 0 });
      expect(ctrl.getSnapshot().activePointerCount).toBe(0);
    });
  }

  it("supports 4 concurrent touches (move + look + jump + interact/dash) without pointer collision", () => {
    const ctrl = new MobileControlsController({ viewportWidth: 844, viewportHeight: 390 });
    ctrl.handlePointerDown({ pointerId: 11, pointerType: "touch", clientX: 120, clientY: 280 });
    ctrl.handlePointerMove({ pointerId: 11, pointerType: "touch", clientX: 120, clientY: 220 });
    ctrl.handlePointerDown({ pointerId: 12, pointerType: "touch", clientX: 560, clientY: 180 });
    ctrl.handlePointerMove({ pointerId: 12, pointerType: "touch", clientX: 600, clientY: 190 });
    ctrl.pressAction("jump", 13, 500);
    ctrl.pressAction("interact", 14, 510);

    expect(ctrl.getSnapshot().activePointerCount).toBe(4);
    const consumed = ctrl.consumeActions();
    expect(consumed.jump).toBe(true);
    expect(consumed.interact).toBe(true);
    expect(consumed.dash).toBe(false);
    expect(consumed.timestamps.jump).toBe(500);
    expect(consumed.timestamps.interact).toBe(510);

    ctrl.releaseAction("interact", 14);
    expect(ctrl.getSnapshot().activePointerCount).toBe(3);
    expect(ctrl.getSnapshot().actions.jump.pressed).toBe(true);
  });
});

describe("PUBG-style sprint-lock zone", () => {
  it("engages auto-sprint lock above 1.25 * JOYSTICK_RADIUS, coasts on release, and disengages on re-tap", () => {
    const ctrl = new MobileControlsController({ viewportWidth: 390, viewportHeight: 844 });
    const thresholdPx = MOBILE_JOYSTICK_RADIUS * SPRINT_LOCK_THRESHOLD_RATIO; // 75px

    ctrl.handlePointerDown({ pointerId: 1, pointerType: "touch", clientX: 90, clientY: 650 });

    // Drag up just below threshold -> not locked yet
    ctrl.handlePointerMove({
      pointerId: 1,
      pointerType: "touch",
      clientX: 90,
      clientY: 650 - (thresholdPx - 5),
    });
    expect(ctrl.getSnapshot().sprintLocked).toBe(false);
    expect(ctrl.getSnapshot().sprinting).toBe(false);

    // Drag up past 1.25 * JOYSTICK_RADIUS -> engages auto-sprint lock
    const lockEv = ctrl.handlePointerMove({
      pointerId: 1,
      pointerType: "touch",
      clientX: 90,
      clientY: 650 - (thresholdPx + 10),
    });
    expect(lockEv.sprintLockChanged).toBe(true);
    expect(ctrl.getSnapshot().sprintLocked).toBe(true);
    expect(ctrl.getSnapshot().sprinting).toBe(true);
    expect(ctrl.getSnapshot().stick?.inSprintLockZone).toBe(true);
    // Knob remains visually clamped to JOYSTICK_RADIUS even while dragged past 1.25 * R
    expect(ctrl.getSnapshot().stick?.knob.y).toBeCloseTo(650 - MOBILE_JOYSTICK_RADIUS, 4);

    // Releasing thumb while locked keeps auto-sprint coasting forward
    ctrl.handlePointerUp(1);
    expect(ctrl.getSnapshot().stick).toBeNull();
    expect(ctrl.getSnapshot().sprintLocked).toBe(true);
    expect(ctrl.getSnapshot().sprinting).toBe(true);
    expect(ctrl.getSnapshot().move).toEqual({ x: 0, y: 1 });

    // Re-tapping the left zone disengages sprint-lock cleanly
    const retapEv = ctrl.handlePointerDown({ pointerId: 2, pointerType: "touch", clientX: 90, clientY: 650 });
    expect(retapEv.sprintLockChanged).toBe(true);
    expect(ctrl.getSnapshot().sprintLocked).toBe(false);
    expect(ctrl.getSnapshot().sprinting).toBe(false);
    expect(ctrl.getSnapshot().move).toEqual({ x: 0, y: 0 });
  });

  it("disengages sprint-lock when pulling the stick back while still holding", () => {
    const ctrl = new MobileControlsController({ viewportWidth: 390, viewportHeight: 844 });
    const thresholdPx = MOBILE_JOYSTICK_RADIUS * SPRINT_LOCK_THRESHOLD_RATIO;

    ctrl.handlePointerDown({ pointerId: 1, pointerType: "touch", clientX: 90, clientY: 650 });
    ctrl.handlePointerMove({ pointerId: 1, pointerType: "touch", clientX: 90, clientY: 650 - thresholdPx - 12 });
    expect(ctrl.getSnapshot().sprintLocked).toBe(true);

    // Pull stick back downward below pullback threshold
    const pullBackEv = ctrl.handlePointerMove({ pointerId: 1, pointerType: "touch", clientX: 90, clientY: 670 });
    expect(pullBackEv.sprintLockChanged).toBe(true);
    expect(ctrl.getSnapshot().sprintLocked).toBe(false);
    expect(ctrl.getSnapshot().sprinting).toBe(false);
  });

  it("does not engage sprint-lock when dragging purely sideways past 1.25 * JOYSTICK_RADIUS", () => {
    const ctrl = new MobileControlsController({ viewportWidth: 390, viewportHeight: 844 });
    ctrl.handlePointerDown({ pointerId: 1, pointerType: "touch", clientX: 90, clientY: 650 });
    ctrl.handlePointerMove({ pointerId: 1, pointerType: "touch", clientX: 90 + 110, clientY: 650 });
    expect(ctrl.getSnapshot().sprintLocked).toBe(false);
  });

  it("cancels sprint-lock when tapping the Sprint toggle button", () => {
    const ctrl = new MobileControlsController({ viewportWidth: 390, viewportHeight: 844 });
    ctrl.handlePointerDown({ pointerId: 1, pointerType: "touch", clientX: 90, clientY: 650 });
    ctrl.handlePointerMove({ pointerId: 1, pointerType: "touch", clientX: 90, clientY: 650 - 90 });
    ctrl.handlePointerUp(1);
    expect(ctrl.getSnapshot().sprintLocked).toBe(true);

    ctrl.pressAction("sprint", 5, 2000);
    expect(ctrl.getSnapshot().sprintLocked).toBe(false);
    expect(ctrl.getSnapshot().sprinting).toBe(false);
    expect(ctrl.getSnapshot().move).toEqual({ x: 0, y: 0 });
  });
});

describe("right-half camera look, sensitivity, pitch clamp, and gyroscope", () => {
  it("clamps look sensitivity to [0.5, 2.0] and scales drag deltas proportionally", () => {
    const low = new MobileControlsController({ lookSensitivity: 0.1 });
    const high = new MobileControlsController({ lookSensitivity: 4.5 });
    expect(low.getSnapshot().lookSensitivity).toBe(MIN_LOOK_SENSITIVITY);
    expect(high.getSnapshot().lookSensitivity).toBe(MAX_LOOK_SENSITIVITY);

    low.handlePointerDown({ pointerId: 1, pointerType: "touch", clientX: 250, clientY: 400 });
    high.handlePointerDown({ pointerId: 1, pointerType: "touch", clientX: 250, clientY: 400 });
    const lowEv = low.handlePointerMove({ pointerId: 1, pointerType: "touch", clientX: 290, clientY: 420 });
    const highEv = high.handlePointerMove({ pointerId: 1, pointerType: "touch", clientX: 290, clientY: 420 });

    // Ratio between 2.0 and 0.5 sensitivity is exactly 4x
    expect(highEv.lookDelta.yaw / lowEv.lookDelta.yaw).toBeCloseTo(4, 5);
    expect(highEv.lookDelta.pitch / lowEv.lookDelta.pitch).toBeCloseTo(4, 5);
  });

  it("clamps camera pitch strictly inside [-0.85, 0.95] on extreme drags", () => {
    const ctrl = new MobileControlsController({ viewportWidth: 390, viewportHeight: 844, initialPitch: 0 });
    ctrl.handlePointerDown({ pointerId: 2, pointerType: "touch", clientX: 300, clientY: 400 });
    ctrl.handlePointerMove({ pointerId: 2, pointerType: "touch", clientX: 300, clientY: 400 + 2000 });
    expect(ctrl.getSnapshot().camPitch).toBeCloseTo(CAMERA_PITCH_MAX, 5);

    ctrl.handlePointerMove({ pointerId: 2, pointerType: "touch", clientX: 300, clientY: 400 - 4000 });
    expect(ctrl.getSnapshot().camPitch).toBeCloseTo(CAMERA_PITCH_MIN, 5);
  });

  it("keeps gyroscope disabled by default and ignores samples until enabled", () => {
    const ctrl = new MobileControlsController({ initialYaw: 0, initialPitch: 0.2 });
    expect(ctrl.getSnapshot().gyroEnabled).toBe(false);

    const ev1 = ctrl.applyGyroOrientation({ alpha: 10, beta: 20, gamma: 5 });
    const ev2 = ctrl.applyGyroOrientation({ alpha: 25, beta: 35, gamma: 10 });
    expect(ev1.lookChanged).toBe(false);
    expect(ev2.lookChanged).toBe(false);
    expect(ctrl.getSnapshot().camYaw).toBe(0);
    expect(ctrl.getSnapshot().camPitch).toBeCloseTo(0.2, 5);
  });

  it("applies smooth gyroscope deltas (including 359->1 deg wraparound) and clamps pitch when enabled", () => {
    const ctrl = new MobileControlsController({ initialYaw: 0, initialPitch: 0.2, lookSensitivity: 1.0 });
    ctrl.setGyroEnabled(true);

    // First sample establishes baseline without snapping camera
    const baseline = ctrl.applyGyroOrientation({ alpha: 359, beta: 45, gamma: 0, screenOrientationDeg: 0 });
    expect(baseline.lookChanged).toBe(false);
    expect(ctrl.getSnapshot().camYaw).toBe(0);

    // Wrap across 360 -> 0 boundary: +2 deg alpha, +5 deg beta
    const deltaEv = ctrl.applyGyroOrientation({ alpha: 1, beta: 50, gamma: 0, screenOrientationDeg: 0 });
    expect(deltaEv.lookChanged).toBe(true);
    expect(deltaEv.lookDelta.yaw).toBeGreaterThan(0);
    expect(deltaEv.lookDelta.yaw).toBeLessThan(0.1); // small +2 deg delta, NOT a -358 deg spike!
    expect(deltaEv.lookDelta.pitch).toBeGreaterThan(0);

    // Repeated positive tilt clamps safely at CAMERA_PITCH_MAX (0.95)
    for (let i = 1; i <= 10; i++) {
      ctrl.applyGyroOrientation({ alpha: 1, beta: 50 + i * 20, gamma: 0, screenOrientationDeg: 0 });
    }
    expect(ctrl.getSnapshot().camPitch).toBeCloseTo(CAMERA_PITCH_MAX, 5);

    // Repeated negative tilt clamps safely at CAMERA_PITCH_MIN (-0.85)
    for (let i = 1; i <= 20; i++) {
      ctrl.applyGyroOrientation({ alpha: 1, beta: 250 - i * 20, gamma: 0, screenOrientationDeg: 0 });
    }
    expect(ctrl.getSnapshot().camPitch).toBeCloseTo(CAMERA_PITCH_MIN, 5);

    // Disabling gyro stops further updates immediately
    ctrl.setGyroEnabled(false);
    const frozenYaw = ctrl.getSnapshot().camYaw;
    const frozenPitch = ctrl.getSnapshot().camPitch;
    ctrl.applyGyroOrientation({ alpha: 10, beta: 10, gamma: 10 });
    expect(ctrl.getSnapshot().camYaw).toBe(frozenYaw);
    expect(ctrl.getSnapshot().camPitch).toBe(frozenPitch);
  });

  it("handles gyro permission fallback cleanly in non-sensor environments", async () => {
    const ctrl = new MobileControlsController();
    const enabled = await ctrl.toggleGyroWithPermission();
    expect(enabled).toBe(false);
    expect(ctrl.getSnapshot().gyroPermission).toBe("unsupported");
  });
});

describe("thumb-arc layout calculator (390x844 portrait & 844x390 landscape)", () => {
  const CASES: Array<{
    readonly label: string;
    readonly width: number;
    readonly height: number;
    readonly safeArea?: Partial<SafeAreaInsets>;
  }> = [
    { label: "portrait 390x844 (default)", width: 390, height: 844 },
    { label: "landscape 844x390 (default)", width: 844, height: 390 },
    {
      label: "portrait 390x844 (iPhone notch safe-area)",
      width: 390,
      height: 844,
      safeArea: { top: 47, right: 0, bottom: 34, left: 0 },
    },
    {
      label: "landscape 844x390 (iPhone notch safe-area)",
      width: 844,
      height: 390,
      safeArea: { top: 0, right: 47, bottom: 21, left: 47 },
    },
  ];

  for (const tc of CASES) {
    it(`has zero overlapping hitboxes, >= 48px targets (>= 56px Jump), and safe bounds at ${tc.label}`, () => {
      const layout = computeThumbArcLayout(tc.width, tc.height, tc.safeArea);

      // Zero AABB overlap (and at least 8px clearance between every pair)
      expect(findOverlappingTargets(layout.allTargets, 0)).toEqual([]);
      expect(findOverlappingTargets(layout.allTargets, 8)).toEqual([]);

      // Minimum hit target dimensions
      expect(layout.buttons.jump.width).toBeGreaterThanOrEqual(56);
      expect(layout.buttons.jump.height).toBeGreaterThanOrEqual(56);
      for (const target of layout.allTargets) {
        expect(target.width).toBeGreaterThanOrEqual(MIN_TOUCH_TARGET_PX);
        expect(target.height).toBeGreaterThanOrEqual(MIN_TOUCH_TARGET_PX);
        // Strictly inside viewport + safe area bounds
        expect(target.left).toBeGreaterThanOrEqual(layout.safeArea.left);
        expect(target.right).toBeLessThanOrEqual(layout.viewportWidth - layout.safeArea.right);
        expect(target.top).toBeGreaterThanOrEqual(layout.safeArea.top);
        expect(target.bottom).toBeLessThanOrEqual(layout.viewportHeight - layout.safeArea.bottom);
        // Right-thumb controls never intrude into the left floating thumbstick zone
        expect(target.left).toBeGreaterThanOrEqual(Math.floor(tc.width * MOBILE_MOVE_ZONE_RATIO));
      }
    });
  }
});

describe("store contract & UI anti-slop quality invariants", () => {
  it("preserves snapshot reference identity when unchanged and notifies subscribers on mutation", () => {
    const ctrl = new MobileControlsController();
    const s1 = ctrl.getSnapshot();
    const s2 = ctrl.getSnapshot();
    expect(s1).toBe(s2);

    const listener = vi.fn();
    const unsub = ctrl.subscribe(listener);
    ctrl.setLookSensitivity(1.5);
    expect(listener).toHaveBeenCalledTimes(1);
    expect(ctrl.getSnapshot()).not.toBe(s1);
    expect(ctrl.getSnapshot().lookSensitivity).toBe(1.5);

    unsub();
    ctrl.setLookSensitivity(1.2);
    expect(listener).toHaveBeenCalledTimes(1);
  });

  it("passes the static UI anti-slop analyzer on MobileTouchHud.tsx and mobile-touch-hud.css with zero findings", () => {
    const tsxPath = path.join(APP_DIR, "src/hud/MobileTouchHud.tsx");
    const cssPath = path.join(APP_DIR, "src/hud/mobile-touch-hud.css");
    const report = analyzeFiles([
      { file: "apps/world/src/hud/MobileTouchHud.tsx", content: fs.readFileSync(tsxPath, "utf8") },
      { file: "apps/world/src/hud/mobile-touch-hud.css", content: fs.readFileSync(cssPath, "utf8") },
    ]);
    expect(report.findings).toEqual([]);
    expect(report.passed).toBe(true);
  });

  it("renders accessible MobileTouchHud markup in forceVisible mode and hides in non-touch auto mode", () => {
    const ctrl = new MobileControlsController({ viewportWidth: 390, viewportHeight: 844 });

    // Auto-touch mode in non-touch Node environment stays hidden
    expect(renderToStaticMarkup(createElement(MobileTouchHud, { controller: ctrl }))).toBe("");

    // Forced preview mode renders accessible landmark, thumb-arc buttons, and Gyro pill
    const baseHtml = renderToStaticMarkup(
      createElement(MobileTouchHud, { controller: ctrl, forceVisible: true, interactAvailable: true }),
    );
    expect(baseHtml).toContain('role="region"');
    expect(baseHtml).toContain('aria-label="Mobile touch controls"');
    expect(baseHtml).toContain('data-action="jump"');
    expect(baseHtml).toContain('data-action="interact"');
    expect(baseHtml).toContain('data-action="dash"');
    expect(baseHtml).toContain('data-action="sprint"');
    expect(baseHtml).toContain('data-control="gyro"');
    expect(baseHtml).toContain("mth-action-btn--context");

    // Active floating stick dragged into sprint-lock renders stick base, knob, and active sprint chevron
    ctrl.handlePointerDown({ pointerId: 1, pointerType: "touch", clientX: 80, clientY: 660 });
    ctrl.handlePointerMove({ pointerId: 1, pointerType: "touch", clientX: 80, clientY: 570 });
    const stickHtml = renderToStaticMarkup(
      createElement(MobileTouchHud, { controller: ctrl, forceVisible: true }),
    );
    expect(stickHtml).toContain("mth-stick-base--locked");
    expect(stickHtml).toContain("mth-stick-knob--locked");
    expect(stickHtml).toContain("mth-sprint-chevron--active");
    expect(stickHtml).toContain("Sprint Locked");

    // Releasing stick while sprint-locked renders the tap-to-release Sprint Locked pill
    ctrl.handlePointerUp(1);
    const latchedHtml = renderToStaticMarkup(
      createElement(MobileTouchHud, { controller: ctrl, forceVisible: true }),
    );
    expect(latchedHtml).toContain("mth-sprint-lock-btn");
  });
});
