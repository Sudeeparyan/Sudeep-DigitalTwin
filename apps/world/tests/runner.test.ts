import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { WORLD_BOUND } from "../src/domain/layout.ts";
import { RunnerHud } from "../src/hud/RunnerHud.tsx";
import { analyzeFiles } from "../src/hud/theme/antiSlop.ts";
import {
  RUNNER_CHECKPOINT_BONUS,
  RUNNER_COYOTE_TIME_S,
  RUNNER_FINISH_BONUS,
  RUNNER_FIXED_DT,
  RUNNER_LANE_WIDTH,
  RUNNER_MAX_COMBO_MULTIPLIER,
  RUNNER_MAX_DRAW_CALLS,
  RUNNER_SLIDE_DURATION_S,
  RUNNER_SPLINE_TOTAL_LENGTH,
  RUNNER_SWIPE_MAX_DURATION_MS,
  RUNNER_SWIPE_MIN_DISTANCE_PX,
  RUNNER_ZONES,
  analyzeRunnerSwipe,
  clampRunnerLane,
  classifyRunnerSwipe,
  computeComboMultiplier,
  createRunnerState,
  createRunnerStore,
  distanceToSplineT,
  estimateRunnerDrawCalls,
  generateRunnerTrack,
  runnerInputFromKey,
  runnerInputFromSwipe,
  sampleRunnerLanePosition,
  sampleRunnerSpline,
  splineTToDistance,
  stepRunner,
  type RunnerObstacle,
  type RunnerOrb,
  type RunnerState,
} from "../src/world/runner/physics.ts";

const TEST_DIR = path.dirname(fileURLToPath(import.meta.url));
const APP_DIR = path.resolve(TEST_DIR, "..");

function advanceFrames(state: RunnerState, frames: number, dt = RUNNER_FIXED_DT): RunnerState {
  let curr = state;
  for (let i = 0; i < frames; i++) {
    curr = stepRunner(curr, {}, dt);
  }
  return curr;
}

describe("3-lane spline pathway & zone connectivity", () => {
  it("deterministically evaluates unit tangent/right/up basis and connects all 5 zones in order", () => {
    expect(RUNNER_SPLINE_TOTAL_LENGTH).toBeGreaterThan(150);

    const expectedZones = [
      { t: 0.05, id: "command-nexus", label: "Command Nexus" },
      { t: 0.3, id: "career-odyssey", label: "Career Odyssey" },
      { t: 0.5, id: "repo-archipelago", label: "Repo Archipelago" },
      { t: 0.7, id: "skill-forge", label: "Skill Forge" },
      { t: 0.95, id: "future-horizon", label: "Future Horizon" },
    ] as const;

    for (const z of expectedZones) {
      const a = sampleRunnerSpline(z.t);
      const b = sampleRunnerSpline(z.t);
      expect(a).toEqual(b);
      expect(a.zoneId).toBe(z.id);
      expect(a.zoneLabel).toBe(z.label);

      // Orthonormal frame checks
      const fLen = Math.hypot(a.forward.x, a.forward.y, a.forward.z);
      const rLen = Math.hypot(a.right.x, a.right.y, a.right.z);
      const uLen = Math.hypot(a.up.x, a.up.y, a.up.z);
      expect(fLen).toBeCloseTo(1, 3);
      expect(rLen).toBeCloseTo(1, 3);
      expect(uLen).toBeCloseTo(1, 3);

      const fDotR = a.forward.x * a.right.x + a.forward.y * a.right.y + a.forward.z * a.right.z;
      expect(fDotR).toBeCloseTo(0, 3);

      // Stays well inside WORLD_BOUND and elevated above ground
      expect(Math.hypot(a.position.x, a.position.z)).toBeLessThan(WORLD_BOUND);
      expect(a.position.y).toBeGreaterThan(2);
    }

    // Clamps out-of-range parameters safely
    expect(sampleRunnerSpline(-2).t).toBe(0);
    expect(sampleRunnerSpline(5).t).toBe(1);
    expect(sampleRunnerSpline(Number.NaN).t).toBe(0);
  });

  it("offsets left (-1), center (0), and right (+1) lanes symmetrically by RUNNER_LANE_WIDTH", () => {
    const center = sampleRunnerLanePosition(0.42, 0, 0);
    const left = sampleRunnerLanePosition(0.42, -1, 0);
    const right = sampleRunnerLanePosition(0.42, 1, 0);

    const distLeft = Math.hypot(left.x - center.x, left.y - center.y, left.z - center.z);
    const distRight = Math.hypot(right.x - center.x, right.y - center.y, right.z - center.z);
    expect(distLeft).toBeCloseTo(RUNNER_LANE_WIDTH, 3);
    expect(distRight).toBeCloseTo(RUNNER_LANE_WIDTH, 3);
  });

  it("maintains monotonic distance <-> spline parameter conversion", () => {
    let prevT = -1;
    for (let d = 0; d <= RUNNER_SPLINE_TOTAL_LENGTH; d += 15) {
      const t = distanceToSplineT(d);
      expect(t).toBeGreaterThan(prevT);
      expect(splineTToDistance(t)).toBeCloseTo(d, 1);
      prevT = t;
    }
  });
});

