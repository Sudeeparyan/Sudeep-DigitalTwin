/**
 * Pure TypeScript domain logic for Temple Run 3-lane spline pathway mode (SDT-MOB-002; docs/plans/03 §3).
 *
 * AGENTS.md R13: strictly zero Three.js, React, or DOM imports so spline math, lane/jump/slide physics,
 * obstacle/XP-orb spawning, combo scoring, swipe recognition, and draw-call budgeting run identically
 * in Vitest, Node scripts, and the browser runtime.
 */

export interface Vec3 {
  readonly x: number;
  readonly y: number;
  readonly z: number;
}

export type RunnerLane = -1 | 0 | 1;

export type RunnerZoneId =
  | "command-nexus"
  | "career-odyssey"
  | "repo-archipelago"
  | "skill-forge"
  | "future-horizon";

export type RunnerZoneLabel =
  | "Command Nexus"
  | "Career Odyssey"
  | "Repo Archipelago"
  | "Skill Forge"
  | "Future Horizon";

export type RunnerStatus = "idle" | "running" | "completed";
export type RunnerCompletionReason = "finished" | "collision" | "exited";
export type RunnerObstacleKind = "low-hurdle" | "overhead-beam" | "barrier";
export type RunnerSwipeDirection = "left" | "right" | "up" | "down";

export type RunnerEventKind =
  | "none"
  | "lane"
  | "jump"
  | "glide"
  | "slide"
  | "orb"
  | "checkpoint"
  | "stumble"
  | "finish"
  | "collision";

export const RUNNER_LANES: readonly RunnerLane[] = [-1, 0, 1] as const;
/** Lateral spacing between adjacent glowing lanes in metres (Left = -2.2m, Center = 0m, Right = +2.2m). */
export const RUNNER_LANE_WIDTH = 2.2;
export const RUNNER_DECK_WIDTH = RUNNER_LANE_WIDTH * 3 + 1.2;

export const RUNNER_FIXED_DT = 1 / 60;
export const RUNNER_MAX_FRAME_DT = 0.1;

export const RUNNER_BASE_SPEED = 14.0;
export const RUNNER_MAX_SPEED = 24.0;
export const RUNNER_MIN_SPEED = 10.0;
export const RUNNER_SPEED_RAMP_PER_METER = 0.032;

/** Critically-damped spring angular frequency (rad/s) for < 140ms lane snap response. */
export const RUNNER_LANE_SPRING_OMEGA = 38;
export const RUNNER_MAX_BANK_RAD = 0.28;

export const RUNNER_JUMP_VELOCITY = 9.8;
export const RUNNER_GRAVITY = 28.0;
export const RUNNER_GLIDE_GRAVITY = 6.5;
export const RUNNER_GLIDE_DURATION_S = 0.65;
export const RUNNER_COYOTE_TIME_S = 0.12;
export const RUNNER_SLIDE_DURATION_S = 0.65;
export const RUNNER_FAST_FALL_VELOCITY = -14.5;

export const RUNNER_PLAYER_STAND_HEIGHT = 1.65;
export const RUNNER_PLAYER_SLIDE_HEIGHT = 0.72;

export const RUNNER_STUMBLE_DURATION_S = 0.55;
export const RUNNER_INVULNERABLE_DURATION_S = 1.25;
export const RUNNER_INITIAL_SHIELDS = 2;

export const RUNNER_SWIPE_MIN_DISTANCE_PX = 28;
export const RUNNER_SWIPE_MAX_DURATION_MS = 600;
export const RUNNER_SWIPE_MIN_VELOCITY_PX_PER_MS = 0.12;

export const RUNNER_DISTANCE_SCORE_RATE = 2;
export const RUNNER_CHECKPOINT_BONUS = 100;
export const RUNNER_FINISH_BONUS = 250;
export const RUNNER_MAX_COMBO_MULTIPLIER = 4.0;

export const RUNNER_DEFAULT_SEED = 20260417;
export const RUNNER_MAX_DRAW_CALLS = 4;
export const RUNNER_DEFAULT_SKYWAY_SEGMENTS = 64;
export const RUNNER_CHECKPOINT_GATE_T: readonly number[] = [0.2, 0.4, 0.6, 0.8, 1.0] as const;

export interface RunnerZoneBand {
  readonly id: RunnerZoneId;
  readonly label: RunnerZoneLabel;
  readonly index: number;
  readonly startT: number;
  readonly endT: number;
  readonly accentHex: string;
}

export const RUNNER_ZONES: readonly RunnerZoneBand[] = [
  { id: "command-nexus", label: "Command Nexus", index: 0, startT: 0.0, endT: 0.2, accentHex: "#38bdf8" },
  { id: "career-odyssey", label: "Career Odyssey", index: 1, startT: 0.2, endT: 0.4, accentHex: "#f59e0b" },
  { id: "repo-archipelago", label: "Repo Archipelago", index: 2, startT: 0.4, endT: 0.6, accentHex: "#22d3ee" },
  { id: "skill-forge", label: "Skill Forge", index: 3, startT: 0.6, endT: 0.8, accentHex: "#34d399" },
  { id: "future-horizon", label: "Future Horizon", index: 4, startT: 0.8, endT: 1.0, accentHex: "#5eead4" },
] as const;

/**
 * Elevated 3D sky-bridge control waypoints connecting:
 * Command Nexus (0, 14) -> Career Odyssey (-24, 24) -> Repo Archipelago (sky-ring r~55m)
 * -> Skill Forge (40, 0) -> Future Horizon (0, -44).
 * Stays cleanly inside WORLD_BOUND (170m) with zero self-intersections.
 */
export const RUNNER_SPLINE_WAYPOINTS: readonly Vec3[] = [
  { x: 0, y: 2.4, z: 14 },
  { x: -14, y: 3.8, z: 22 },
  { x: -28, y: 5.4, z: 28 },
  { x: -34, y: 7.2, z: 48 },
  { x: 0, y: 8.8, z: 56 },
  { x: 34, y: 9.2, z: 38 },
  { x: 42, y: 7.2, z: 4 },
  { x: 28, y: 8.2, z: -30 },
  { x: 0, y: 9.8, z: -44 },
] as const;

export interface RunnerSplineSample {
  readonly t: number;
  readonly distanceMeters: number;
  readonly position: Vec3;
  readonly forward: Vec3;
  readonly right: Vec3;
  readonly up: Vec3;
  readonly yaw: number;
  readonly pitch: number;
  readonly zoneId: RunnerZoneId;
  readonly zoneLabel: RunnerZoneLabel;
  readonly zoneIndex: number;
  readonly zoneAccent: string;
}

