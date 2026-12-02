// 5-Hero Robot Crew React Three Fiber Runtime (SDT-AVT-002).
// Loads the 5 hero .glb rigs via useGLTF (with 1-draw-call procedural mesh fallback),
// drives mapped AnimationMixer clips (idle/working/review/done/paused), tints visor/beacon
// emissive channels smoothly, and strictly enforces public vs. owner visibility (AGENTS.md R13-R16).
import { useFrame, type ThreeEvent } from "@react-three/fiber";
import { useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import { GLTFLoader, type GLTF } from "three/examples/jsm/loaders/GLTFLoader.js";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { clone as cloneSkinned } from "three/examples/jsm/utils/SkeletonUtils.js";
import type { AgentTelemetry } from "../../../../../packages/world-data/generated/ts/agent-telemetry";
import { worldState } from "../worldState";
import {
  HERO_CREW,
  resolveHeroCrewRuntimeStates,
  resolveHeroRobotUrl,
  verifyHeroCrewBudget,
  type HeroCrewBudgetReport,
  type HeroRobotDefinition,
  type HeroRobotRuntimeState,
} from "./heroCrew";
import {
  computeBeaconIntensity,
  type RawTelemetryEvent,
  type RobotAnimationClip,
  type VisibilityMode,
} from "./telemetry";

// ------------------------------------------------------------------------------------------------
// Self-contained useGLTF hook (Three.js GLTFLoader + cache, zero extra npm deps, never crashes UI)

interface CachedGltfEntry {
  promise: Promise<GLTF>;
  gltf?: GLTF;
  error?: Error;
}

const gltfCache = new Map<string, CachedGltfEntry>();
const sharedLoader = new GLTFLoader();

function loadGltfCached(url: string): CachedGltfEntry {
  const existing = gltfCache.get(url);
  if (existing) return existing;

  const entry: CachedGltfEntry = {
    promise: sharedLoader.loadAsync(url).then(
      (gltf) => {
        entry.gltf = gltf;
        return gltf;
      },
      (err: unknown) => {
        const error = err instanceof Error ? err : new Error(String(err));
        entry.error = error;
        throw error;
      },
    ),
  };
  gltfCache.set(url, entry);
  return entry;
}

export interface UseGltfResult {
  readonly gltf: GLTF | null;
  readonly error: Error | null;
  readonly loading: boolean;
}

/**
 * Load and cache a GLB/glTF asset via Three.js GLTFLoader.
 * Returns { gltf, error, loading } so failed loads gracefully degrade to procedural fallbacks.
 */
export function useGLTF(url: string): UseGltfResult {
  const cached = gltfCache.get(url);
  const [state, setState] = useState<UseGltfResult>(() => ({
    gltf: cached?.gltf ?? null,
    error: cached?.error ?? null,
    loading: !cached?.gltf && !cached?.error,
  }));

  useEffect(() => {
    let alive = true;
    const entry = loadGltfCached(url);

    if (entry.gltf) {
      setState({ gltf: entry.gltf, error: null, loading: false });
      return () => {
        alive = false;
      };
    }
    if (entry.error) {
      setState({ gltf: null, error: entry.error, loading: false });
      return () => {
        alive = false;
      };
    }

    setState({ gltf: null, error: null, loading: true });
    entry.promise.then(
      (gltf) => {
        if (alive) setState({ gltf, error: null, loading: false });
      },
      (err: unknown) => {
        if (alive) {
          const error = err instanceof Error ? err : new Error(String(err));
          setState({ gltf: null, error, loading: false });
        }
      },
    );

    return () => {
      alive = false;
    };
  }, [url]);

  return state;
}

useGLTF.preload = (url: string): void => {
  const entry = loadGltfCached(url);
  entry.promise.catch(() => undefined);
};

useGLTF.clear = (url?: string): void => {
  if (url) {
    gltfCache.delete(url);
  } else {
    gltfCache.clear();
  }
};

// ------------------------------------------------------------------------------------------------
// Lightweight non-React HUD store (zero React re-renders inside useFrame; strictly sanitized)

export const heroCrewStatusStore = {
  states: [] as readonly HeroRobotRuntimeState[],
  listeners: new Set<() => void>(),
  subscribe(listener: () => void): () => void {
    heroCrewStatusStore.listeners.add(listener);
    return () => {
      heroCrewStatusStore.listeners.delete(listener);
    };
  },
  publish(states: readonly HeroRobotRuntimeState[]): void {
    heroCrewStatusStore.states = states;
    heroCrewStatusStore.listeners.forEach((fn) => fn());
  },
};

// ------------------------------------------------------------------------------------------------
// Single-draw-call procedural fallback geometry (R14: <= 1 draw call per robot even on load failure)

function colourGeometry(geo: THREE.BufferGeometry, hex: string): THREE.BufferGeometry {
  const nonIndexed = geo.index ? geo.toNonIndexed() : geo;
  const color = new THREE.Color(hex);
  const count = nonIndexed.attributes.position.count;
  const colors = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) {
    colors[i * 3] = color.r;
    colors[i * 3 + 1] = color.g;
    colors[i * 3 + 2] = color.b;
  }
  nonIndexed.setAttribute("color", new THREE.BufferAttribute(colors, 3));
  nonIndexed.deleteAttribute("uv");
  return nonIndexed;
}