describe("lane switching, clamping, jump/coyote/glide, and slide physics", () => {
  it("clamps lane strictly to -1 | 0 | 1 and settles >95% within 140ms without overshoot", () => {
    expect(clampRunnerLane(-5)).toBe(-1);
    expect(clampRunnerLane(0)).toBe(0);
    expect(clampRunnerLane(9)).toBe(1);

    let s = createRunnerState({ active: true, obstacles: [], orbs: [] });
    // Move left twice -> clamps at -1
    s = stepRunner(s, { laneDelta: -1 }, RUNNER_FIXED_DT);
    expect(s.lane).toBe(-1);
    s = stepRunner(s, { laneDelta: -1 }, RUNNER_FIXED_DT);
    expect(s.lane).toBe(-1);

    // After ~140ms total (9 frames at 60Hz = 150ms), lateral snap has settled >95%
    s = advanceFrames(s, 7);
    expect(s.lanePosition).toBeLessThanOrEqual(-0.95);
    expect(s.lanePosition).toBeGreaterThanOrEqual(-1.0001); // zero overshoot
    expect(s.lateralOffset).toBeCloseTo(-RUNNER_LANE_WIDTH, 1);

    // Fully settled to exact lane center after 10 more frames
    s = advanceFrames(s, 10);
    expect(s.lateralOffset).toBeCloseTo(-RUNNER_LANE_WIDTH, 3);

    // Move right 3 times -> clamps at +1
    s = stepRunner(s, { laneDelta: 1 }, RUNNER_FIXED_DT);
    s = stepRunner(s, { laneDelta: 1 }, RUNNER_FIXED_DT);
    s = stepRunner(s, { laneDelta: 1 }, RUNNER_FIXED_DT);
    expect(s.lane).toBe(1);
    expect(Math.abs(s.bankAngle)).toBeGreaterThan(0);
  });

  it("integrates jump apex, gravity landing, coyote time, and mid-air Light-Wings glide", () => {
    let s = createRunnerState({ active: true, obstacles: [], orbs: [] });
    s = stepRunner(s, { jump: true }, RUNNER_FIXED_DT);
    expect(s.grounded).toBe(false);
    expect(s.vy).toBeGreaterThan(8);

    let peakY = s.y;
    for (let i = 0; i < 60; i++) {
      s = stepRunner(s, {}, RUNNER_FIXED_DT);
      if (s.y > peakY) peakY = s.y;
      if (s.grounded) break;
    }
    // Jump apex cleanly clears low-hurdle height (0.92m) and returns cleanly to ground
    expect(peakY).toBeGreaterThan(1.4);
    expect(s.grounded).toBe(true);
    expect(s.y).toBe(0);

    // Coyote time: if momentarily ungrounded with remaining coyoteTimer > 0, jump succeeds
    const coyoteState: RunnerState = {
      ...createRunnerState({ active: true, obstacles: [], orbs: [] }),
      grounded: false,
      y: 0.05,
      vy: -0.5,
      coyoteTimer: RUNNER_COYOTE_TIME_S * 0.5,
    };
    const jumpedFromCoyote = stepRunner(coyoteState, { jump: true }, RUNNER_FIXED_DT);
    expect(jumpedFromCoyote.vy).toBeGreaterThan(8);
    expect(jumpedFromCoyote.lastEvent).toBe("jump");

    // Once coyote window expires, ground jump does not re-trigger near ground
    const expiredCoyote: RunnerState = {
      ...coyoteState,
      coyoteTimer: 0,
      y: 0.1,
    };
    const noJump = stepRunner(expiredCoyote, { jump: true }, RUNNER_FIXED_DT);
    expect(noJump.vy).toBeLessThanOrEqual(0);

    // Second jump in mid-air near apex unfolds Light-Wings glide (reduced gravity descent)
    let normal = stepRunner(createRunnerState({ active: true, obstacles: [], orbs: [] }), { jump: true }, RUNNER_FIXED_DT);
    normal = advanceFrames(normal, 18); // near apex
    const gliding = stepRunner(normal, { jump: true }, RUNNER_FIXED_DT);
    expect(gliding.gliding).toBe(true);
    expect(gliding.lastEvent).toBe("glide");

    const normalAfter = advanceFrames(normal, 15);
    const glideAfter = advanceFrames(gliding, 15);
    expect(glideAfter.y).toBeGreaterThan(normalAfter.y);
  });

  it("handles grounded slide timer and airborne fast-fall into queued slide", () => {
    let s = createRunnerState({ active: true, obstacles: [], orbs: [] });
    s = stepRunner(s, { slide: true }, RUNNER_FIXED_DT);
    expect(s.slideTimer).toBeGreaterThan(RUNNER_SLIDE_DURATION_S - 0.05);
    expect(s.lastEvent).toBe("slide");

    // Slide expires cleanly after SLIDE_DURATION_S
    s = advanceFrames(s, Math.ceil(RUNNER_SLIDE_DURATION_S / RUNNER_FIXED_DT) + 2);
    expect(s.slideTimer).toBe(0);

    // Airborne slide triggers fast-fall and engages slide on touchdown
    let air = stepRunner(createRunnerState({ active: true, obstacles: [], orbs: [] }), { jump: true }, RUNNER_FIXED_DT);
    air = advanceFrames(air, 10);
    expect(air.y).toBeGreaterThan(0.8);
    air = stepRunner(air, { slide: true }, RUNNER_FIXED_DT);
    expect(air.vy).toBeLessThan(-10);
    expect(air.slideQueued).toBe(true);

    for (let i = 0; i < 30 && !air.grounded; i++) {
      air = stepRunner(air, {}, RUNNER_FIXED_DT);
    }
    expect(air.grounded).toBe(true);
    expect(air.slideTimer).toBeGreaterThan(0.4);
  });
});

