// Upgraded Command Nexus (Z1) React Three Fiber Zone Component (SDT-WLD-002).
// Renders 4 holographic KPI terminal columns + screens, 6 glowing Zone Portal arches,
// 5 hero robot desk pad anchors, and the central Jarvis Prime orbital energy core
// in strictly <= 5 InstancedMesh draw calls (AGENTS.md R13, R14, R15, R16).
import { useFrame, type ThreeEvent } from "@react-three/fiber";
import { useEffect, useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import type { Biography } from "../../../../../../packages/world-data/generated/ts/biography";
import type { RepoList } from "../../../../../../packages/world-data/generated/ts/repo-list";
import { worldState } from "../../worldState";
import {
  buildCommandNexusModel,
  computeKpiScreenPulse,
  computeOrbitalRingTransform,
  computePortalBeaconPulse,
  type CommandNexusModel,
  type HeroDeskPadAnchor,
  type NexusDrawCallBudgetReport,
  type NexusKpiPillar,
  type NexusPortalBeacon,
  type NexusPortalId,
} from "./model";

export interface CommandNexusSnapshot {
  readonly model: CommandNexusModel;
  readonly hoveredPortal: NexusPortalBeacon | null;
  readonly selectedPortal: NexusPortalBeacon | null;
  readonly hoveredKpi: NexusKpiPillar | null;
  readonly selectedKpi: NexusKpiPillar | null;
}

/**
 * Lightweight non-React HUD bridge for Command Nexus selections & KPI telemetry
 * (zero React re-renders inside useFrame; mirrors Probe.tsx & MachineRoom.tsx stores).
 */
export const commandNexusStore = {
  snapshot: null as CommandNexusSnapshot | null,
  listeners: new Set<() => void>(),
  subscribe(listener: () => void): () => void {
    commandNexusStore.listeners.add(listener);
    return () => {
      commandNexusStore.listeners.delete(listener);
    };
  },
  publish(snapshot: CommandNexusSnapshot): void {
    commandNexusStore.snapshot = snapshot;
    commandNexusStore.listeners.forEach((fn) => fn());
  },
};

export interface CommandNexusProps {
  /** Optional public biography bundle override (defaults to packages/world-data/biography/biography.json). */
  readonly biography?: Biography;
  /** Optional public repo list override (defaults to packages/world-data/repos/repos.json). */
  readonly repoList?: RepoList;
  /** Active robot crew count displayed on the Agent Crew KPI pillar (defaults to 5 hero robots). */
  readonly activeAgentCount?: number;
  /** World-space origin offset for the Command Nexus hub (defaults to [0, 0, 0]). */
  readonly position?: readonly [number, number, number];
  /** Externally controlled active portal ID for glow/scale highlight. */
  readonly selectedPortalId?: NexusPortalId | null;
  /** Callback fired when a visitor/owner clicks one of the 6 Zone Portal arches. */
  readonly onSelectPortal?: (portal: NexusPortalBeacon) => void;
  /** Callback fired when pointer hover enters/leaves a Zone Portal arch. */
  readonly onHoverPortal?: (portal: NexusPortalBeacon | null) => void;
  /** Callback fired when a visitor/owner clicks one of the 4 holographic KPI pillars or screens. */
  readonly onSelectKpi?: (pillar: NexusKpiPillar) => void;
  /** Callback fired when a visitor/owner clicks one of the 5 hero robot desk pad anchors. */
  readonly onSelectDeskPad?: (anchor: HeroDeskPadAnchor) => void;
  /** Optional callback reporting the exact instanced draw-call budget on mount/model change. */
  readonly onBudgetReport?: (report: NexusDrawCallBudgetReport) => void;
}

// Module-scoped scratch math objects so useFrame performs zero per-frame allocations.
const _matrix = new THREE.Matrix4();
const _pos = new THREE.Vector3();
const _quat = new THREE.Quaternion();
const _scale = new THREE.Vector3();
const _euler = new THREE.Euler();
const _color = new THREE.Color();
const _highlightWhite = new THREE.Color("#ffffff");

function normalizeForMerge(geo: THREE.BufferGeometry): THREE.BufferGeometry {
  const nonIndexed = geo.index ? geo.toNonIndexed() : geo;
  nonIndexed.deleteAttribute("uv");
  if (!nonIndexed.attributes.normal) {
    nonIndexed.computeVertexNormals();
  }
  return nonIndexed;
}

function mergeNormalizedParts(parts: THREE.BufferGeometry[], label: string): THREE.BufferGeometry {
  const normalized = parts.map(normalizeForMerge);
  const merged = mergeGeometries(normalized, false);
  for (const g of normalized) g.dispose();
  if (!merged) {
    throw new Error(`CommandNexus: failed to merge ${label} geometry`);
  }
  merged.computeBoundingSphere();
  return merged;
}

/** 1) Merged holographic KPI terminal column geometry (base plinth + spire + emitter crown). */
function buildKpiColumnGeometry(): THREE.BufferGeometry {
  return mergeNormalizedParts(
    [
      new THREE.CylinderGeometry(0.58, 0.68, 0.28, 6).translate(0, 0.14, 0),
      new THREE.CylinderGeometry(0.24, 0.34, 1.48, 6).translate(0, 1.02, 0),
      new THREE.BoxGeometry(0.92, 0.12, 0.24).translate(0, 1.82, 0),
      new THREE.BoxGeometry(0.08, 0.88, 0.12).translate(-0.46, 2.28, 0),
      new THREE.BoxGeometry(0.08, 0.88, 0.12).translate(0.46, 2.28, 0),
      new THREE.BoxGeometry(0.98, 0.08, 0.16).translate(0, 2.74, 0),
    ],
    "kpi-column",
  );
}

/** 2) Holographic KPI readout display pane geometry. */
function buildKpiScreenGeometry(): THREE.BufferGeometry {
  return new THREE.PlaneGeometry(0.84, 0.78);
}

/** 3) Merged glowing Zone Portal arch geometry (torus ring + twin side pylons + arrival plinth). */
function buildPortalArchGeometry(): THREE.BufferGeometry {
  return mergeNormalizedParts(
    [
      // Primary glowing portal arch ring centered at local y = 2.15
      new THREE.TorusGeometry(1.78, 0.13, 10, 40).translate(0, 2.15, 0),
      // Twin side stabilizer pylons
      new THREE.BoxGeometry(0.26, 2.25, 0.32).translate(-1.82, 1.125, 0),
      new THREE.BoxGeometry(0.26, 2.25, 0.32).translate(1.82, 1.125, 0),
      // Floor fast-travel pad plinth
      new THREE.CylinderGeometry(1.38, 1.52, 0.14, 24).translate(0, 0.07, 0),
    ],
    "portal-arch",
  );
}

/** 4) Merged hero robot desk pad collar & holo-console frame geometry (anchored to DESK_PADS). */
function buildDeskAnchorGeometry(): THREE.BufferGeometry {
  return mergeNormalizedParts(
    [
      // Glowing perimeter collar around the desk pad base
      new THREE.TorusGeometry(1.06, 0.055, 8, 32).rotateX(Math.PI / 2).translate(0, 0.06, 0),
      // Upper console trim ring at pad.top (1.1m)
      new THREE.TorusGeometry(0.94, 0.045, 8, 32).rotateX(Math.PI / 2).translate(0, 1.12, 0),
      // Angled dual holo-console frame bars
      new THREE.BoxGeometry(1.12, 0.06, 0.08).translate(0, 1.38, 0.12),
      new THREE.BoxGeometry(1.12, 0.06, 0.08).translate(0, 1.98, 0.12),
    ],
    "desk-anchor",
  );
}

/** 5) Unit torus geometry scaled per-instance for the 3 central Jarvis Prime orbital energy rings. */
function buildOrbitalRingGeometry(): THREE.BufferGeometry {
  return new THREE.TorusGeometry(1, 0.032, 10, 56);
}

export function CommandNexus({
  biography,
  repoList,
  activeAgentCount,
  position = [0, 0, 0],
  selectedPortalId = null,
  onSelectPortal,
  onHoverPortal,
  onSelectKpi,
  onSelectDeskPad,
  onBudgetReport,
}: CommandNexusProps) {
  const model = useMemo(
    () => buildCommandNexusModel({ biography, repoList, activeAgentCount }),
    [biography, repoList, activeAgentCount],
  );

  // Five instanced mesh refs -> strictly 5 draw calls total (AGENTS.md R14).
  const kpiColumnsRef = useRef<THREE.InstancedMesh>(null);
  const kpiScreensRef = useRef<THREE.InstancedMesh>(null);
  const portalArchesRef = useRef<THREE.InstancedMesh>(null);
  const deskAnchorsRef = useRef<THREE.InstancedMesh>(null);
  const orbitalCoreRef = useRef<THREE.InstancedMesh>(null);

  // Interactive hover/selection state kept in refs to avoid React re-renders inside useFrame.
  const hoveredPortalIdxRef = useRef<number | null>(null);
  const selectedPortalIdxRef = useRef<number | null>(null);
  const hoveredKpiIdxRef = useRef<number | null>(null);
  const selectedKpiIdxRef = useRef<number | null>(null);
  const localClockRef = useRef(0);

  // Sync controlled selectedPortalId prop into ref & HUD store.
  useEffect(() => {
    const idx =
      selectedPortalId != null
        ? model.portals.findIndex((portal) => portal.id === selectedPortalId)
        : -1;
    selectedPortalIdxRef.current = idx >= 0 ? idx : null;
    commandNexusStore.publish({
      model,
      hoveredPortal: hoveredPortalIdxRef.current != null ? model.portals[hoveredPortalIdxRef.current] ?? null : null,
      selectedPortal: selectedPortalIdxRef.current != null ? model.portals[selectedPortalIdxRef.current] ?? null : null,
      hoveredKpi: hoveredKpiIdxRef.current != null ? model.kpiPillars[hoveredKpiIdxRef.current] ?? null : null,
      selectedKpi: selectedKpiIdxRef.current != null ? model.kpiPillars[selectedKpiIdxRef.current] ?? null : null,
    });
  }, [model, selectedPortalId]);

  useEffect(() => {
    onBudgetReport?.(model.drawCallBudget);
  }, [model.drawCallBudget, onBudgetReport]);

  // Build & dispose the 5 shared geometries cleanly.
  const geometries = useMemo(
    () => ({
      kpiColumn: buildKpiColumnGeometry(),
      kpiScreen: buildKpiScreenGeometry(),
      portalArch: buildPortalArchGeometry(),
      deskAnchor: buildDeskAnchorGeometry(),
      orbitalRing: buildOrbitalRingGeometry(),
    }),
    [],
  );

  useEffect(() => {
    return () => {
      geometries.kpiColumn.dispose();
      geometries.kpiScreen.dispose();
      geometries.portalArch.dispose();
      geometries.deskAnchor.dispose();
      geometries.orbitalRing.dispose();
    };
  }, [geometries]);

  // Populate static instance matrices & per-instance accent colors once per model update.
  useLayoutEffect(() => {
    const kpiColumns = kpiColumnsRef.current;
    const kpiScreens = kpiScreensRef.current;
    const portalArches = portalArchesRef.current;
    const deskAnchors = deskAnchorsRef.current;
    const orbitalCore = orbitalCoreRef.current;

    if (kpiColumns && kpiScreens) {
      model.kpiPillars.forEach((pillar, i) => {
        _euler.set(0, pillar.yaw, 0);
        _quat.setFromEuler(_euler);
        _pos.set(pillar.position[0], pillar.position[1], pillar.position[2]);
        _scale.set(1, 1, 1);
        _matrix.compose(_pos, _quat, _scale);
        kpiColumns.setMatrixAt(i, _matrix);

        _pos.set(pillar.screenPosition[0], pillar.screenPosition[1], pillar.screenPosition[2]);
        _matrix.compose(_pos, _quat, _scale);
        kpiScreens.setMatrixAt(i, _matrix);

        _color.set(pillar.accentColor);
        kpiColumns.setColorAt(i, _color);
        kpiScreens.setColorAt(i, _color);
      });
      kpiColumns.instanceMatrix.needsUpdate = true;
      kpiScreens.instanceMatrix.needsUpdate = true;
      if (kpiColumns.instanceColor) kpiColumns.instanceColor.needsUpdate = true;
      if (kpiScreens.instanceColor) kpiScreens.instanceColor.needsUpdate = true;
      kpiColumns.computeBoundingSphere();
      kpiScreens.computeBoundingSphere();
    }

    if (portalArches) {
      model.portals.forEach((portal, i) => {
        _euler.set(0, portal.yaw, 0);
        _quat.setFromEuler(_euler);
        _pos.set(portal.position[0], portal.position[1], portal.position[2]);
        _scale.set(1, 1, 1);
        _matrix.compose(_pos, _quat, _scale);
        portalArches.setMatrixAt(i, _matrix);

        _color.set(portal.accentColor);
        portalArches.setColorAt(i, _color);
      });
      portalArches.instanceMatrix.needsUpdate = true;
      if (portalArches.instanceColor) portalArches.instanceColor.needsUpdate = true;
      portalArches.computeBoundingSphere();
    }

    if (deskAnchors) {
      model.deskAnchors.forEach((anchor, i) => {
        _euler.set(0, anchor.yaw, 0);
        _quat.setFromEuler(_euler);
        _pos.set(anchor.position[0], anchor.position[1], anchor.position[2]);
        _scale.set(1, 1, 1);
        _matrix.compose(_pos, _quat, _scale);
        deskAnchors.setMatrixAt(i, _matrix);

        _color.set(anchor.accentColor);
        deskAnchors.setColorAt(i, _color);
      });
      deskAnchors.instanceMatrix.needsUpdate = true;
      if (deskAnchors.instanceColor) deskAnchors.instanceColor.needsUpdate = true;
      deskAnchors.computeBoundingSphere();
    }

    if (orbitalCore) {
      model.jarvisCore.orbitalRings.forEach((ring, i) => {
        const tf = computeOrbitalRingTransform(ring, 0);
        _euler.set(tf.rotX, tf.rotY, tf.rotZ);
        _quat.setFromEuler(_euler);
        _pos.set(model.jarvisCore.position[0], tf.y, model.jarvisCore.position[2]);
        _scale.set(ring.radius, ring.radius, ring.radius);
        _matrix.compose(_pos, _quat, _scale);
        orbitalCore.setMatrixAt(i, _matrix);

        _color.set(ring.accentColor);
        orbitalCore.setColorAt(i, _color);
      });
      orbitalCore.instanceMatrix.needsUpdate = true;
      if (orbitalCore.instanceColor) orbitalCore.instanceColor.needsUpdate = true;
      orbitalCore.computeBoundingSphere();
    }
  }, [model]);

  // Deterministic animation loop driven by worldState.simTime (repeatable for capture scripts).
  useFrame((_, delta) => {
    const dt = Math.min(0.1, Math.max(0, delta));
    localClockRef.current += dt;
    const t = worldState.simTime > 0 ? worldState.simTime : localClockRef.current;

    const orbitalCore = orbitalCoreRef.current;
    if (orbitalCore) {
      for (let i = 0; i < model.jarvisCore.orbitalRings.length; i++) {
        const ring = model.jarvisCore.orbitalRings[i];
        const tf = computeOrbitalRingTransform(ring, t);
        _euler.set(tf.rotX, tf.rotY, tf.rotZ);
        _quat.setFromEuler(_euler);
        _pos.set(model.jarvisCore.position[0], tf.y, model.jarvisCore.position[2]);
        const s = ring.radius * tf.scale;
        _scale.set(s, s, s);
        _matrix.compose(_pos, _quat, _scale);
        orbitalCore.setMatrixAt(i, _matrix);
      }
      orbitalCore.instanceMatrix.needsUpdate = true;
    }

    const kpiScreens = kpiScreensRef.current;
    if (kpiScreens) {
      for (let i = 0; i < model.kpiPillars.length; i++) {
        const pillar = model.kpiPillars[i];
        const pulse = computeKpiScreenPulse(i, t);
        const isHot = hoveredKpiIdxRef.current === i || selectedKpiIdxRef.current === i;
        const scaleMult = isHot ? pulse.scalePulse * 1.08 : pulse.scalePulse;
        _euler.set(0, pillar.yaw, 0);
        _quat.setFromEuler(_euler);
        _pos.set(
          pillar.screenPosition[0],
          pillar.screenPosition[1] + pulse.offsetY,
          pillar.screenPosition[2],
        );
        _scale.set(scaleMult, scaleMult, 1);
        _matrix.compose(_pos, _quat, _scale);
        kpiScreens.setMatrixAt(i, _matrix);
      }
      kpiScreens.instanceMatrix.needsUpdate = true;
    }

    const portalArches = portalArchesRef.current;
    if (portalArches) {
      for (let i = 0; i < model.portals.length; i++) {
        const portal = model.portals[i];
        const isHighlighted =
          hoveredPortalIdxRef.current === i || selectedPortalIdxRef.current === i;
        const pulse = computePortalBeaconPulse(i, t, isHighlighted);
        _euler.set(0, portal.yaw, 0);
        _quat.setFromEuler(_euler);
        _pos.set(
          portal.position[0],
          portal.position[1] + pulse.hoverLiftY,
          portal.position[2],
        );
        _scale.set(pulse.scale, pulse.scale, pulse.scale);
        _matrix.compose(_pos, _quat, _scale);
        portalArches.setMatrixAt(i, _matrix);

        _color.set(portal.accentColor);
        if (isHighlighted) {
          _color.lerp(_highlightWhite, 0.35);
        }
        portalArches.setColorAt(i, _color);
      }
      portalArches.instanceMatrix.needsUpdate = true;
      if (portalArches.instanceColor) portalArches.instanceColor.needsUpdate = true;
    }
  });

  const publishStore = () => {
    commandNexusStore.publish({
      model,
      hoveredPortal:
        hoveredPortalIdxRef.current != null
          ? model.portals[hoveredPortalIdxRef.current] ?? null
          : null,
      selectedPortal:
        selectedPortalIdxRef.current != null
          ? model.portals[selectedPortalIdxRef.current] ?? null
          : null,
      hoveredKpi:
        hoveredKpiIdxRef.current != null
          ? model.kpiPillars[hoveredKpiIdxRef.current] ?? null
          : null,
      selectedKpi:
        selectedKpiIdxRef.current != null
          ? model.kpiPillars[selectedKpiIdxRef.current] ?? null
          : null,
    });
  };

  const handlePortalClick = (event: ThreeEvent<MouseEvent>) => {
    const idx = event.instanceId;
    if (idx === undefined) return;
    const portal = model.portals[idx];
    if (!portal) return;
    event.stopPropagation();
    selectedPortalIdxRef.current = idx;
    publishStore();
    onSelectPortal?.(portal);
  };

  const handlePortalOver = (event: ThreeEvent<PointerEvent>) => {
    const idx = event.instanceId;
    if (idx === undefined) return;
    const portal = model.portals[idx];
    if (!portal) return;
    event.stopPropagation();
    hoveredPortalIdxRef.current = idx;
    publishStore();
    onHoverPortal?.(portal);
  };

  const handlePortalOut = () => {
    if (hoveredPortalIdxRef.current === null) return;
    hoveredPortalIdxRef.current = null;
    publishStore();
    onHoverPortal?.(null);
  };

  const handleKpiClick = (event: ThreeEvent<MouseEvent>) => {
    const idx = event.instanceId;
    if (idx === undefined) return;
    const pillar = model.kpiPillars[idx];
    if (!pillar) return;
    event.stopPropagation();
    selectedKpiIdxRef.current = idx;
    publishStore();
    onSelectKpi?.(pillar);
  };

  const handleKpiOver = (event: ThreeEvent<PointerEvent>) => {
    const idx = event.instanceId;
    if (idx === undefined) return;
    if (!model.kpiPillars[idx]) return;
    event.stopPropagation();
    hoveredKpiIdxRef.current = idx;
    publishStore();
  };

  const handleKpiOut = () => {
    if (hoveredKpiIdxRef.current === null) return;
    hoveredKpiIdxRef.current = null;
    publishStore();
  };

  const handleDeskClick = (event: ThreeEvent<MouseEvent>) => {
    const idx = event.instanceId;
    if (idx === undefined) return;
    const anchor = model.deskAnchors[idx];
    if (!anchor) return;
    event.stopPropagation();
    onSelectDeskPad?.(anchor);
  };

  return (
    <group
      name="command-nexus-z1"
      position={[position[0], position[1], position[2]]}
      userData={{
        zoneId: model.zoneId,
        zoneName: model.zoneName,
        kpiCount: model.kpiPillars.length,
        portalCount: model.portals.length,
        deskAnchorCount: model.deskAnchors.length,
        drawCalls: model.drawCallBudget.totalDrawCalls,
        maxDrawCalls: model.drawCallBudget.maxDrawCalls,
      }}
    >
      {/* Draw Call 1/5: 4 Holographic KPI Terminal Columns */}
      <instancedMesh
        ref={kpiColumnsRef}
        name="nexus-kpi-columns"
        args={[geometries.kpiColumn, undefined, model.kpiPillars.length]}
        onClick={handleKpiClick}
        onPointerOver={handleKpiOver}
        onPointerOut={handleKpiOut}
      >
        <meshStandardMaterial
          color="#e2e8f0"
          emissive="#1e293b"
          emissiveIntensity={0.45}
          roughness={0.38}
          metalness={0.48}
        />
      </instancedMesh>

      {/* Draw Call 2/5: 4 Glowing Holographic KPI Readout Screens */}
      <instancedMesh
        ref={kpiScreensRef}
        name="nexus-kpi-screens"
        args={[geometries.kpiScreen, undefined, model.kpiPillars.length]}
        onClick={handleKpiClick}
        onPointerOver={handleKpiOver}
        onPointerOut={handleKpiOut}
      >
        <meshBasicMaterial
          color="#ffffff"
          transparent
          opacity={0.42}
          side={THREE.DoubleSide}
          depthWrite={false}
        />
      </instancedMesh>

      {/* Draw Call 3/5: 6 Interactive Glowing Zone Portal Arches */}
      <instancedMesh
        ref={portalArchesRef}
        name="nexus-portal-arches"
        args={[geometries.portalArch, undefined, model.portals.length]}
        onClick={handlePortalClick}
        onPointerOver={handlePortalOver}
        onPointerOut={handlePortalOut}
      >
        <meshStandardMaterial
          color="#f8fafc"
          emissive="#334155"
          emissiveIntensity={0.85}
          roughness={0.28}
          metalness={0.35}
        />
      </instancedMesh>

      {/* Draw Call 4/5: 5 Hero Robot Desk Pad Station Anchors (aligned 1:1 with DESK_PADS) */}
      <instancedMesh
        ref={deskAnchorsRef}
        name="nexus-desk-anchors"
        args={[geometries.deskAnchor, undefined, model.deskAnchors.length]}
        onClick={handleDeskClick}
      >
        <meshStandardMaterial
          color="#cbd5e1"
          emissive="#1e293b"
          emissiveIntensity={0.55}
          roughness={0.35}
          metalness={0.5}
        />
      </instancedMesh>

      {/* Draw Call 5/5: Central Jarvis Prime Orbital Energy Core Rings */}
      <instancedMesh
        ref={orbitalCoreRef}
        name="nexus-orbital-core"
        args={[geometries.orbitalRing, undefined, model.jarvisCore.orbitalRings.length]}
      >
        <meshStandardMaterial
          color="#cffafe"
          emissive="#06b6d4"
          emissiveIntensity={0.95}
          roughness={0.22}
          metalness={0.25}
        />
      </instancedMesh>
    </group>
  );
}
