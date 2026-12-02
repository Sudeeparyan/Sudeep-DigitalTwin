/**
 * React Three Fiber 3-lane Temple Run spline skyway renderer (SDT-MOB-002; AGENTS.md R13/R14).
 *
 * Renders strictly <= 4 instanced draw calls when active and 0 draw calls when inactive:
 *   1. `runner-skyway-deck`  — merged 3-lane glowing skyway deck + lane rail dividers
 *   2. `runner-obstacles`    — instanced low-hurdles, overhead-beams, and lane barriers
 *   3. `runner-xp-orbs`      — instanced spinning XP orbs (scaled to 0 when collected)
 *   4. `runner-checkpoints`  — instanced zone checkpoint & finish portal arches
 */
import { useFrame } from "@react-three/fiber";
import { useEffect, useLayoutEffect, useMemo, useRef, useSyncExternalStore } from "react";
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { worldState } from "../worldState";
import {
  RUNNER_CHECKPOINT_GATE_T,
  RUNNER_DECK_WIDTH,
  RUNNER_DEFAULT_SKYWAY_SEGMENTS,
  RUNNER_LANE_WIDTH,
  RUNNER_SPLINE_TOTAL_LENGTH,
  estimateRunnerDrawCalls,
  runnerStore,
  sampleRunnerLanePosition,
  sampleRunnerSpline,
  type RunnerDrawCallBudget,
  type RunnerObstacle,
  type RunnerObstacleKind,
  type RunnerState,
  type RunnerStore,
} from "./physics";

export { runnerStore, createRunnerStore, RunnerStore } from "./physics";

export interface SplineRunnerProps {
  /** Optional controlled active toggle. When omitted, reads `store.getSnapshot().active`. */
  readonly active?: boolean;
  /** Optional custom RunnerStore (defaults to shared `runnerStore` bridge). */
  readonly store?: RunnerStore;
  /** Optional track seed when controlled `active` transitions from false -> true. */
  readonly seed?: number;
  /** Enable keyboard controls (A/D/ArrowLeft/ArrowRight/Space/W/S/ArrowUp/ArrowDown) while active. */
  readonly enableKeyboard?: boolean;
  /** Sync `worldState.body` to the runner spline position while active (default true). */
  readonly syncWorldBody?: boolean;
  /** Report the exact draw-call budget (<= 4 active, 0 inactive) on state/track changes. */
  readonly onBudgetReport?: (budget: RunnerDrawCallBudget) => void;
  /** Callback fired when a run completes (finish or collision). */
  readonly onRunComplete?: (state: RunnerState) => void;
}

// Reusable scratch math objects (zero allocations inside useLayoutEffect / useFrame).
const _mat = new THREE.Matrix4();
const _basisMat = new THREE.Matrix4();
const _pos = new THREE.Vector3();
const _quat = new THREE.Quaternion();
const _scale = new THREE.Vector3();
const _right = new THREE.Vector3();
const _up = new THREE.Vector3();
const _forward = new THREE.Vector3();
const _euler = new THREE.Euler();
const _col = new THREE.Color();
const _highlight = new THREE.Color("#f8fafc");
const _deckBase = new THREE.Color("#111a2e");

const OBSTACLE_COLORS: Readonly<Record<RunnerObstacleKind, string>> = {
  "low-hurdle": "#f59e0b",
  "overhead-beam": "#f87171",
  barrier: "#38bdf8",
};

const ORB_STANDARD_COLOR = "#5eead4";
const ORB_BONUS_COLOR = "#fbbf24";

function normalizePart(geo: THREE.BufferGeometry): THREE.BufferGeometry {
  const nonIndexed = geo.index ? geo.toNonIndexed() : geo;
  nonIndexed.deleteAttribute("uv");
  if (!nonIndexed.attributes.normal) {
    nonIndexed.computeVertexNormals();
  }
  return nonIndexed;
}