describe("deterministic track spawning, collisions, XP orb combo scoring & run completion", () => {
  it("generates deterministic, solvable tracks for identical seeds", () => {
    const t1 = generateRunnerTrack(1337);
    const t2 = generateRunnerTrack(1337);
    const t3 = generateRunnerTrack(9999);
    expect(t1).toEqual(t2);
    expect(t1.obstacles.length).toBeGreaterThan(8);
    expect(t1.orbs.length).toBeGreaterThan(20);
    expect(t1.obstacles).not.toEqual(t3.obstacles);

    // Solvability invariant: at any wave distance, never 3 simultaneous barriers
    const byDistance = new Map<number, RunnerObstacle[]>();
    for (const obs of t1.obstacles) {
      const list = byDistance.get(obs.distance) ?? [];
      list.push(obs);
      byDistance.set(obs.distance, list);
    }
    for (const wave of byDistance.values()) {
      expect(wave.length).toBeLessThanOrEqual(2);
    }
  });

  it("clears low-hurdle by jumping, overhead-beam by sliding, barrier by lane switch, and stumbles/ends on impact", () => {
    const hurdle: RunnerObstacle = {
      id: "obs-hurdle",
      kind: "low-hurdle",
      distance: 6,
      t: distanceToSplineT(6),
      lane: 0,
      bottomY: 0,
      topY: 0.92,
      halfLength: 0.65,
      hit: false,
      cleared: false,
    };

    // 1. Jumping cleanly over low-hurdle -> zero stumbles
    let jumped = createRunnerState({ active: true, obstacles: [hurdle], orbs: [] });
    jumped = advanceFrames(jumped, 12); // ~2.8m
    jumped = stepRunner(jumped, { jump: true }, RUNNER_FIXED_DT);
    jumped = advanceFrames(jumped, 35); // passes 6m while airborne
    expect(jumped.stumbles).toBe(0);
    expect(jumped.obstacles[0].cleared).toBe(true);

    // 2. Running straight into low-hurdle -> shield absorbs stumble
    let hitHurdle = createRunnerState({ active: true, initialShields: 2, obstacles: [hurdle], orbs: [] });
    hitHurdle = advanceFrames(hitHurdle, 40);
    expect(hitHurdle.stumbles).toBe(1);
    expect(hitHurdle.shields).toBe(1);
    expect(hitHurdle.status).toBe("running");

    // 3. Sliding under overhead-beam -> zero stumbles; standing into it -> stumble
    const beam: RunnerObstacle = {
      id: "obs-beam",
      kind: "overhead-beam",
      distance: 6,
      t: distanceToSplineT(6),
      lane: 0,
      bottomY: 1.08,
      topY: 2.35,
      halfLength: 0.75,
      hit: false,
      cleared: false,
    };
    let slid = createRunnerState({ active: true, obstacles: [beam], orbs: [] });
    slid = advanceFrames(slid, 12);
    slid = stepRunner(slid, { slide: true }, RUNNER_FIXED_DT);
    slid = advanceFrames(slid, 30);
    expect(slid.stumbles).toBe(0);
    expect(slid.obstacles[0].cleared).toBe(true);

    let hitBeam = createRunnerState({ active: true, initialShields: 1, obstacles: [beam], orbs: [] });
    hitBeam = advanceFrames(hitBeam, 40);
    expect(hitBeam.stumbles).toBe(1);
    expect(hitBeam.shields).toBe(0);

    // 4. Barrier with 0 shields ends run cleanly with summary + highScore
    const barrier: RunnerObstacle = {
      id: "obs-barrier",
      kind: "barrier",
      distance: 6,
      t: distanceToSplineT(6),
      lane: 0,
      bottomY: 0,
      topY: 2.35,
      halfLength: 0.85,
      hit: false,
      cleared: false,
    };
    let dodged = createRunnerState({ active: true, initialShields: 0, obstacles: [barrier], orbs: [] });
    dodged = stepRunner(dodged, { laneDelta: 1 }, RUNNER_FIXED_DT);
    dodged = advanceFrames(dodged, 45);
    expect(dodged.status).toBe("running");
    expect(dodged.stumbles).toBe(0);

    let crashed = createRunnerState({ active: true, initialShields: 0, obstacles: [barrier], orbs: [] });
    crashed = advanceFrames(crashed, 40);
    expect(crashed.status).toBe("completed");
    expect(crashed.summary).not.toBeNull();
    expect(crashed.summary?.completionReason).toBe("collision");
    expect(crashed.summary?.highScore).toBe(crashed.score);
  });

  it("accumulates XP orb combo multiplier up to 4.0x, resets combo on stumble, and awards checkpoints + finish bonus", () => {
    expect(computeComboMultiplier(0)).toBe(1);
    expect(computeComboMultiplier(3)).toBe(1.5);
    expect(computeComboMultiplier(6)).toBe(2);
    expect(computeComboMultiplier(25)).toBe(RUNNER_MAX_COMBO_MULTIPLIER);

    // Place 6 consecutive orbs in lane 0 followed by a hurdle to test combo scaling + reset
    const orbs: RunnerOrb[] = Array.from({ length: 6 }, (_, i) => {
      const d = 3 + i * 2.5;
      return {
        id: `test-orb-${i}`,
        distance: d,
        t: distanceToSplineT(d),
        lane: 0,
        altitude: 0.75,
        xpValue: 10,
        collected: false,
      };
    });
    const stumbler: RunnerObstacle = {
      id: "obs-reset",
      kind: "low-hurdle",
      distance: 22,
      t: distanceToSplineT(22),
      lane: 0,
      bottomY: 0,
      topY: 0.92,
      halfLength: 0.65,
      hit: false,
      cleared: false,
    };

    let s = createRunnerState({ active: true, initialShields: 2, obstacles: [stumbler], orbs });
    // Pass all 6 orbs before reaching 22m
    s = advanceFrames(s, 75); // ~18m
    expect(s.orbsCollected).toBe(6);
    expect(s.combo).toBe(6);
    expect(s.maxCombo).toBe(6);
    expect(s.comboMultiplier).toBe(2);
    // Orbs 1,2 at 1.0x (10+10), orbs 3,4,5 at 1.5x (15+15+15), orb 6 at 2.0x (20) = 85
    expect(s.orbScore).toBe(85);

    // Hit hurdle at 22m -> combo resets to 0 and multiplier resets to 1
    s = advanceFrames(s, 40);
    expect(s.stumbles).toBe(1);
    expect(s.combo).toBe(0);
    expect(s.comboMultiplier).toBe(1);
    expect(s.maxCombo).toBe(6);

    // Full clean run through all 5 zones awards 4 transition checkpoints + finish bonus + high score
    let fullRun = createRunnerState({ active: true, obstacles: [], orbs: [] });
    for (let i = 0; i < 1500 && fullRun.status === "running"; i++) {
      fullRun = stepRunner(fullRun, {}, RUNNER_FIXED_DT);
    }
    expect(fullRun.status).toBe("completed");
    expect(fullRun.summary?.completionReason).toBe("finished");
    expect(fullRun.checkpointsReached).toEqual(RUNNER_ZONES.map((z) => z.id));
    expect(fullRun.checkpointScore).toBe(4 * RUNNER_CHECKPOINT_BONUS);
    expect(fullRun.finishBonus).toBe(RUNNER_FINISH_BONUS);
    expect(fullRun.highScore).toBe(fullRun.score);
    expect(fullRun.summary?.isNewHighScore).toBe(true);
  });
});