function buildFallbackRobotGeometry(robot: HeroRobotDefinition): THREE.BufferGeometry {
  const baseY = Math.max(0.05, robot.hoverClearanceM);
  const bodyH = Math.max(0.6, robot.standingHeightM - baseY);
  const parts: THREE.BufferGeometry[] = [];

  // Torso core
  parts.push(
    colourGeometry(
      new THREE.CylinderGeometry(0.24, 0.3, bodyH * 0.52, 12).translate(0, baseY + bodyH * 0.42, 0),
      robot.fallbackPrimaryColor,
    ),
  );
  // Head / optical visor pod
  parts.push(
    colourGeometry(
      new THREE.BoxGeometry(0.42, bodyH * 0.22, 0.32).translate(0, baseY + bodyH * 0.82, 0),
      robot.fallbackAccentColor,
    ),
  );
  // Locomotion signature: hover halo ring or grounded twin chassis legs
  if (robot.locomotion === "hover") {
    parts.push(
      colourGeometry(
        new THREE.TorusGeometry(0.36, 0.045, 8, 24)
          .rotateX(Math.PI / 2)
          .translate(0, baseY + 0.08, 0),
        robot.fallbackAccentColor,
      ),
    );
  } else {
    parts.push(
      colourGeometry(
        new THREE.BoxGeometry(0.14, bodyH * 0.28, 0.2).translate(-0.18, bodyH * 0.14, 0),
        robot.fallbackPrimaryColor,
      ),
    );
    parts.push(
      colourGeometry(
        new THREE.BoxGeometry(0.14, bodyH * 0.28, 0.2).translate(0.18, bodyH * 0.14, 0),
        robot.fallbackPrimaryColor,
      ),
    );
  }

  const merged = mergeGeometries(parts);
  parts.forEach((p) => p.dispose());
  if (!merged) {
    return new THREE.BoxGeometry(0.5, 1.2, 0.5);
  }
  return merged;
}

// ------------------------------------------------------------------------------------------------
// Individual Hero Robot Rig

interface HeroRobotUnitProps {
  readonly runtime: HeroRobotRuntimeState;
  readonly baseUrl: string;
  readonly onSelect?: (runtime: HeroRobotRuntimeState) => void;
}

const CROSSFADE_SECONDS = 0.25;
const COLOR_SMOOTH_SPEED = 6.0;

function isEmissiveCapableMaterial(
  mat: THREE.Material,
): mat is THREE.MeshStandardMaterial | THREE.MeshPhysicalMaterial {
  return "emissive" in mat && (mat as THREE.MeshStandardMaterial).emissive instanceof THREE.Color;
}