export interface RunnerObstacle {
  readonly id: string;
  readonly kind: RunnerObstacleKind;
  readonly distance: number;
  readonly t: number;
  readonly lane: RunnerLane;
  readonly bottomY: number;
  readonly topY: number;
  readonly halfLength: number;
  readonly hit: boolean;
  readonly cleared: boolean;
}

export interface RunnerOrb {
  readonly id: string;
  readonly distance: number;
  readonly t: number;
  readonly lane: RunnerLane;
  readonly altitude: number;
  readonly xpValue: number;
  readonly collected: boolean;
}

export interface RunnerInput {
  readonly laneDelta?: -1 | 0 | 1;
  readonly moveLeft?: boolean;
  readonly moveRight?: boolean;
  readonly jump?: boolean;
  readonly slide?: boolean;
}

export interface RunnerRunSummary {
  readonly score: number;
  readonly highScore: number;
  readonly isNewHighScore: boolean;
  readonly distanceMeters: number;
  readonly orbsCollected: number;
  readonly maxCombo: number;
  readonly checkpointsReached: readonly RunnerZoneId[];
  readonly stumbles: number;
  readonly elapsedSeconds: number;
  readonly completionReason: RunnerCompletionReason;
}

export interface RunnerState {
  readonly active: boolean;
  readonly status: RunnerStatus;
  readonly seed: number;
  readonly distanceMeters: number;
  readonly totalLength: number;
  readonly t: number;
  readonly speed: number;
  readonly lane: RunnerLane;
  readonly lanePosition: number;
  readonly laneVelocity: number;
  readonly lateralOffset: number;
  readonly bankAngle: number;
  readonly y: number;
  readonly vy: number;
  readonly grounded: boolean;
  readonly coyoteTimer: number;
  readonly gliding: boolean;
  readonly glideTimer: number;
  readonly slideTimer: number;
  readonly slideQueued: boolean;
  readonly stumbleTimer: number;
  readonly invulnerableTimer: number;
  readonly shields: number;
  readonly maxShields: number;
  readonly stumbles: number;
  readonly elapsedSeconds: number;
  readonly distanceScore: number;
  readonly orbScore: number;
  readonly checkpointScore: number;
  readonly finishBonus: number;
  readonly score: number;
  readonly highScore: number;
  readonly orbsCollected: number;
  readonly combo: number;
  readonly maxCombo: number;
  readonly comboMultiplier: number;
  readonly currentZoneId: RunnerZoneId;
  readonly currentZoneLabel: RunnerZoneLabel;
  readonly currentZoneIndex: number;
  readonly checkpointsReached: readonly RunnerZoneId[];
  readonly obstacles: readonly RunnerObstacle[];
  readonly orbs: readonly RunnerOrb[];
  readonly worldPosition: Vec3;
  readonly yaw: number;
  readonly lastEvent: RunnerEventKind;
  readonly summary: RunnerRunSummary | null;
}

export interface RunnerSwipeAnalysis {
  readonly direction: RunnerSwipeDirection | null;
  readonly distancePx: number;
  readonly velocityPxPerMs: number;
  readonly accepted: boolean;
  readonly reason: "ok" | "invalid-input" | "below-threshold" | "too-slow" | "too-long";
}

export interface RunnerDrawCallLayer {
  readonly name: "skywayDeck" | "obstacles" | "xpOrbs" | "checkpoints";
  readonly drawCalls: number;
  readonly instances: number;
}

export interface RunnerDrawCallCounts {
  readonly skywaySegments: number;
  readonly obstacles: number;
  readonly orbs: number;
  readonly checkpoints: number;
}

export interface RunnerDrawCallBudget {
  readonly active: boolean;
  readonly maxDrawCalls: number;
  readonly totalDrawCalls: number;
  readonly totalInstances: number;
  readonly withinBudget: boolean;
  readonly layers: readonly RunnerDrawCallLayer[];
}

export interface CreateRunnerStateOptions {
  readonly active?: boolean;
  readonly seed?: number;
  readonly highScore?: number;
  readonly initialShields?: number;
  readonly obstacles?: readonly RunnerObstacle[];
  readonly orbs?: readonly RunnerOrb[];
}

function clamp(value: number, min: number, max: number): number {
  if (!Number.isFinite(value)) return min;
  return Math.min(max, Math.max(min, value));
}

function round4(value: number): number {
  const r = Math.round(value * 10000) / 10000;
  return r === 0 ? 0 : r;
}

function normalize3(v: Vec3): Vec3 {
  const len = Math.hypot(v.x, v.y, v.z);
  if (len < 1e-8) return { x: 0, y: 0, z: -1 };
  return { x: v.x / len, y: v.y / len, z: v.z / len };
}

function cross3(a: Vec3, b: Vec3): Vec3 {
  return {
    x: a.y * b.z - a.z * b.y,
    y: a.z * b.x - a.x * b.z,
    z: a.x * b.y - a.y * b.x,
  };
}

function sub3(a: Vec3, b: Vec3): Vec3 {
  return { x: a.x - b.x, y: a.y - b.y, z: a.z - b.z };
}

function add3(a: Vec3, b: Vec3): Vec3 {
  return { x: a.x + b.x, y: a.y + b.y, z: a.z + b.z };
}

function catmullRomPoint(p0: Vec3, p1: Vec3, p2: Vec3, p3: Vec3, u: number): Vec3 {
  const u2 = u * u;
  const u3 = u2 * u;
  return {
    x:
      0.5 *
      (2 * p1.x +
        (-p0.x + p2.x) * u +
        (2 * p0.x - 5 * p1.x + 4 * p2.x - p3.x) * u2 +
        (-p0.x + 3 * p1.x - 3 * p2.x + p3.x) * u3),
    y:
      0.5 *
      (2 * p1.y +
        (-p0.y + p2.y) * u +
        (2 * p0.y - 5 * p1.y + 4 * p2.y - p3.y) * u2 +
        (-p0.y + 3 * p1.y - 3 * p2.y + p3.y) * u3),
    z:
      0.5 *
      (2 * p1.z +
        (-p0.z + p2.z) * u +
        (2 * p0.z - 5 * p1.z + 4 * p2.z - p3.z) * u2 +
        (-p0.z + 3 * p1.z - 3 * p2.z + p3.z) * u3),
  };
}