describe("4-direction swipe gesture recognition & keyboard mapping", () => {
  it("classifies Left, Right, Up, and Down swipes cleanly above distance & velocity thresholds", () => {
    expect(classifyRunnerSwipe(-58, 6, 120)).toBe("left");
    expect(classifyRunnerSwipe(64, -10, 140)).toBe("right");
    expect(classifyRunnerSwipe(8, -54, 110)).toBe("up");
    expect(classifyRunnerSwipe(-9, 62, 130)).toBe("down");

    expect(runnerInputFromSwipe("left")).toEqual({ laneDelta: -1 });
    expect(runnerInputFromSwipe("right")).toEqual({ laneDelta: 1 });
    expect(runnerInputFromSwipe("up")).toEqual({ jump: true });
    expect(runnerInputFromSwipe("down")).toEqual({ slide: true });
  });

  it("rejects short taps, overly slow drags, overly long drags, and invalid inputs", () => {
    // Below 28px distance threshold
    const tap = analyzeRunnerSwipe(RUNNER_SWIPE_MIN_DISTANCE_PX - 4, 0, 80);
    expect(tap.direction).toBeNull();
    expect(tap.reason).toBe("below-threshold");

    // Exceeds max duration (600ms)
    const longDrag = analyzeRunnerSwipe(120, 0, RUNNER_SWIPE_MAX_DURATION_MS + 100);
    expect(longDrag.direction).toBeNull();
    expect(longDrag.reason).toBe("too-long");

    // Below minimum velocity (30px over 500ms = 0.06 px/ms < 0.12)
    const slowDrag = analyzeRunnerSwipe(30, 0, 500);
    expect(slowDrag.direction).toBeNull();
    expect(slowDrag.reason).toBe("too-slow");

    // Invalid elapsed time / NaN
    expect(classifyRunnerSwipe(80, 0, 0)).toBeNull();
    expect(classifyRunnerSwipe(80, 0, -50)).toBeNull();
    expect(classifyRunnerSwipe(Number.NaN, 0, 100)).toBeNull();
  });

  it("maps WASD, Arrow keys, and Space to RunnerInput cleanly", () => {
    expect(runnerInputFromKey("ArrowLeft")).toEqual({ laneDelta: -1 });
    expect(runnerInputFromKey("KeyA")).toEqual({ laneDelta: -1 });
    expect(runnerInputFromKey("ArrowRight")).toEqual({ laneDelta: 1 });
    expect(runnerInputFromKey("KeyD")).toEqual({ laneDelta: 1 });
    expect(runnerInputFromKey("Space")).toEqual({ jump: true });
    expect(runnerInputFromKey("ArrowUp")).toEqual({ jump: true });
    expect(runnerInputFromKey("KeyW")).toEqual({ jump: true });
    expect(runnerInputFromKey("ArrowDown")).toEqual({ slide: true });
    expect(runnerInputFromKey("KeyS")).toEqual({ slide: true });
    expect(runnerInputFromKey("KeyX")).toBeNull();
  });
});