function HeroRobotUnit({ runtime, baseUrl, onSelect }: HeroRobotUnitProps) {
  const { robot, visual, clip } = runtime;
  const url = useMemo(() => resolveHeroRobotUrl(robot.modelPath, baseUrl), [robot.modelPath, baseUrl]);
  const { gltf } = useGLTF(url);

  const rootRef = useRef<THREE.Group>(null);
  const mixerRef = useRef<THREE.AnimationMixer | null>(null);
  const actionsRef = useRef<Map<RobotAnimationClip, THREE.AnimationAction>>(new Map());
  const activeClipRef = useRef<RobotAnimationClip | null>(null);
  const emissiveMaterialsRef = useRef<Array<THREE.MeshStandardMaterial | THREE.MeshPhysicalMaterial>>([]);
  const fallbackMaterialRef = useRef<THREE.MeshStandardMaterial | null>(null);
  const targetColorRef = useRef(new THREE.Color(visual.emissiveColor));
  const localClockRef = useRef(0);

  // Clone loaded GLB scene & materials once so each rig animates & tints independently.
  const preparedScene = useMemo(() => {
    if (!gltf) return null;
    const cloned = cloneSkinned(gltf.scene);
    const clonedMaterials: Array<THREE.MeshStandardMaterial | THREE.MeshPhysicalMaterial> = [];
    const disposableMaterials: THREE.Material[] = [];

    cloned.traverse((obj) => {
      const mesh = obj as THREE.Mesh;
      if (!mesh.isMesh) return;
      mesh.frustumCulled = false; // Skinned bounding boxes are not recomputed per frame.
      if (Array.isArray(mesh.material)) {
        mesh.material = mesh.material.map((mat) => {
          const copy = mat.clone();
          disposableMaterials.push(copy);
          if (isEmissiveCapableMaterial(copy)) {
            copy.emissive.set(visual.emissiveColor);
            clonedMaterials.push(copy);
          }
          return copy;
        });
      } else if (mesh.material) {
        const copy = mesh.material.clone();
        disposableMaterials.push(copy);
        if (isEmissiveCapableMaterial(copy)) {
          copy.emissive.set(visual.emissiveColor);
          clonedMaterials.push(copy);
        }
        mesh.material = copy;
      }
    });

    return { scene: cloned, emissiveMaterials: clonedMaterials, disposableMaterials };
  }, [gltf]); // Intentionally keyed only on gltf load; live tinting runs smoothly inside useFrame.

  // Single-draw-call procedural fallback geometry (only allocated while loading or if GLB fails).
  const fallbackGeometry = useMemo(
    () => (preparedScene ? null : buildFallbackRobotGeometry(robot)),
    [preparedScene, robot],
  );

  useEffect(() => {
    return () => {
      fallbackGeometry?.dispose();
    };
  }, [fallbackGeometry]);

  // Set up AnimationMixer & register the 5 clips whenever the GLTF rig mounts.
  useEffect(() => {
    if (!preparedScene || !gltf) {
      mixerRef.current = null;
      actionsRef.current.clear();
      activeClipRef.current = null;
      emissiveMaterialsRef.current = [];
      return;
    }

    emissiveMaterialsRef.current = preparedScene.emissiveMaterials;
    const mixer = new THREE.AnimationMixer(preparedScene.scene);
    const actions = new Map<RobotAnimationClip, THREE.AnimationAction>();

    for (const animClip of gltf.animations) {
      const name = animClip.name as RobotAnimationClip;
      actions.set(name, mixer.clipAction(animClip));
    }

    mixerRef.current = mixer;
    actionsRef.current = actions;
    activeClipRef.current = null;

    const initial = actions.get(clip) ?? actions.get("idle");
    if (initial) {
      initial.reset().setEffectiveWeight(1).play();
      activeClipRef.current = (initial.getClip().name as RobotAnimationClip) ?? "idle";
    }

    return () => {
      mixer.stopAllAction();
      mixer.uncacheRoot(preparedScene.scene);
      preparedScene.disposableMaterials.forEach((m) => m.dispose());
      mixerRef.current = null;
      actionsRef.current.clear();
      activeClipRef.current = null;
      emissiveMaterialsRef.current = [];
    };
  }, [preparedScene, gltf]);

  // Smoothly crossfade animation clip whenever telemetry state maps to a new clip.
  useEffect(() => {
    const actions = actionsRef.current;
    if (actions.size === 0) return;

    const currentClip = activeClipRef.current;
    if (currentClip === clip) return;

    const nextAction = actions.get(clip) ?? actions.get("idle");
    if (!nextAction) return;

    const prevAction = currentClip ? actions.get(currentClip) : undefined;
    nextAction.reset().setEffectiveTimeScale(1).setEffectiveWeight(1).play();
    if (prevAction && prevAction !== nextAction) {
      prevAction.crossFadeTo(nextAction, CROSSFADE_SECONDS, false);
    }
    activeClipRef.current = clip;
  }, [clip]);

  // Keep target emissive color synced with telemetry state.
  useEffect(() => {
    targetColorRef.current.set(visual.emissiveColor);
  }, [visual.emissiveColor]);

  useFrame((_, delta) => {
    const dt = Math.min(0.1, Math.max(0, delta));
    localClockRef.current += dt;
    const simClock = worldState.simTime > 0 ? worldState.simTime : localClockRef.current;

    if (mixerRef.current && dt > 0) {
      mixerRef.current.update(dt);
    }

    const colorAlpha = 1 - Math.exp(-dt * COLOR_SMOOTH_SPEED);
    const pulseIntensity = computeBeaconIntensity(visual, simClock + robot.deskPadIndex * 0.35);

    for (const mat of emissiveMaterialsRef.current) {
      mat.emissive.lerp(targetColorRef.current, colorAlpha);
      mat.emissiveIntensity = pulseIntensity;
    }

    if (fallbackMaterialRef.current) {
      fallbackMaterialRef.current.emissive.lerp(targetColorRef.current, colorAlpha);
      fallbackMaterialRef.current.emissiveIntensity = pulseIntensity * 0.75;
    }

    // Subtle deterministic hover bob in fallback mode only (GLB clips animate hover_ring & body directly).
    if (rootRef.current && !preparedScene && robot.locomotion === "hover") {
      rootRef.current.position.y =
        robot.stationPosition[1] + Math.sin(simClock * 1.8 + robot.deskPadIndex) * 0.08;
    } else if (rootRef.current) {
      rootRef.current.position.y = robot.stationPosition[1];
    }
  });

  const handleClick = (event: ThreeEvent<MouseEvent>) => {
    if (!onSelect) return;
    event.stopPropagation();
    onSelect(runtime);
  };

  // Safe non-sensitive metadata only (R16: public mode never stores private task text on scene graph).
  const safeUserData = useMemo(
    () => ({
      robotId: robot.id,
      agentId: robot.agentId,
      displayName: robot.displayName,
      entityClass: robot.entityClass,
      r15RoboticOnly: robot.r15RoboticOnly,
      state: runtime.state,
      clip: runtime.clip,
      badge: runtime.badge,
      visibilityMode: runtime.visibilityMode,
    }),
    [robot.id, robot.agentId, robot.displayName, robot.entityClass, robot.r15RoboticOnly, runtime],
  );

  return (
    <group
      ref={rootRef}
      name={`hero-robot-${robot.id}`}
      position={[robot.stationPosition[0], robot.stationPosition[1], robot.stationPosition[2]]}
      rotation={[0, robot.stationRotationY, 0]}
      userData={safeUserData}
      onClick={handleClick}
    >
      {preparedScene ? (
        <primitive object={preparedScene.scene} />
      ) : (
        fallbackGeometry && (
          <mesh geometry={fallbackGeometry} name={`hero-robot-fallback-${robot.id}`}>
            <meshStandardMaterial
              ref={fallbackMaterialRef}
              vertexColors
              emissive={visual.emissiveColor}
              emissiveIntensity={0.6}
              roughness={0.42}
              metalness={0.35}
            />
          </mesh>
        )
      )}
    </group>
  );
}