function catmullRomTangent(p0: Vec3, p1: Vec3, p2: Vec3, p3: Vec3, u: number): Vec3 {
  const u2 = u * u;
  return {
    x:
      0.5 *
      ((-p0.x + p2.x) +
        2 * (2 * p0.x - 5 * p1.x + 4 * p2.x - p3.x) * u +
        3 * (-p0.x + 3 * p1.x - 3 * p2.x + p3.x) * u2),
    y:
      0.5 *
      ((-p0.y + p2.y) +
        2 * (2 * p0.y - 5 * p1.y + 4 * p2.y - p3.y) * u +
        3 * (-p0.y + 3 * p1.y - 3 * p2.y + p3.y) * u2),
    z:
      0.5 *
      ((-p0.z + p2.z) +
        2 * (2 * p0.z - 5 * p1.z + 4 * p2.z - p3.z) * u +
        3 * (-p0.z + 3 * p1.z - 3 * p2.z + p3.z) * u2),
  };
}

// Phantom endpoint extensions ensure C1-smooth tangents at t=0 and t=1.
const EXTENDED_WAYPOINTS: readonly Vec3[] = (() => {
  const pts = RUNNER_SPLINE_WAYPOINTS;
  const first = add3(pts[0], sub3(pts[0], pts[1]));
  const last = add3(pts[pts.length - 1], sub3(pts[pts.length - 1], pts[pts.length - 2]));
  return [first, ...pts, last];
})();

function evaluateRawSpline(t: number): { readonly position: Vec3; readonly tangent: Vec3 } {
  const clampedT = clamp(t, 0, 1);
  const segmentCount = RUNNER_SPLINE_WAYPOINTS.length - 1;
  const scaled = clampedT * segmentCount;
  const segIdx = Math.min(segmentCount - 1, Math.floor(scaled));
  const localU = scaled - segIdx;

  const p0 = EXTENDED_WAYPOINTS[segIdx];
  const p1 = EXTENDED_WAYPOINTS[segIdx + 1];
  const p2 = EXTENDED_WAYPOINTS[segIdx + 2];
  const p3 = EXTENDED_WAYPOINTS[segIdx + 3];

  return {
    position: catmullRomPoint(p0, p1, p2, p3, localU),
    tangent: catmullRomTangent(p0, p1, p2, p3, localU),
  };
}

// Deterministic arc-length lookup table for constant-speed travel along the spline.
const ARC_TABLE_STEPS = 240;
const ARC_LENGTH_TABLE: readonly number[] = (() => {
  const table: number[] = [0];
  let prev = evaluateRawSpline(0).position;
  let total = 0;
  for (let i = 1; i <= ARC_TABLE_STEPS; i++) {
    const curr = evaluateRawSpline(i / ARC_TABLE_STEPS).position;
    total += Math.hypot(curr.x - prev.x, curr.y - prev.y, curr.z - prev.z);
    table.push(total);
    prev = curr;
  }
  return table;
})();

/** Exact deterministic total arc length (metres) of the 5-zone spline skyway. */
export const RUNNER_SPLINE_TOTAL_LENGTH = round4(ARC_LENGTH_TABLE[ARC_LENGTH_TABLE.length - 1]);

/** Convert normalized spline parameter `t` in [0, 1] into arc-length distance (metres). */
export function splineTToDistance(t: number): number {
  const clamped = clamp(t, 0, 1);
  const scaled = clamped * ARC_TABLE_STEPS;
  const idx = Math.min(ARC_TABLE_STEPS - 1, Math.floor(scaled));
  const frac = scaled - idx;
  const d0 = ARC_LENGTH_TABLE[idx];
  const d1 = ARC_LENGTH_TABLE[idx + 1];
  return round4(d0 + (d1 - d0) * frac);
}

/** Convert arc-length distance (metres) into normalized spline parameter `t` in [0, 1]. */
export function distanceToSplineT(distanceMeters: number): number {
  const clamped = clamp(distanceMeters, 0, RUNNER_SPLINE_TOTAL_LENGTH);
  if (clamped <= 0) return 0;
  if (clamped >= RUNNER_SPLINE_TOTAL_LENGTH) return 1;

  let lo = 0;
  let hi = ARC_TABLE_STEPS;
  while (lo + 1 < hi) {
    const mid = (lo + hi) >> 1;
    if (ARC_LENGTH_TABLE[mid] <= clamped) lo = mid;
    else hi = mid;
  }
  const d0 = ARC_LENGTH_TABLE[lo];
  const d1 = ARC_LENGTH_TABLE[hi];
  const span = Math.max(1e-8, d1 - d0);
  const frac = (clamped - d0) / span;
  return clamp((lo + frac) / ARC_TABLE_STEPS, 0, 1);
}

/** Resolve the zone band for normalized parameter `t` in [0, 1]. */
export function zoneForSplineT(t: number): RunnerZoneBand {
  const clamped = clamp(t, 0, 1);
  for (let i = 0; i < RUNNER_ZONES.length; i++) {
    const zone = RUNNER_ZONES[i];
    if (clamped < zone.endT || i === RUNNER_ZONES.length - 1) {
      return zone;
    }
  }
  return RUNNER_ZONES[RUNNER_ZONES.length - 1];
}

const WORLD_UP: Vec3 = { x: 0, y: 1, z: 0 };

/**
 * Deterministic spline evaluator returning world position, unit forward tangent,
 * unit right normal, unit up normal, yaw/pitch, and active zone label.
 */
export function sampleRunnerSpline(t: number): RunnerSplineSample {
  const clampedT = clamp(t, 0, 1);
  const { position, tangent } = evaluateRawSpline(clampedT);
  const forward = normalize3(tangent);
  const rightRaw = cross3(forward, WORLD_UP);
  const right =
    Math.hypot(rightRaw.x, rightRaw.y, rightRaw.z) > 1e-6
      ? normalize3(rightRaw)
      : { x: 1, y: 0, z: 0 };
  const up = normalize3(cross3(right, forward));
  const yaw = Math.atan2(forward.x, forward.z);
  const pitch = Math.asin(clamp(forward.y, -1, 1));
  const zone = zoneForSplineT(clampedT);

  return {
    t: round4(clampedT),
    distanceMeters: splineTToDistance(clampedT),
    position: { x: round4(position.x), y: round4(position.y), z: round4(position.z) },
    forward: { x: round4(forward.x), y: round4(forward.y), z: round4(forward.z) },
    right: { x: round4(right.x), y: round4(right.y), z: round4(right.z) },
    up: { x: round4(up.x), y: round4(up.y), z: round4(up.z) },
    yaw: round4(yaw),
    pitch: round4(pitch),
    zoneId: zone.id,
    zoneLabel: zone.label,
    zoneIndex: zone.index,
    zoneAccent: zone.accentHex,
  };
}