/** Single merged 3-lane deck + glowing lane divider strips + outer safety curbs (1 draw call). */
function buildSkywaySegmentGeometry(): THREE.BufferGeometry {
  const halfDeck = RUNNER_DECK_WIDTH / 2;
  const dividerOffset = RUNNER_LANE_WIDTH / 2;
  const parts: THREE.BufferGeometry[] = [
    // Main elevated skyway slab
    normalizePart(new THREE.BoxGeometry(RUNNER_DECK_WIDTH, 0.24, 1).translate(0, -0.12, 0)),
    // Inner lane divider strips (separating Left | Center | Right lanes)
    normalizePart(new THREE.BoxGeometry(0.12, 0.08, 1).translate(-dividerOffset, 0.04, 0)),
    normalizePart(new THREE.BoxGeometry(0.12, 0.08, 1).translate(dividerOffset, 0.04, 0)),
    // Outer glowing edge curbs
    normalizePart(new THREE.BoxGeometry(0.2, 0.22, 1).translate(-halfDeck + 0.1, 0.11, 0)),
    normalizePart(new THREE.BoxGeometry(0.2, 0.22, 1).translate(halfDeck - 0.1, 0.11, 0)),
  ];
  const merged = mergeGeometries(parts);
  parts.forEach((p) => p.dispose());
  if (!merged) {
    throw new Error("Failed to build SplineRunner skyway segment geometry");
  }
  return merged;
}

/** Single merged zone checkpoint portal arch spanning all 3 lanes (1 draw call). */
function buildCheckpointArchGeometry(): THREE.BufferGeometry {
  const halfSpan = RUNNER_DECK_WIDTH / 2 + 0.2;
  const pillarHeight = 4.2;
  const parts: THREE.BufferGeometry[] = [
    normalizePart(new THREE.BoxGeometry(0.36, pillarHeight, 0.42).translate(-halfSpan, pillarHeight / 2, 0)),
    normalizePart(new THREE.BoxGeometry(0.36, pillarHeight, 0.42).translate(halfSpan, pillarHeight / 2, 0)),
    normalizePart(
      new THREE.BoxGeometry(halfSpan * 2 + 0.6, 0.34, 0.48).translate(0, pillarHeight + 0.14, 0),
    ),
  ];
  const merged = mergeGeometries(parts);
  parts.forEach((p) => p.dispose());
  if (!merged) {
    throw new Error("Failed to build SplineRunner checkpoint arch geometry");
  }
  return merged;
}

function setSplineOrientation(
  sample: ReturnType<typeof sampleRunnerSpline>,
  targetQuat: THREE.Quaternion,
): void {
  // Local +X = right, +Y = up, +Z = forward (so geometry spanning Z aligns with spline tangent).
  _right.set(sample.right.x, sample.right.y, sample.right.z).normalize();
  _up.set(sample.up.x, sample.up.y, sample.up.z).normalize();
  _forward.set(sample.forward.x, sample.forward.y, sample.forward.z).normalize();
  _basisMat.makeBasis(_right, _up, _forward);
  targetQuat.setFromRotationMatrix(_basisMat);
}

function obstacleScaleFor(obs: RunnerObstacle): readonly [number, number, number] {
  const height = Math.max(0.25, obs.topY - obs.bottomY);
  const length = Math.max(0.35, obs.halfLength * 1.4);
  if (obs.kind === "low-hurdle") {
    return [RUNNER_LANE_WIDTH * 0.82, height, length * 0.55];
  }
  if (obs.kind === "overhead-beam") {
    return [RUNNER_LANE_WIDTH * 0.92, Math.min(0.65, height * 0.55), length * 0.6];
  }
  return [RUNNER_LANE_WIDTH * 0.78, height, length * 0.75];
}

function obstacleCenterY(obs: RunnerObstacle): number {
  if (obs.kind === "overhead-beam") {
    return obs.bottomY + 0.34;
  }
  return (obs.bottomY + obs.topY) * 0.5;
}