// ------------------------------------------------------------------------------------------------
// 5-Hero Robot Crew Container Component

export interface HeroRobotsProps {
  /** Live sdt.agent-telemetry/1 payload or raw board/OpenJarvis event array. */
  readonly telemetry?: AgentTelemetry | readonly RawTelemetryEvent[] | null;
  /** Public visitor mode hides all private task titles/notes; owner mode shows full labels. */
  readonly visibilityMode?: VisibilityMode;
  /** Optional Vite BASE_URL override for model loading (defaults to import.meta.env.BASE_URL ?? "/"). */
  readonly baseUrl?: string;
  /** World-space origin offset for the 5-hero station ring (defaults to Command Nexus origin). */
  readonly position?: readonly [number, number, number];
  /** Optional callback when a visitor/owner clicks a hero robot (receives sanitized runtime state). */
  readonly onSelectRobot?: (runtime: HeroRobotRuntimeState) => void;
  /** Optional callback reporting R14/R15 budget compliance on mount. */
  readonly onBudgetReport?: (report: HeroCrewBudgetReport) => void;
}

export function HeroRobots({
  telemetry,
  visibilityMode = "public",
  baseUrl,
  position = [0, 0, 0],
  onSelectRobot,
  onBudgetReport,
}: HeroRobotsProps) {
  const effectiveBaseUrl = baseUrl ?? import.meta.env?.BASE_URL ?? "/";

  const runtimeStates = useMemo(
    () => resolveHeroCrewRuntimeStates(telemetry, visibilityMode, HERO_CREW),
    [telemetry, visibilityMode],
  );

  const budgetReport = useMemo(() => verifyHeroCrewBudget(HERO_CREW), []);

  useEffect(() => {
    heroCrewStatusStore.publish(runtimeStates);
  }, [runtimeStates]);

  useEffect(() => {
    onBudgetReport?.(budgetReport);
  }, [budgetReport, onBudgetReport]);

  return (
    <group
      name="hero-robot-crew"
      position={[position[0], position[1], position[2]]}
      userData={{
        visibilityMode,
        robotCount: HERO_CREW.length,
        drawCallBudget: budgetReport.totalDrawCalls,
        r15RoboticOnly: budgetReport.allRoboticOnly,
      }}
    >
      {runtimeStates.map((runtime) => (
        <HeroRobotUnit
          key={runtime.robot.id}
          runtime={runtime}
          baseUrl={effectiveBaseUrl}
          onSelect={onSelectRobot}
        />
      ))}
    </group>
  );
}