/** Sample world-space position for a continuous lane offset (`-1..1`) and vertical altitude above deck. */
export function sampleRunnerLanePosition(t: number, lanePosition: number, altitude = 0): Vec3 {
  const sample = sampleRunnerSpline(t);
  const lateralMeters = lanePosition * RUNNER_LANE_WIDTH;
  return {
    x: round4(sample.position.x + sample.right.x * lateralMeters + sample.up.x * altitude),
    y: round4(sample.position.y + sample.right.y * lateralMeters + sample.up.y * altitude),
    z: round4(sample.position.z + sample.right.z * lateralMeters + sample.up.z * altitude),
  };
}

/** Clamp an integer lane index strictly into `-1 | 0 | 1`. */
export function clampRunnerLane(lane: number): RunnerLane {
  if (lane <= -1) return -1;
  if (lane >= 1) return 1;
  return 0;
}

/** Compute combo multiplier from consecutive collected XP orb count (1.0x up to 4.0x). */
export function computeComboMultiplier(combo: number): number {
  const safeCombo = Math.max(0, Math.floor(combo));
  const steps = Math.floor(safeCombo / 3);
  return Math.min(RUNNER_MAX_COMBO_MULTIPLIER, 1 + steps * 0.5);
}

/** Mulberry32 deterministic 32-bit PRNG for repeatable obstacle & XP-orb layouts. */
function createSeededRng(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const OBSTACLE_SPECS: Readonly<
  Record<RunnerObstacleKind, { readonly bottomY: number; readonly topY: number; readonly halfLength: number }>
> = {
  "low-hurdle": { bottomY: 0, topY: 0.92, halfLength: 0.65 },
  "overhead-beam": { bottomY: 1.08, topY: 2.35, halfLength: 0.75 },
  barrier: { bottomY: 0, topY: 2.35, halfLength: 0.85 },
};

/**
 * Deterministic seeded spawner producing solvable obstacle waves and XP orb lines along the spline.
 * Guarantee: every wave leaves at least one lane free of impassable barriers.
 */
export function generateRunnerTrack(seed = RUNNER_DEFAULT_SEED): {
  readonly obstacles: readonly RunnerObstacle[];
  readonly orbs: readonly RunnerOrb[];
} {
  const rng = createSeededRng(seed);
  const obstacles: RunnerObstacle[] = [];
  const orbs: RunnerOrb[] = [];

  const kinds: readonly RunnerObstacleKind[] = ["low-hurdle", "overhead-beam", "barrier"];
  let obsIdx = 0;
  let orbIdx = 0;
  let cursor = 22;
  const maxCursor = RUNNER_SPLINE_TOTAL_LENGTH - 16;

  while (cursor < maxCursor) {
    // Pick 1 guaranteed safe/open lane for orbs and lane-change relief.
    const safeLaneIndex = Math.floor(rng() * 3);
    const safeLane = RUNNER_LANES[safeLaneIndex];
    const remainingLanes = RUNNER_LANES.filter((l) => l !== safeLane);

    // Spawn 1 or 2 obstacles in the non-safe lanes (guarantees solvability: max 2 barriers at any distance).
    const obstacleCount = rng() < 0.58 ? 2 : 1;
    const waveT = distanceToSplineT(cursor);

    for (let i = 0; i < obstacleCount; i++) {
      const lane = remainingLanes[i];
      const kind = kinds[Math.floor(rng() * kinds.length)];
      const spec = OBSTACLE_SPECS[kind];
      obstacles.push({
        id: `obs-${++obsIdx}`,
        kind,
        distance: round4(cursor),
        t: round4(waveT),
        lane,
        bottomY: spec.bottomY,
        topY: spec.topY,
        halfLength: spec.halfLength,
        hit: false,
        cleared: false,
      });

      // Place a high-altitude bonus XP orb above every low-hurdle to reward clean jumps!
      if (kind === "low-hurdle") {
        orbs.push({
          id: `orb-${++orbIdx}`,
          distance: round4(cursor),
          t: round4(waveT),
          lane,
          altitude: 1.55,
          xpValue: 25,
          collected: false,
        });
      }
    }

    // Spawn a ribbon of 3 standard XP orbs along the open lane leading through the wave.
    for (let k = -1; k <= 1; k++) {
      const orbDist = cursor + k * 2.6;
      if (orbDist > 12 && orbDist < RUNNER_SPLINE_TOTAL_LENGTH - 8) {
        orbs.push({
          id: `orb-${++orbIdx}`,
          distance: round4(orbDist),
          t: round4(distanceToSplineT(orbDist)),
          lane: safeLane,
          altitude: 0.75,
          xpValue: 10,
          collected: false,
        });
      }
    }

    // Advance by 14m..19m deterministically.
    cursor += 14 + rng() * 5;
  }

  return { obstacles, orbs };
}

/** Create a clean initial runner state (active or idle). */
export function createRunnerState(options: CreateRunnerStateOptions = {}): RunnerState {
  const active = options.active ?? true;
  const seed = options.seed ?? RUNNER_DEFAULT_SEED;
  const highScore = Math.max(0, Math.floor(options.highScore ?? 0));
  const maxShields = Math.max(0, Math.floor(options.initialShields ?? RUNNER_INITIAL_SHIELDS));
  const track =
    options.obstacles && options.orbs
      ? { obstacles: options.obstacles, orbs: options.orbs }
      : generateRunnerTrack(seed);
  const startSample = sampleRunnerSpline(0);

  return {
    active,
    status: active ? "running" : "idle",
    seed,
    distanceMeters: 0,
    totalLength: RUNNER_SPLINE_TOTAL_LENGTH,
    t: 0,
    speed: RUNNER_BASE_SPEED,
    lane: 0,
    lanePosition: 0,
    laneVelocity: 0,
    lateralOffset: 0,
    bankAngle: 0,
    y: 0,
    vy: 0,
    grounded: true,
    coyoteTimer: RUNNER_COYOTE_TIME_S,
    gliding: false,
    glideTimer: 0,
    slideTimer: 0,
    slideQueued: false,
    stumbleTimer: 0,
    invulnerableTimer: 0,
    shields: maxShields,
    maxShields,
    stumbles: 0,
    elapsedSeconds: 0,
    distanceScore: 0,
    orbScore: 0,
    checkpointScore: 0,
    finishBonus: 0,
    score: 0,
    highScore,
    orbsCollected: 0,
    combo: 0,
    maxCombo: 0,
    comboMultiplier: 1,
    currentZoneId: startSample.zoneId,
    currentZoneLabel: startSample.zoneLabel,
    currentZoneIndex: startSample.zoneIndex,
    checkpointsReached: [startSample.zoneId],
    obstacles: track.obstacles,
    orbs: track.orbs,
    worldPosition: startSample.position,
    yaw: startSample.yaw,
    lastEvent: "none",
    summary: null,
  };
}

function buildRunSummary(
  state: {
    score: number;
    previousHighScore: number;
    distanceMeters: number;
    orbsCollected: number;
    maxCombo: number;
    checkpointsReached: readonly RunnerZoneId[];
    stumbles: number;
    elapsedSeconds: number;
  },
  reason: RunnerCompletionReason,
): RunnerRunSummary {
  const highScore = Math.max(state.previousHighScore, state.score);
  return {
    score: state.score,
    highScore,
    isNewHighScore: state.score > state.previousHighScore && state.score > 0,
    distanceMeters: round4(state.distanceMeters),
    orbsCollected: state.orbsCollected,
    maxCombo: state.maxCombo,
    checkpointsReached: [...state.checkpointsReached],
    stumbles: state.stumbles,
    elapsedSeconds: round4(state.elapsedSeconds),
    completionReason: reason,
  };
}

/**
 * Pure fixed-timestep runner integrator & state machine (`AGENTS.md R13`).
 * Integrates lane switching (critically damped < 140ms), jump + gravity + coyote time + Light-Wings glide,
 * slide/duck, obstacle collision (stumble/shield or run-complete), XP orb combo scoring, and zone checkpoints.
 */
export function stepRunner(
  state: RunnerState,
  input: RunnerInput = {},
  dt = RUNNER_FIXED_DT,
): RunnerState {
  if (!state.active || state.status !== "running") {
    return state;
  }

  const clampedDt = clamp(dt, 0, RUNNER_MAX_FRAME_DT);

  // Extract discrete one-shot inputs (applied on the start of this step, never duplicated across substeps).
  let laneDelta = input.laneDelta ?? 0;
  if (laneDelta === 0) {
    if (input.moveLeft && !input.moveRight) laneDelta = -1;
    else if (input.moveRight && !input.moveLeft) laneDelta = 1;
  }
  const jumpPressed = Boolean(input.jump);
  const slidePressed = Boolean(input.slide);

  let lane: RunnerLane = state.lane;
  let lanePosition = state.lanePosition;
  let laneVelocity = state.laneVelocity;
  let y = state.y;
  let vy = state.vy;
  let grounded = state.grounded;
  let coyoteTimer = state.coyoteTimer;
  let gliding = state.gliding;
  let glideTimer = state.glideTimer;
  let slideTimer = state.slideTimer;
  let slideQueued = state.slideQueued;
  let stumbleTimer = state.stumbleTimer;
  let invulnerableTimer = state.invulnerableTimer;
  let shields = state.shields;
  let stumbles = state.stumbles;
  let distanceMeters = state.distanceMeters;
  let speed = state.speed;
  let elapsedSeconds = state.elapsedSeconds;
  let orbScore = state.orbScore;
  let checkpointScore = state.checkpointScore;
  let finishBonus = state.finishBonus;
  let orbsCollected = state.orbsCollected;
  let combo = state.combo;
  let maxCombo = state.maxCombo;
  let comboMultiplier = state.comboMultiplier;
  let currentZoneId = state.currentZoneId;
  let currentZoneLabel = state.currentZoneLabel;
  let currentZoneIndex = state.currentZoneIndex;
  const checkpointsReached = [...state.checkpointsReached];
  let lastEvent: RunnerEventKind = "none";
  let status: RunnerStatus = state.status;
  let summary: RunnerRunSummary | null = state.summary;

  let obstaclesMutated = false;
  let obstaclesList = state.obstacles as RunnerObstacle[];
  let orbsMutated = false;
  let orbsList = state.orbs as RunnerOrb[];

  // Apply discrete lane switch with strict [-1, 0, 1] clamping.
  if (laneDelta !== 0) {
    const nextLane = clampRunnerLane(lane + laneDelta);
    if (nextLane !== lane) {
      lane = nextLane;
      lastEvent = "lane";
    }
  }

  // Apply jump (grounded or within coyote time) or Light-Wings glide (mid-air second jump).
  if (jumpPressed) {
    if (grounded || coyoteTimer > 0) {
      vy = RUNNER_JUMP_VELOCITY;
      grounded = false;
      coyoteTimer = 0;
      gliding = false;
      glideTimer = 0;
      slideTimer = 0;
      slideQueued = false;
      lastEvent = "jump";
    } else if (!gliding && y > 0.3 && vy < 4.5) {
      gliding = true;
      glideTimer = RUNNER_GLIDE_DURATION_S;
      vy = Math.max(vy, -1.2);
      lastEvent = "glide";
    }
  }

  // Apply slide/duck (grounded -> immediate slide; airborne -> fast-fall + queued landing slide).
  if (slidePressed) {
    gliding = false;
    glideTimer = 0;
    if (grounded) {
      slideTimer = RUNNER_SLIDE_DURATION_S;
      slideQueued = false;
      lastEvent = "slide";
    } else {
      vy = Math.min(vy, RUNNER_FAST_FALL_VELOCITY);
      slideQueued = true;
      lastEvent = "slide";
    }
  }

  // Split dt into deterministic fixed substeps.
  const substepCount = clampedDt > 0 ? Math.max(1, Math.ceil(clampedDt / RUNNER_FIXED_DT)) : 0;
  const subDt = substepCount > 0 ? clampedDt / substepCount : 0;

  for (let stepIdx = 0; stepIdx < substepCount; stepIdx++) {
    if (status !== "running") break;

    elapsedSeconds += subDt;

    // Timers
    if (stumbleTimer > 0) stumbleTimer = Math.max(0, stumbleTimer - subDt);
    if (invulnerableTimer > 0) invulnerableTimer = Math.max(0, invulnerableTimer - subDt);
    if (slideTimer > 0) slideTimer = Math.max(0, slideTimer - subDt);

    // Critically-damped spring toward target lane (-1 | 0 | 1):
    // Exact analytical step prevents overshoot and settles >95% within < 140ms.
    const displacement = lanePosition - lane;
    const exp = Math.exp(-RUNNER_LANE_SPRING_OMEGA * subDt);
    const temp = (laneVelocity + RUNNER_LANE_SPRING_OMEGA * displacement) * subDt;
    laneVelocity = (laneVelocity - RUNNER_LANE_SPRING_OMEGA * temp) * exp;
    lanePosition = lane + (displacement + temp) * exp;
    if (Math.abs(lanePosition - lane) < 1e-4 && Math.abs(laneVelocity) < 1e-4) {
      lanePosition = lane;
      laneVelocity = 0;
    }

    // Vertical physics (jump / glide / gravity / landing)
    if (!grounded) {
      if (coyoteTimer > 0) {
        coyoteTimer = Math.max(0, coyoteTimer - subDt);
      }
      if (gliding) {
        glideTimer = Math.max(0, glideTimer - subDt);
        if (glideTimer <= 0) {
          gliding = false;
        }
      }
      const g = gliding ? RUNNER_GLIDE_GRAVITY : RUNNER_GRAVITY;
      vy -= g * subDt;
      y += vy * subDt;
      if (y <= 0) {
        y = 0;
        vy = 0;
        grounded = true;
        coyoteTimer = RUNNER_COYOTE_TIME_S;
        gliding = false;
        glideTimer = 0;
        if (slideQueued) {
          slideTimer = RUNNER_SLIDE_DURATION_S;
          slideQueued = false;
        }
      }
    } else {
      coyoteTimer = RUNNER_COYOTE_TIME_S;
    }

    // Forward speed ramps smoothly with distance (slightly slowed during stumble recovery).
    const targetSpeed = clamp(
      RUNNER_BASE_SPEED + distanceMeters * RUNNER_SPEED_RAMP_PER_METER,
      RUNNER_MIN_SPEED,
      RUNNER_MAX_SPEED,
    );
    const effectiveTargetSpeed = stumbleTimer > 0 ? Math.max(RUNNER_MIN_SPEED, targetSpeed * 0.72) : targetSpeed;
    speed += (effectiveTargetSpeed - speed) * Math.min(1, subDt * 4.5);

    distanceMeters = Math.min(state.totalLength, distanceMeters + speed * subDt);

    const playerHeight = slideTimer > 0 ? RUNNER_PLAYER_SLIDE_HEIGHT : RUNNER_PLAYER_STAND_HEIGHT;
    const playerBottom = y;
    const playerTop = y + playerHeight;
    const playerMidY = y + playerHeight * 0.5;

    // XP Orb pickups
    for (let i = 0; i < orbsList.length; i++) {
      const orb = orbsList[i];
      if (orb.collected) continue;
      if (Math.abs(orb.distance - distanceMeters) > 1.25) continue;
      if (Math.abs(lanePosition - orb.lane) > 0.55) continue;
      if (Math.abs(playerMidY - orb.altitude) > 1.15) continue;

      if (!orbsMutated) {
        orbsList = [...orbsList];
        orbsMutated = true;
      }
      orbsList[i] = { ...orb, collected: true };
      orbsCollected += 1;
      combo += 1;
      if (combo > maxCombo) maxCombo = combo;
      comboMultiplier = computeComboMultiplier(combo);
      orbScore += Math.round(orb.xpValue * comboMultiplier);
      lastEvent = "orb";
    }

    // Obstacle collision & clearance checks
    for (let i = 0; i < obstaclesList.length; i++) {
      const obs = obstaclesList[i];
      if (obs.hit || obs.cleared) continue;

      if (distanceMeters > obs.distance + obs.halfLength + 0.45) {
        if (!obstaclesMutated) {
          obstaclesList = [...obstaclesList];
          obstaclesMutated = true;
        }
        obstaclesList[i] = { ...obs, cleared: true };
        continue;
      }

      const inLongitudinalRange = Math.abs(obs.distance - distanceMeters) <= obs.halfLength + 0.35;
      if (!inLongitudinalRange) continue;

      const inLane = Math.abs(lanePosition - obs.lane) < 0.42;
      if (!inLane) continue;

      const verticalOverlap = playerBottom < obs.topY - 0.08 && playerTop > obs.bottomY + 0.08;
      if (!verticalOverlap) continue;

      if (!obstaclesMutated) {
        obstaclesList = [...obstaclesList];
        obstaclesMutated = true;
      }
      obstaclesList[i] = { ...obs, hit: true };

      if (invulnerableTimer > 0) continue;

      // Reset combo on impact
      combo = 0;
      comboMultiplier = 1;
      stumbles += 1;

      if (shields > 0) {
        shields -= 1;
        stumbleTimer = RUNNER_STUMBLE_DURATION_S;
        invulnerableTimer = RUNNER_INVULNERABLE_DURATION_S;
        speed = Math.max(RUNNER_MIN_SPEED, speed * 0.72);
        lastEvent = "stumble";
      } else {
        const distanceScore = Math.floor(distanceMeters * RUNNER_DISTANCE_SCORE_RATE);
        const totalScore = distanceScore + orbScore + checkpointScore + finishBonus;
        status = "completed";
        lastEvent = "collision";
        summary = buildRunSummary(
          {
            score: totalScore,
            previousHighScore: state.highScore,
            distanceMeters,
            orbsCollected,
            maxCombo,
            checkpointsReached,
            stumbles,
            elapsedSeconds,
          },
          "collision",
        );
        break;
      }
    }

    if (status !== "running") break;

    // Zone checkpoint progression
    const stepT = distanceToSplineT(distanceMeters);
    const stepZone = zoneForSplineT(stepT);
    if (stepZone.index > currentZoneIndex) {
      for (let z = currentZoneIndex + 1; z <= stepZone.index; z++) {
        const band = RUNNER_ZONES[z];
        if (!checkpointsReached.includes(band.id)) {
          checkpointsReached.push(band.id);
          checkpointScore += RUNNER_CHECKPOINT_BONUS;
        }
      }
      currentZoneId = stepZone.id;
      currentZoneLabel = stepZone.label;
      currentZoneIndex = stepZone.index;
      lastEvent = "checkpoint";
    }

    // Track completion at Future Horizon
    if (distanceMeters >= state.totalLength) {
      distanceMeters = state.totalLength;
      finishBonus = RUNNER_FINISH_BONUS;
      const distanceScore = Math.floor(distanceMeters * RUNNER_DISTANCE_SCORE_RATE);
      const totalScore = distanceScore + orbScore + checkpointScore + finishBonus;
      status = "completed";
      lastEvent = "finish";
      summary = buildRunSummary(
        {
          score: totalScore,
          previousHighScore: state.highScore,
          distanceMeters,
          orbsCollected,
          maxCombo,
          checkpointsReached,
          stumbles,
          elapsedSeconds,
        },
        "finished",
      );
      break;
    }
  }

  const nextT = distanceToSplineT(distanceMeters);
  const sample = sampleRunnerSpline(nextT);
  const worldPosition = sampleRunnerLanePosition(nextT, lanePosition, y);
  const distanceScore = Math.floor(distanceMeters * RUNNER_DISTANCE_SCORE_RATE);
  const score = distanceScore + orbScore + checkpointScore + finishBonus;
  const highScore = Math.max(state.highScore, score);
  const bankAngle = round4(clamp(-laneVelocity * 0.045, -RUNNER_MAX_BANK_RAD, RUNNER_MAX_BANK_RAD));

  return {
    ...state,
    status,
    distanceMeters: round4(distanceMeters),
    t: round4(nextT),
    speed: round4(speed),
    lane,
    lanePosition: round4(lanePosition),
    laneVelocity: round4(laneVelocity),
    lateralOffset: round4(lanePosition * RUNNER_LANE_WIDTH),
    bankAngle,
    y: round4(y),
    vy: round4(vy),
    grounded,
    coyoteTimer: round4(coyoteTimer),
    gliding,
    glideTimer: round4(glideTimer),
    slideTimer: round4(slideTimer),
    slideQueued,
    stumbleTimer: round4(stumbleTimer),
    invulnerableTimer: round4(invulnerableTimer),
    shields,
    stumbles,
    elapsedSeconds: round4(elapsedSeconds),
    distanceScore,
    orbScore,
    checkpointScore,
    finishBonus,
    score,
    highScore,
    orbsCollected,
    combo,
    maxCombo,
    comboMultiplier,
    currentZoneId,
    currentZoneLabel,
    currentZoneIndex,
    checkpointsReached,
    obstacles: obstaclesList,
    orbs: orbsList,
    worldPosition,
    yaw: sample.yaw,
    lastEvent,
    summary,
  };
}

/**
 * Detailed swipe analyzer checking distance threshold (>= 28px), duration ceiling (<= 600ms),
 * and minimum swipe velocity (>= 0.12 px/ms). Screen coordinates: +dx right, +dy down.
 */
export function analyzeRunnerSwipe(dx: number, dy: number, elapsedMs: number): RunnerSwipeAnalysis {
  if (!Number.isFinite(dx) || !Number.isFinite(dy) || !Number.isFinite(elapsedMs) || elapsedMs <= 0) {
    return {
      direction: null,
      distancePx: 0,
      velocityPxPerMs: 0,
      accepted: false,
      reason: "invalid-input",
    };
  }

  const distancePx = Math.hypot(dx, dy);
  const velocityPxPerMs = distancePx / elapsedMs;

  if (distancePx < RUNNER_SWIPE_MIN_DISTANCE_PX) {
    return {
      direction: null,
      distancePx: round4(distancePx),
      velocityPxPerMs: round4(velocityPxPerMs),
      accepted: false,
      reason: "below-threshold",
    };
  }

  if (elapsedMs > RUNNER_SWIPE_MAX_DURATION_MS) {
    return {
      direction: null,
      distancePx: round4(distancePx),
      velocityPxPerMs: round4(velocityPxPerMs),
      accepted: false,
      reason: "too-long",
    };
  }

  if (velocityPxPerMs < RUNNER_SWIPE_MIN_VELOCITY_PX_PER_MS) {
    return {
      direction: null,
      distancePx: round4(distancePx),
      velocityPxPerMs: round4(velocityPxPerMs),
      accepted: false,
      reason: "too-slow",
    };
  }

  const direction: RunnerSwipeDirection =
    Math.abs(dx) >= Math.abs(dy) ? (dx > 0 ? "right" : "left") : dy > 0 ? "down" : "up";

  return {
    direction,
    distancePx: round4(distancePx),
    velocityPxPerMs: round4(velocityPxPerMs),
    accepted: true,
    reason: "ok",
  };
}

/**
 * Pure 4-direction swipe gesture classifier (`Left`, `Right`, `Up`, `Down`) with distance
 * threshold (`>= 28px`) and velocity check (`>= 0.12 px/ms`). Returns `null` when rejected.
 */
export function classifyRunnerSwipe(
  dx: number,
  dy: number,
  elapsedMs: number,
): RunnerSwipeDirection | null {
  return analyzeRunnerSwipe(dx, dy, elapsedMs).direction;
}

/** Convert a classified swipe direction into a `RunnerInput`. */
export function runnerInputFromSwipe(direction: RunnerSwipeDirection): RunnerInput {
  switch (direction) {
    case "left":
      return { laneDelta: -1 };
    case "right":
      return { laneDelta: 1 };
    case "up":
      return { jump: true };
    case "down":
      return { slide: true };
  }
}

/** Map keyboard `event.code` or `event.key` to a `RunnerInput` (or `null` if unrelated). */
export function runnerInputFromKey(keyOrCode: string): RunnerInput | null {
  switch (keyOrCode) {
    case "ArrowLeft":
    case "KeyA":
    case "a":
    case "A":
      return { laneDelta: -1 };
    case "ArrowRight":
    case "KeyD":
    case "d":
    case "D":
      return { laneDelta: 1 };
    case "Space":
    case " ":
    case "ArrowUp":
    case "KeyW":
    case "w":
    case "W":
      return { jump: true };
    case "ArrowDown":
    case "KeyS":
    case "s":
    case "S":
      return { slide: true };
    default:
      return null;
  }
}

/** Human-readable lane name for HUD & accessibility announcements. */
export function runnerLaneLabel(lane: RunnerLane): "Left" | "Center" | "Right" {
  if (lane === -1) return "Left";
  if (lane === 1) return "Right";
  return "Center";
}

/**
 * Pure draw-call budget estimator proving strictly `<= 4` instanced draw calls when active
 * and `0` draw calls when inactive (`AGENTS.md R14`).
 */
export function estimateRunnerDrawCalls(
  active = true,
  counts: Partial<RunnerDrawCallCounts> = {},
): RunnerDrawCallBudget {
  if (!active) {
    const emptyLayers: RunnerDrawCallLayer[] = [
      { name: "skywayDeck", drawCalls: 0, instances: 0 },
      { name: "obstacles", drawCalls: 0, instances: 0 },
      { name: "xpOrbs", drawCalls: 0, instances: 0 },
      { name: "checkpoints", drawCalls: 0, instances: 0 },
    ];
    return {
      active: false,
      maxDrawCalls: RUNNER_MAX_DRAW_CALLS,
      totalDrawCalls: 0,
      totalInstances: 0,
      withinBudget: true,
      layers: emptyLayers,
    };
  }

  const skywaySegments = Math.max(0, Math.floor(counts.skywaySegments ?? RUNNER_DEFAULT_SKYWAY_SEGMENTS));
  const obstacleCount = Math.max(0, Math.floor(counts.obstacles ?? 1));
  const orbCount = Math.max(0, Math.floor(counts.orbs ?? 1));
  const checkpointCount = Math.max(0, Math.floor(counts.checkpoints ?? RUNNER_CHECKPOINT_GATE_T.length));

  const layers: RunnerDrawCallLayer[] = [
    { name: "skywayDeck", drawCalls: skywaySegments > 0 ? 1 : 0, instances: skywaySegments },
    { name: "obstacles", drawCalls: obstacleCount > 0 ? 1 : 0, instances: obstacleCount },
    { name: "xpOrbs", drawCalls: orbCount > 0 ? 1 : 0, instances: orbCount },
    { name: "checkpoints", drawCalls: checkpointCount > 0 ? 1 : 0, instances: checkpointCount },
  ];

  const totalDrawCalls = layers.reduce((sum, l) => sum + l.drawCalls, 0);
  const totalInstances = layers.reduce((sum, l) => sum + l.instances, 0);

  return {
    active: true,
    maxDrawCalls: RUNNER_MAX_DRAW_CALLS,
    totalDrawCalls,
    totalInstances,
    withinBudget: totalDrawCalls <= RUNNER_MAX_DRAW_CALLS,
    layers,
  };
}

/**
 * Pure non-React observable store (`useSyncExternalStore`-compatible) bridging
 * `<SplineRunner />`, `<RunnerHud />`, keyboard/touch inputs, and automated tests.
 */
export class RunnerStore {
  private state: RunnerState;
  private queuedLaneDelta = 0;
  private queuedJump = false;
  private queuedSlide = false;
  private readonly listeners = new Set<() => void>();

  constructor(initialOptions: CreateRunnerStateOptions = { active: false }) {
    this.state = createRunnerState(initialOptions);
  }

  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  };

  getSnapshot = (): RunnerState => this.state;

  private publish(next: RunnerState): void {
    if (next === this.state) return;
    this.state = next;
    for (const listener of this.listeners) {
      listener();
    }
  }

  private clearQueuedInputs(): void {
    this.queuedLaneDelta = 0;
    this.queuedJump = false;
    this.queuedSlide = false;
  }

  /** Enter Runner mode and begin a fresh run while preserving high score. */
  start(options: Omit<CreateRunnerStateOptions, "active"> = {}): RunnerState {
    this.clearQueuedInputs();
    const next = createRunnerState({
      ...options,
      active: true,
      highScore: Math.max(this.state.highScore, options.highScore ?? 0),
    });
    this.publish(next);
    return next;
  }

  /** Exit Runner mode back to Free-Roam while preserving high score. */
  stop(): RunnerState {
    this.clearQueuedInputs();
    if (!this.state.active && this.state.status === "idle") {
      return this.state;
    }
    const next = createRunnerState({
      active: false,
      seed: this.state.seed,
      highScore: this.state.highScore,
    });
    this.publish(next);
    return next;
  }

  /** Restart a new run immediately inside Runner mode. */
  restart(options: Omit<CreateRunnerStateOptions, "active"> = {}): RunnerState {
    return this.start(options);
  }

  /** Queue an input to be consumed on the next physics step (or apply discrete action immediately if stepping). */
  queueInput(input: RunnerInput): void {
    if (!this.state.active || this.state.status !== "running") return;
    let delta = input.laneDelta ?? 0;
    if (delta === 0) {
      if (input.moveLeft && !input.moveRight) delta = -1;
      else if (input.moveRight && !input.moveLeft) delta = 1;
    }
    this.queuedLaneDelta = clamp(this.queuedLaneDelta + delta, -2, 2);
    if (input.jump) this.queuedJump = true;
    if (input.slide) this.queuedSlide = true;
  }

  /** Apply an immediate discrete action (useful for button taps / swipe triggers with zero frame lag). */
  triggerAction(input: RunnerInput): RunnerState {
    if (!this.state.active || this.state.status !== "running") return this.state;
    const next = stepRunner(this.state, input, 0);
    this.publish(next);
    return next;
  }

  /** Classify a touch swipe and immediately trigger the corresponding lane/jump/slide action. */
  dispatchSwipe(dx: number, dy: number, elapsedMs: number): RunnerSwipeDirection | null {
    const dir = classifyRunnerSwipe(dx, dy, elapsedMs);
    if (!dir) return null;
    this.triggerAction(runnerInputFromSwipe(dir));
    return dir;
  }

  /** Map a keyboard key/code to a runner action when Runner mode is active. */
  handleKey(keyOrCode: string): boolean {
    if (!this.state.active || this.state.status !== "running") return false;
    const input = runnerInputFromKey(keyOrCode);
    if (!input) return false;
    this.triggerAction(input);
    return true;
  }

  /** Advance the physics simulation by `dt` seconds, consuming any queued inputs. */
  step(dt: number, extraInput?: RunnerInput): RunnerState {
    if (!this.state.active || this.state.status !== "running") return this.state;

    const laneDeltaRaw =
      this.queuedLaneDelta +
      (extraInput?.laneDelta ??
        (extraInput?.moveLeft && !extraInput?.moveRight
          ? -1
          : extraInput?.moveRight && !extraInput?.moveLeft
            ? 1
            : 0));
    const clampedLaneDelta: -1 | 0 | 1 = laneDeltaRaw < 0 ? -1 : laneDeltaRaw > 0 ? 1 : 0;

    const merged: RunnerInput = {
      laneDelta: clampedLaneDelta,
      jump: this.queuedJump || Boolean(extraInput?.jump),
      slide: this.queuedSlide || Boolean(extraInput?.slide),
    };
    this.clearQueuedInputs();

    const next = stepRunner(this.state, merged, dt);
    this.publish(next);
    return next;
  }

  /** Compute current exact draw-call budget for `<SplineRunner />`. */
  getDrawCallBudget(): RunnerDrawCallBudget {
    return estimateRunnerDrawCalls(this.state.active, {
      skywaySegments: RUNNER_DEFAULT_SKYWAY_SEGMENTS,
      obstacles: this.state.obstacles.length,
      orbs: this.state.orbs.length,
      checkpoints: RUNNER_CHECKPOINT_GATE_T.length,
    });
  }
}

export function createRunnerStore(options?: CreateRunnerStateOptions): RunnerStore {
  return new RunnerStore(options);
}

/** Shared singleton runner bridge store consumed by `<SplineRunner />`, `<RunnerHud />`, and tests. */
export const runnerStore = createRunnerStore({ active: false });