export function SplineRunner({
  active: controlledActive,
  store = runnerStore,
  seed,
  enableKeyboard = true,
  syncWorldBody = true,
  onBudgetReport,
  onRunComplete,
}: SplineRunnerProps) {
  const snapshot = useSyncExternalStore(store.subscribe, store.getSnapshot, store.getSnapshot);
  const isActive = controlledActive !== undefined ? controlledActive : snapshot.active;
  const completedNotifiedRef = useRef<string | null>(null);

  // Synchronize controlled `active` prop with the bridge store cleanly.
  useEffect(() => {
    if (controlledActive === undefined) return;
    const current = store.getSnapshot();
    if (controlledActive && !current.active) {
      store.start(seed !== undefined ? { seed } : {});
    } else if (!controlledActive && current.active) {
      store.stop();
    }
  }, [controlledActive, seed, store]);

  // Notify run completion once per completed run.
  useEffect(() => {
    if (snapshot.status === "completed" && snapshot.summary) {
      const key = `${snapshot.seed}:${snapshot.summary.completionReason}:${snapshot.summary.score}:${snapshot.summary.distanceMeters}`;
      if (completedNotifiedRef.current !== key) {
        completedNotifiedRef.current = key;
        onRunComplete?.(snapshot);
      }
    } else if (snapshot.status === "running") {
      completedNotifiedRef.current = null;
    }
  }, [snapshot, onRunComplete]);

  // Report draw-call budget whenever active state or instance counts change.
  const budget = useMemo(
    () =>
      estimateRunnerDrawCalls(isActive, {
        skywaySegments: RUNNER_DEFAULT_SKYWAY_SEGMENTS,
        obstacles: snapshot.obstacles.length,
        orbs: snapshot.orbs.length,
        checkpoints: RUNNER_CHECKPOINT_GATE_T.length,
      }),
    [isActive, snapshot.obstacles.length, snapshot.orbs.length],
  );

  useEffect(() => {
    onBudgetReport?.(budget);
  }, [budget, onBudgetReport]);

  // Keyboard listener when runner mode is active.
  useEffect(() => {
    if (!isActive || !enableKeyboard || typeof window === "undefined") return;
    const onKeyDown = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      if (
        target &&
        (target.tagName === "INPUT" ||
          target.tagName === "TEXTAREA" ||
          target.tagName === "SELECT" ||
          target.isContentEditable)
      ) {
        return;
      }
      if (event.key === "Escape") {
        store.stop();
        return;
      }
      if (store.handleKey(event.code) || store.handleKey(event.key)) {
        event.preventDefault();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [isActive, enableKeyboard, store]);

  // Shared geometries built once and disposed cleanly on unmount.
  const deckGeo = useMemo(buildSkywaySegmentGeometry, []);
  const obstacleGeo = useMemo(() => new THREE.BoxGeometry(1, 1, 1), []);
  const orbGeo = useMemo(() => new THREE.OctahedronGeometry(0.36, 1), []);
  const checkpointGeo = useMemo(buildCheckpointArchGeometry, []);

  useEffect(() => {
    return () => {
      deckGeo.dispose();
      obstacleGeo.dispose();
      orbGeo.dispose();
      checkpointGeo.dispose();
    };
  }, [deckGeo, obstacleGeo, orbGeo, checkpointGeo]);

  const deckRef = useRef<THREE.InstancedMesh>(null);
  const obstaclesRef = useRef<THREE.InstancedMesh>(null);
  const orbsRef = useRef<THREE.InstancedMesh>(null);
  const checkpointsRef = useRef<THREE.InstancedMesh>(null);

  // Precompute static spline transforms for the skyway deck ribbon and checkpoint arches.
  const skywaySamples = useMemo(() => {
    const segLen = (RUNNER_SPLINE_TOTAL_LENGTH / RUNNER_DEFAULT_SKYWAY_SEGMENTS) * 1.06;
    return Array.from({ length: RUNNER_DEFAULT_SKYWAY_SEGMENTS }, (_, i) => {
      const t = (i + 0.5) / RUNNER_DEFAULT_SKYWAY_SEGMENTS;
      return { sample: sampleRunnerSpline(t), length: segLen };
    });
  }, []);

  const checkpointSamples = useMemo(
    () => RUNNER_CHECKPOINT_GATE_T.map((t) => sampleRunnerSpline(t)),
    [],
  );

  // Populate static skyway deck + checkpoint gates whenever activated or zone checkpoints update.
  useLayoutEffect(() => {
    if (!isActive) return;

    if (deckRef.current) {
      skywaySamples.forEach(({ sample, length }, i) => {
        _pos.set(sample.position.x, sample.position.y, sample.position.z);
        setSplineOrientation(sample, _quat);
        _scale.set(1, 1, length);
        deckRef.current!.setMatrixAt(i, _mat.compose(_pos, _quat, _scale));

        _col.set(sample.zoneAccent).lerp(_deckBase, 0.58);
        deckRef.current!.setColorAt(i, _col);
      });
      deckRef.current.instanceMatrix.needsUpdate = true;
      if (deckRef.current.instanceColor) deckRef.current.instanceColor.needsUpdate = true;
      deckRef.current.computeBoundingSphere();
    }

    if (checkpointsRef.current) {
      checkpointSamples.forEach((sample, i) => {
        _pos.set(sample.position.x, sample.position.y, sample.position.z);
        setSplineOrientation(sample, _quat);
        _scale.set(1, 1, 1);
        checkpointsRef.current!.setMatrixAt(i, _mat.compose(_pos, _quat, _scale));

        const reached = snapshot.checkpointsReached.includes(sample.zoneId);
        _col.set(sample.zoneAccent);
        if (reached) _col.lerp(_highlight, 0.35);
        checkpointsRef.current!.setColorAt(i, _col);
      });
      checkpointsRef.current.instanceMatrix.needsUpdate = true;
      if (checkpointsRef.current.instanceColor) checkpointsRef.current.instanceColor.needsUpdate = true;
      checkpointsRef.current.computeBoundingSphere();
    }
  }, [isActive, skywaySamples, checkpointSamples, snapshot.checkpointsReached]);

  // Populate obstacle matrices & colors when track or hit/cleared flags change.
  useLayoutEffect(() => {
    if (!isActive || !obstaclesRef.current) return;
    snapshot.obstacles.forEach((obs, i) => {
      const sample = sampleRunnerSpline(obs.t);
      const center = sampleRunnerLanePosition(obs.t, obs.lane, obstacleCenterY(obs));
      const [sx, sy, sz] = obstacleScaleFor(obs);
      const scaleFactor = obs.hit ? 0.55 : 1.0;

      _pos.set(center.x, center.y, center.z);
      setSplineOrientation(sample, _quat);
      _scale.set(sx * scaleFactor, sy * scaleFactor, sz * scaleFactor);
      obstaclesRef.current!.setMatrixAt(i, _mat.compose(_pos, _quat, _scale));

      _col.set(OBSTACLE_COLORS[obs.kind]);
      if (obs.hit || obs.cleared) {
        _col.multiplyScalar(0.35);
      }
      obstaclesRef.current!.setColorAt(i, _col);
    });
    obstaclesRef.current.instanceMatrix.needsUpdate = true;
    if (obstaclesRef.current.instanceColor) obstaclesRef.current.instanceColor.needsUpdate = true;
    obstaclesRef.current.computeBoundingSphere();
  }, [isActive, snapshot.obstacles]);

  // Initialize XP orb colors once per track seed.
  useLayoutEffect(() => {
    if (!isActive || !orbsRef.current) return;
    snapshot.orbs.forEach((orb, i) => {
      _col.set(orb.xpValue >= 20 ? ORB_BONUS_COLOR : ORB_STANDARD_COLOR);
      orbsRef.current!.setColorAt(i, _col);
    });
    if (orbsRef.current.instanceColor) orbsRef.current.instanceColor.needsUpdate = true;
  }, [isActive, snapshot.seed, snapshot.orbs.length]);

  // Fixed-timestep simulation tick + zero-allocation orb bob/spin + worldState avatar sync.
  useFrame((_, delta) => {
    if (!isActive) return;

    const current = store.getSnapshot();
    const next =
      current.status === "running" ? store.step(Math.min(delta, 0.05)) : current;

    if (syncWorldBody && next.active) {
      worldState.body.x = next.worldPosition.x;
      worldState.body.y = next.worldPosition.y;
      worldState.body.z = next.worldPosition.z;
      worldState.body.heading = next.yaw;
      worldState.body.grounded = next.grounded;
      worldState.anim = next.slideTimer > 0 ? "Slide" : next.grounded ? "Run" : "Jump";
    }

    if (orbsRef.current && next.orbs.length > 0) {
      const simT = worldState.simTime || next.elapsedSeconds;
      for (let i = 0; i < next.orbs.length; i++) {
        const orb = next.orbs[i];
        if (orb.collected) {
          _pos.set(0, -999, 0);
          _quat.identity();
          _scale.set(0, 0, 0);
        } else {
          const bob = Math.sin(simT * 3.2 + i * 0.7) * 0.14;
          const p = sampleRunnerLanePosition(orb.t, orb.lane, orb.altitude + bob);
          const r = orb.xpValue >= 20 ? 1.2 : 0.95;
          _pos.set(p.x, p.y, p.z);
          _euler.set(simT * 1.1 + i * 0.3, simT * 2.2 + i * 0.5, 0);
          _quat.setFromEuler(_euler);
          _scale.set(r, r, r);
        }
        orbsRef.current.setMatrixAt(i, _mat.compose(_pos, _quat, _scale));
      }
      orbsRef.current.instanceMatrix.needsUpdate = true;
    }
  });

  // 0 draw calls when inactive!
  if (!isActive) {
    return null;
  }

  return (
    <group name="spline-runner-skyway">
      {/* Draw call 1: 3-lane glowing skyway deck + lane rail strips */}
      <instancedMesh
        ref={deckRef}
        name="runner-skyway-deck"
        args={[deckGeo, undefined, RUNNER_DEFAULT_SKYWAY_SEGMENTS]}
      >
        <meshStandardMaterial
          color="#ffffff"
          emissive="#0f172a"
          emissiveIntensity={0.5}
          roughness={0.36}
          metalness={0.32}
        />
      </instancedMesh>

      {/* Draw call 2: Instanced obstacles (low hurdles, overhead beams, barriers) */}
      {snapshot.obstacles.length > 0 && (
        <instancedMesh
          ref={obstaclesRef}
          key={`runner-obstacles-${snapshot.seed}-${snapshot.obstacles.length}`}
          name="runner-obstacles"
          args={[obstacleGeo, undefined, snapshot.obstacles.length]}
        >
          <meshStandardMaterial
            color="#ffffff"
            emissive="#1e293b"
            emissiveIntensity={0.42}
            roughness={0.35}
            metalness={0.4}
          />
        </instancedMesh>
      )}

      {/* Draw call 3: Instanced XP orbs */}
      {snapshot.orbs.length > 0 && (
        <instancedMesh
          ref={orbsRef}
          key={`runner-orbs-${snapshot.seed}-${snapshot.orbs.length}`}
          name="runner-xp-orbs"
          args={[orbGeo, undefined, snapshot.orbs.length]}
        >
          <meshBasicMaterial toneMapped={false} />
        </instancedMesh>
      )}

      {/* Draw call 4: Instanced zone checkpoint & finish portal arches */}
      <instancedMesh
        ref={checkpointsRef}
        name="runner-checkpoints"
        args={[checkpointGeo, undefined, RUNNER_CHECKPOINT_GATE_T.length]}
      >
        <meshStandardMaterial
          color="#ffffff"
          emissive="#0f172a"
          emissiveIntensity={0.48}
          roughness={0.3}
          metalness={0.48}
        />
      </instancedMesh>
    </group>
  );
}
