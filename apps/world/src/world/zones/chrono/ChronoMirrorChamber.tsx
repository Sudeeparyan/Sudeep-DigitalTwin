/**
 * Zone 6 — Chrono Mirror Chamber (SDT-WLD-006).
 *
 * Renders the 3-branch counterfactual timeline chamber (optimistic emerald #34d399,
 * realistic cyan #22d3ee, failure_mode amber/coral #f59e0b), the Twin-Timeline Mirror
 * Ring archway, and the Pre-Mortem Mistake Shield warning pylon monument in strictly
 * <= 4 draw calls using merged static geometry + THREE.InstancedMesh (AGENTS.md R14).
 *
 * All probability normalization, layout geometry, privacy sanitization, and pulse math
 * live in pure TypeScript (`./model.ts`, AGENTS.md R13).
 */

import { useFrame, type ThreeEvent } from "@react-three/fiber";
import { useEffect, useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import type { BranchName, CallerScope, SimulationResult } from "../../../hud/twin/api";
import { worldState } from "../../worldState";
import {
  buildChronoChamberLayout,
  CHRONO_ANCHOR,
  CHRONO_MIRROR_RING_RADIUS,
  CHRONO_PLATFORM_RADIUS,
  evaluateShieldPulse,
  type ChronoChamberLayout,
  type ChronoDemoPreset,
  type ChronoDrawCallBudgetReport,
  type PreMortemShieldVisualState,
  type Vec3,
} from "./model";

export interface ChronoMirrorChamberProps {
  /** Active simulation result; sanitized to public demo automatically in visitor mode. */
  readonly simulation?: SimulationResult | null;
  /** Caller scope (defaults to public "visitor" mode — zero private ledger data). */
  readonly callerScope?: CallerScope;
  /** Currently highlighted timeline branch. */
  readonly selectedBranch?: BranchName;
  /** World-space chamber origin (defaults to Z6 anchor [-38, 0, -24]). */
  readonly position?: Vec3;
  /** Optional Y-axis orientation override in radians. */
  readonly rotationY?: number;
  /** Public demo preset used when simulation is absent or redacted in visitor mode. */
  readonly demoPreset?: ChronoDemoPreset;
  /** Animate probability prisms and Pre-Mortem Shield pulse in useFrame (default true). */
  readonly animate?: boolean;
  /** Fired when a visitor clicks one of the 3 timeline walkways or probability prisms. */
  readonly onSelectBranch?: (branch: BranchName) => void;
  /** Fired when a visitor clicks the Pre-Mortem Mistake Shield monument beacon. */
  readonly onInspectShield?: (shield: PreMortemShieldVisualState) => void;
  /** Optional callback reporting the exact <= 4 draw-call budget on mount/update. */
  readonly onBudgetReport?: (report: ChronoDrawCallBudgetReport) => void;
  /** Optional callback exposing the pure computed chamber layout. */
  readonly onLayoutReady?: (layout: ChronoChamberLayout) => void;
}

// Module-scoped scratch objects (zero per-frame allocations).
const _mat = new THREE.Matrix4();
const _pos = new THREE.Vector3();
const _quat = new THREE.Quaternion();
const _scale = new THREE.Vector3();
const _euler = new THREE.Euler();
const _col = new THREE.Color();
const _cPrimary = new THREE.Color();
const _cSecondary = new THREE.Color();
const _cWhite = new THREE.Color("#ffffff");

function colouredGeometry(geo: THREE.BufferGeometry, hex: string): THREE.BufferGeometry {
  const nonIndexed = geo.index ? geo.toNonIndexed() : geo;
  const c = new THREE.Color(hex);
  const count = nonIndexed.attributes.position.count;
  const colors = new Float32Array(count * 3);
  for (let i = 0; i < count; i += 1) {
    colors[i * 3] = c.r;
    colors[i * 3 + 1] = c.g;
    colors[i * 3 + 2] = c.b;
  }
  nonIndexed.setAttribute("color", new THREE.BufferAttribute(colors, 3));
  nonIndexed.deleteAttribute("uv");
  return nonIndexed;
}

/**
 * Single merged static chamber geometry (Draw Call 1):
 * - Floating Chrono-Platform deck + compass rings + rocky underside
 * - Twin-Timeline Mirror Ring archway + dual luminous rims + anchor plinths
 * - Pre-Mortem Mistake Shield monument pedestal
 */
function buildChamberMirrorRingGeometry(
  platformRadius: number,
  mirrorRingRadius: number,
): THREE.BufferGeometry {
  const parts: THREE.BufferGeometry[] = [
    // Chrono-Platform deck
    colouredGeometry(
      new THREE.CylinderGeometry(platformRadius, platformRadius + 0.35, 0.42, 48).translate(
        0,
        -0.21,
        0,
      ),
      "#1e293b",
    ),
    // Underside floating spire (matches Command Nexus floating-island silhouette)
    colouredGeometry(
      new THREE.ConeGeometry(platformRadius + 0.1, 6.2, 18, 1, true)
        .rotateX(Math.PI)
        .translate(0, -3.52, 0),
      "#334155",
    ),
    // Concentric inlaid timeline compass rings on deck
    colouredGeometry(
      new THREE.RingGeometry(2.35, 2.55, 64).rotateX(-Math.PI / 2).translate(0, 0.016, 0),
      "#22d3ee",
    ),
    colouredGeometry(
      new THREE.RingGeometry(platformRadius - 0.35, platformRadius - 0.12, 64)
        .rotateX(-Math.PI / 2)
        .translate(0, 0.016, 0),
      "#34d399",
    ),
    // Outer Twin-Timeline Mirror Ring frame framing the back of the chamber
    colouredGeometry(
      new THREE.TorusGeometry(mirrorRingRadius, 0.24, 14, 64).translate(
        0,
        mirrorRingRadius * 0.88,
        2.8,
      ),
      "#334155",
    ),
    // Inner luminous twin-timeline mirror halo (front emerald-cyan twin ring)
    colouredGeometry(
      new THREE.TorusGeometry(mirrorRingRadius - 0.38, 0.09, 10, 64).translate(
        0,
        mirrorRingRadius * 0.88,
        2.62,
      ),
      "#22d3ee",
    ),
    // Second paired mirror halo offset along Z (twin-timeline reflection ring)
    colouredGeometry(
      new THREE.TorusGeometry(mirrorRingRadius - 0.38, 0.09, 10, 64).translate(
        0,
        mirrorRingRadius * 0.88,
        2.98,
      ),
      "#34d399",
    ),
    // Mirror Ring anchor plinths (left & right)
    colouredGeometry(
      new THREE.CylinderGeometry(0.55, 0.72, 1.1, 12).translate(
        -mirrorRingRadius * 0.78,
        0.55,
        2.8,
      ),
      "#475569",
    ),
    colouredGeometry(
      new THREE.CylinderGeometry(0.55, 0.72, 1.1, 12).translate(
        mirrorRingRadius * 0.78,
        0.55,
        2.8,
      ),
      "#475569",
    ),
    // Pre-Mortem Mistake Shield monument plinth
    colouredGeometry(
      new THREE.CylinderGeometry(1.45, 1.85, 0.36, 6).translate(0, 0.18, -2.4),
      "#1f2937",
    ),
  ];

  const merged = mergeGeometries(parts);
  for (const part of parts) {
    part.dispose();
  }
  if (!merged) {
    throw new Error("Failed to build ChronoMirrorChamber merged static geometry");
  }
  return merged;
}

export function ChronoMirrorChamber({
  simulation,
  callerScope = "visitor",
  selectedBranch = "realistic",
  position = CHRONO_ANCHOR,
  rotationY = 0,
  demoPreset = "guarded",
  animate = true,
  onSelectBranch,
  onInspectShield,
  onBudgetReport,
  onLayoutReady,
}: ChronoMirrorChamberProps) {
  const layout = useMemo(
    () =>
      buildChronoChamberLayout({
        simulation,
        callerScope,
        selectedBranch,
        anchor: position,
        demoPreset,
      }),
    [simulation, callerScope, selectedBranch, position, demoPreset],
  );

  useEffect(() => {
    onBudgetReport?.(layout.budget);
    onLayoutReady?.(layout);
  }, [layout, onBudgetReport, onLayoutReady]);

  const chamberGeo = useMemo(
    () =>
      buildChamberMirrorRingGeometry(
        CHRONO_PLATFORM_RADIUS,
        CHRONO_MIRROR_RING_RADIUS,
      ),
    [],
  );

  useEffect(() => {
    return () => {
      chamberGeo.dispose();
    };
  }, [chamberGeo]);

  const walkwaysRef = useRef<THREE.InstancedMesh>(null);
  const prismsRef = useRef<THREE.InstancedMesh>(null);
  const shieldRef = useRef<THREE.InstancedMesh>(null);

  // Sync static walkway & initial prism / shield instance matrices and colors.
  useLayoutEffect(() => {
    const walkways = walkwaysRef.current;
    if (walkways) {
      layout.walkwayInstances.forEach((inst, i) => {
        _pos.set(inst.localPosition[0], inst.localPosition[1], inst.localPosition[2]);
        _euler.set(0, inst.rotationY, 0);
        _quat.setFromEuler(_euler);
        _scale.set(inst.scale[0], inst.scale[1], inst.scale[2]);
        walkways.setMatrixAt(i, _mat.compose(_pos, _quat, _scale));

        _col.set(inst.colorHex);
        if (inst.branch === layout.selectedBranch) {
          _col.lerp(_cWhite, 0.18);
        }
        walkways.setColorAt(i, _col);
      });
      walkways.instanceMatrix.needsUpdate = true;
      if (walkways.instanceColor) walkways.instanceColor.needsUpdate = true;
      walkways.computeBoundingSphere();
    }

    const prisms = prismsRef.current;
    if (prisms) {
      layout.prismInstances.forEach((inst, i) => {
        _pos.set(inst.localPosition[0], inst.localPosition[1], inst.localPosition[2]);
        _scale.set(inst.radius, inst.height, inst.radius);
        prisms.setMatrixAt(i, _mat.compose(_pos, _quat.identity(), _scale));

        _col.set(inst.colorHex);
        if (inst.branch === layout.selectedBranch) {
          _col.lerp(_cWhite, 0.22);
        }
        prisms.setColorAt(i, _col);
      });
      prisms.instanceMatrix.needsUpdate = true;
      if (prisms.instanceColor) prisms.instanceColor.needsUpdate = true;
      prisms.computeBoundingSphere();
    }

    const shield = shieldRef.current;
    if (shield) {
      _cPrimary.set(layout.shield.primaryColor);
      layout.shield.pylonInstances.forEach((inst, i) => {
        _pos.set(inst.localPosition[0], inst.localPosition[1], inst.localPosition[2]);
        _scale.set(inst.radius, inst.baseHeight * 0.5, inst.radius);
        shield.setMatrixAt(i, _mat.compose(_pos, _quat.identity(), _scale));
        shield.setColorAt(i, _cPrimary);
      });
      shield.instanceMatrix.needsUpdate = true;
      if (shield.instanceColor) shield.instanceColor.needsUpdate = true;
      shield.computeBoundingSphere();
    }
  }, [layout]);

  // Deterministic simTime animation for probability prisms & Pre-Mortem Shield beacon.
  useFrame(() => {
    if (!animate) return;
    const t = worldState.simTime;

    const prisms = prismsRef.current;
    if (prisms) {
      layout.prismInstances.forEach((inst, i) => {
        const wave = Math.sin(t * 1.35 + inst.phaseOffset);
        const bobY = wave * (inst.kind === "column" ? 0.08 : 0.05);
        const pulseScaleY = inst.height * (1 + wave * 0.03);
        _pos.set(
          inst.localPosition[0],
          inst.localPosition[1] + bobY,
          inst.localPosition[2],
        );
        _euler.set(0, t * (inst.kind === "column" ? 0.25 : 0.5) + inst.phaseOffset, 0);
        _quat.setFromEuler(_euler);
        _scale.set(inst.radius, pulseScaleY, inst.radius);
        prisms.setMatrixAt(i, _mat.compose(_pos, _quat, _scale));
      });
      prisms.instanceMatrix.needsUpdate = true;
    }

    const shield = shieldRef.current;
    if (shield) {
      _cPrimary.set(layout.shield.primaryColor);
      _cSecondary.set(layout.shield.secondaryColor);
      layout.shield.pylonInstances.forEach((inst, i) => {
        const sample = evaluateShieldPulse(layout.shield, t, inst.phaseOffset);
        const bobY = (sample.blend - 0.5) * (inst.role === "core-beacon" ? 0.22 : 0.14);
        _pos.set(
          inst.localPosition[0],
          inst.localPosition[1] + bobY,
          inst.localPosition[2],
        );
        _euler.set(
          0,
          t * (inst.role === "core-beacon" ? 0.65 : -0.9) + inst.phaseOffset,
          0,
        );
        _quat.setFromEuler(_euler);
        _scale.set(
          inst.radius * (0.94 + sample.blend * 0.14),
          inst.baseHeight * 0.5 * sample.scaleY,
          inst.radius * (0.94 + sample.blend * 0.14),
        );
        shield.setMatrixAt(i, _mat.compose(_pos, _quat, _scale));
        _col.copy(_cSecondary).lerp(_cPrimary, sample.blend);
        shield.setColorAt(i, _col);
      });
      shield.instanceMatrix.needsUpdate = true;
      if (shield.instanceColor) shield.instanceColor.needsUpdate = true;
    }
  });

  const handleWalkwayClick = (e: ThreeEvent<MouseEvent>) => {
    if (!onSelectBranch) return;
    e.stopPropagation();
    const idx = e.instanceId;
    if (typeof idx !== "number" || idx < 0 || idx >= layout.walkwayInstances.length) return;
    onSelectBranch(layout.walkwayInstances[idx].branch);
  };

  const handlePrismClick = (e: ThreeEvent<MouseEvent>) => {
    if (!onSelectBranch) return;
    e.stopPropagation();
    const idx = e.instanceId;
    if (typeof idx !== "number" || idx < 0 || idx >= layout.prismInstances.length) return;
    onSelectBranch(layout.prismInstances[idx].branch);
  };

  const handleShieldClick = (e: ThreeEvent<MouseEvent>) => {
    if (!onInspectShield) return;
    e.stopPropagation();
    onInspectShield(layout.shield);
  };

  return (
    <group
      name="chrono-mirror-chamber"
      position={[position[0], position[1], position[2]]}
      rotation={[0, rotationY, 0]}
    >
      {/* Draw call 1: Merged Chrono-Platform + Twin-Timeline Mirror Ring + Shield pedestal */}
      <mesh geometry={chamberGeo} name="chrono-mirror-ring">
        <meshStandardMaterial vertexColors roughness={0.72} metalness={0.22} />
      </mesh>

      {/* Draw call 2: Instanced 3-branch diverging timeline walkways & milestone pads */}
      <instancedMesh
        ref={walkwaysRef}
        key={`chrono-walkways-${layout.walkwayInstances.length}`}
        args={[undefined, undefined, layout.walkwayInstances.length]}
        name="chrono-branch-walkways"
        onClick={onSelectBranch ? handleWalkwayClick : undefined}
      >
        <boxGeometry args={[1, 1, 1]} />
        <meshStandardMaterial roughness={0.38} metalness={0.28} />
      </instancedMesh>

      {/* Draw call 3: Instanced probability prism columns & milestone holo-nodes */}
      <instancedMesh
        ref={prismsRef}
        key={`chrono-prisms-${layout.prismInstances.length}`}
        args={[undefined, undefined, layout.prismInstances.length]}
        name="chrono-branch-prisms"
        onClick={onSelectBranch ? handlePrismClick : undefined}
      >
        <cylinderGeometry args={[0.45, 0.55, 1, 6]} />
        <meshStandardMaterial roughness={0.26} metalness={0.35} />
      </instancedMesh>

      {/* Draw call 4: Instanced Pre-Mortem Mistake Shield beacon & guard pylons */}
      <instancedMesh
        ref={shieldRef}
        key={`chrono-shield-${layout.shield.pylonInstances.length}`}
        args={[undefined, undefined, layout.shield.pylonInstances.length]}
        name="chrono-shield-pylons"
        onClick={onInspectShield ? handleShieldClick : undefined}
      >
        <octahedronGeometry args={[1, 0]} />
        <meshBasicMaterial toneMapped={false} />
      </instancedMesh>
    </group>
  );
}