describe("draw-call budget (R14 <= 4 active, 0 inactive), RunnerStore, and accessible RunnerHud", () => {
  it("proves strictly <= 4 draw calls when active and 0 when inactive", () => {
    const inactive = estimateRunnerDrawCalls(false);
    expect(inactive.totalDrawCalls).toBe(0);
    expect(inactive.totalInstances).toBe(0);
    expect(inactive.withinBudget).toBe(true);

    const active = estimateRunnerDrawCalls(true, {
      skywaySegments: 64,
      obstacles: 28,
      orbs: 72,
      checkpoints: 5,
    });
    expect(active.totalDrawCalls).toBeLessThanOrEqual(RUNNER_MAX_DRAW_CALLS);
    expect(active.totalDrawCalls).toBe(4);
    expect(active.withinBudget).toBe(true);
  });

  it("manages RunnerStore lifecycle, swipe dispatch, high-score persistence, and subscriber updates", () => {
    const store = createRunnerStore({ active: false });
    const listener = vi.fn();
    const unsub = store.subscribe(listener);

    expect(store.getSnapshot().active).toBe(false);
    expect(store.getDrawCallBudget().totalDrawCalls).toBe(0);

    store.start({ obstacles: [], orbs: [] });
    expect(listener).toHaveBeenCalledTimes(1);
    expect(store.getSnapshot().active).toBe(true);
    expect(store.getDrawCallBudget().totalDrawCalls).toBeLessThanOrEqual(RUNNER_MAX_DRAW_CALLS);

    expect(store.dispatchSwipe(-64, 4, 110)).toBe("left");
    expect(store.getSnapshot().lane).toBe(-1);

    expect(store.dispatchSwipe(10, -70, 120)).toBe("up");
    expect(store.getSnapshot().grounded).toBe(false);

    // Advance and verify score accumulates and persists as highScore across stop/restart
    for (let i = 0; i < 60; i++) store.step(RUNNER_FIXED_DT);
    const earnedScore = store.getSnapshot().score;
    expect(earnedScore).toBeGreaterThan(0);

    store.stop();
    expect(store.getSnapshot().active).toBe(false);
    expect(store.getSnapshot().highScore).toBe(earnedScore);

    unsub();
    const callsAfterUnsub = listener.mock.calls.length;
    store.start({ obstacles: [], orbs: [] });
    expect(listener).toHaveBeenCalledTimes(callsAfterUnsub);
  });

  it("renders accessible RunnerHud markup when active, hides when inactive, and displays run summary on completion", () => {
    const store = createRunnerStore({ active: false });

    // Inactive -> renders nothing
    expect(renderToStaticMarkup(createElement(RunnerHud, { store }))).toBe("");

    // Active -> renders live telemetry, zone/speed badges, Exit Runner, swipe surface, and 4 fallback controls
    store.start({ obstacles: [], orbs: [] });
    store.step(0.05);
    const activeHtml = renderToStaticMarkup(createElement(RunnerHud, { store }));
    expect(activeHtml).toContain('role="region"');
    expect(activeHtml).toContain('aria-label="Spline Pathway Runner HUD"');
    expect(activeHtml).toContain('data-runner-surface="swipe"');
    expect(activeHtml).toContain('data-runner-stat="score"');
    expect(activeHtml).toContain('data-runner-stat="distance"');
    expect(activeHtml).toContain('data-runner-stat="orbs"');
    expect(activeHtml).toContain('data-runner-action="exit"');
    expect(activeHtml).toContain("Exit Runner");
    expect(activeHtml).toContain('data-runner-action="left"');
    expect(activeHtml).toContain('data-runner-action="slide"');
    expect(activeHtml).toContain('data-runner-action="jump"');
    expect(activeHtml).toContain('data-runner-action="right"');
    expect(activeHtml).toContain("Command Nexus");

    // Completed -> renders summary modal dialog with Final Score, High Score, Run Again & Exit Runner
    for (let i = 0; i < 1500 && store.getSnapshot().status === "running"; i++) {
      store.step(RUNNER_FIXED_DT);
    }
    const summaryHtml = renderToStaticMarkup(createElement(RunnerHud, { store }));
    expect(summaryHtml).toContain('role="dialog"');
    expect(summaryHtml).toContain("Skyway Run Complete");
    expect(summaryHtml).toContain("New High Score");
    expect(summaryHtml).toContain('data-runner-action="restart"');
    expect(summaryHtml).toContain("Run Again");
  });

  it("passes the static UI anti-slop gate on RunnerHud.tsx and runner-hud.css with 0 findings", () => {
    const tsxPath = path.join(APP_DIR, "src/hud/RunnerHud.tsx");
    const cssPath = path.join(APP_DIR, "src/hud/runner-hud.css");
    const report = analyzeFiles([
      { file: "apps/world/src/hud/RunnerHud.tsx", content: fs.readFileSync(tsxPath, "utf8") },
      { file: "apps/world/src/hud/runner-hud.css", content: fs.readFileSync(cssPath, "utf8") },
    ]);
    expect(report.findings).toEqual([]);
    expect(report.passed).toBe(true);
  });
});
