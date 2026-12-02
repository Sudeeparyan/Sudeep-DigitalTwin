// Generic 3D Machine Room replaying sdt.machine-events/1 (ADR-012, SDT-WLD-008) + DSA Code Realm portal.
// Renders in <= 6 draw calls using InstancedMesh batching (AGENTS.md R14) and keeps all playback/pulse logic
// in pure TypeScript (AGENTS.md R13).
import { useFrame, type ThreeEvent } from "@react-three/fiber";
import { useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { worldState } from "../worldState";
import {
  CODE_REALM_MACHINE_PROFILE,
  CODE_REALM_PORTAL_META,
  FLAGSHIP_MACHINE_BY_ID,
  getFlagshipMachine,
  type MachineProfile,
  type SwitchValues,
} from "./fixtures";
import {
  computeVisualPulse,
  createPlayerForProfile,
  cycleProfileSwitch,
  estimateMachineRoomDrawCalls,
  getCaptionSnapshot,
  tick,
  type CaptionSnapshot,
  type DrawCallBudgetReport,
  type MachinePlaybackState,
} from "./player";

// Lightweight live caption HUD bridge (mirrors Probe.tsx labelStore: zero React renders inside useFrame).
export const machineCaptionStore = {
  snapshot: null as CaptionSnapshot | null,
  listeners: new Set<() => void>(),
  subscribe(listener: () => void): () => void {
    machineCaptionStore.listeners.add(listener);
    return () => {
      machineCaptionStore.listeners.delete(listener);
    };
  },
  publish(snapshot: CaptionSnapshot): void {
    machineCaptionStore.snapshot = snapshot;
    machineCaptionStore.listeners.forEach((fn) => fn());
  },
};

export interface MachineRoomProps {
  /** Machine profile object or flagship repo/id (defaults to DSW-Local-RAG). */
  profile?: MachineProfile | string;
  /** World-space origin of this Machine Room. */
  position?: readonly [number, number, number];
  /** Optional controlled playback state (if omitted, MachineRoom manages playback internally). */
  state?: MachinePlaybackState;
  /** Initial switch overrides when uncontrolled. */
  initialSwitches?: SwitchValues;
  /** Auto-start playback when uncontrolled (default true). */
  autoPlay?: boolean;
  /** Loop replay continuously when uncontrolled (default true). */
  loop?: boolean;
  /** Render the DSA Code Realm portal ring behind the machine deck (default true). */
  showCodeRealmPortal?: boolean;
  /** Called when a switch pedestal is clicked in 3D. */
  onSwitchChange?: (switchId: string, nextState: MachinePlaybackState) => void;
  /** Called whenever the active step caption changes. */
  onCaptionChange?: (snapshot: CaptionSnapshot) => void;
  /** Called when the visitor clicks the DSA Code Realm portal ring. */
  onOpenCodeRealm?: () => void;
  /** Optional callback reporting the exact instanced draw-call budget on mount/profile change. */
  onBudgetReport?: (report: DrawCallBudgetReport) => void;
}

const UP = new THREE.Vector3(0, 1, 0);
const _m = new THREE.Matrix4();
const _q = new THREE.Quaternion();
const _p = new THREE.Vector3();
const _s = new THREE.Vector3();
const _a = new THREE.Vector3();
const _b = new THREE.Vector3();
const _dir = new THREE.Vector3();
const _col = new THREE.Color();
const _base = new THREE.Color();
const _accent = new THREE.Color();
const _fault = new THREE.Color("#f43f5e");
const _activeSwitch = new THREE.Color("#34d399");
const _idleSwitch = new THREE.Color("#64748b");

function colouredGeometry(geo: THREE.BufferGeometry, hex: string): THREE.BufferGeometry {
  const nonIndexed = geo.index ? geo.toNonIndexed() : geo;
  const c = new THREE.Color(hex);
  const count = nonIndexed.attributes.position.count;
  const colors = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) {
    colors[i * 3] = c.r;
    colors[i * 3 + 1] = c.g;
    colors[i * 3 + 2] = c.b;
  }
  nonIndexed.setAttribute("color", new THREE.BufferAttribute(colors, 3));
  nonIndexed.deleteAttribute("uv");
  return nonIndexed;
}

/** Single merged platform geometry (deck + guide ring + rim = 1 draw call). */
function buildPlatformGeometry(accentHex: string): THREE.BufferGeometry {
  const parts: THREE.BufferGeometry[] = [
    colouredGeometry(new THREE.CylinderGeometry(8.2, 8.6, 0.36, 48).translate(0, -0.18, 0), "#1e293b"),
    colouredGeometry(
      new THREE.RingGeometry(5.2, 5.45, 64).rotateX(-Math.PI / 2).translate(0, 0.015, 0),
      accentHex,
    ),
    colouredGeometry(
      new THREE.RingGeometry(7.9, 8.15, 64).rotateX(-Math.PI / 2).translate(0, 0.015, 0),
      "#334155",
    ),
  ];
  const merged = mergeGeometries(parts);
  parts.forEach((g) => g.dispose());
  if (!merged) {
    throw new Error("Failed to build MachineRoom platform geometry");
  }
  return merged;
}

function resolveProfile(profile?: MachineProfile | string): MachineProfile {
  if (!profile) return FLAGSHIP_MACHINE_BY_ID["dsw-local-rag"];
  if (typeof profile === "string") {
    if (profile === CODE_REALM_MACHINE_PROFILE.id) return CODE_REALM_MACHINE_PROFILE;
    return getFlagshipMachine(profile);
  }
  return profile;
}

function switchPedestalPosition(index: number, total: number): [number, number, number] {
  const spacing = 1.7;
  const x = (index - (total - 1) / 2) * spacing;
  return [x, 0.55, 3.85];
}

export function MachineRoom({
  profile,
  position = [0, 0, 0],
  state: controlledState,
  initialSwitches,
  autoPlay = true,
  loop = true,
  showCodeRealmPortal = true,
  onSwitchChange,
  onCaptionChange,
  onOpenCodeRealm,
  onBudgetReport,
}: MachineRoomProps) {
  const [codeRealmMode, setCodeRealmMode] = useState(false);

  const activeProfile = useMemo(() => {
    if (codeRealmMode && !onOpenCodeRealm) {
      return CODE_REALM_MACHINE_PROFILE;
    }
    return resolveProfile(profile);
  }, [profile, codeRealmMode, onOpenCodeRealm]);

  const internalStateRef = useRef<MachinePlaybackState>(
    createPlayerForProfile(activeProfile, initialSwitches, { autoPlay, loop }),
  );
  const lastCaptionKeyRef = useRef<string>("");

  // Reset internal playback state when profile changes (uncontrolled mode).
  useEffect(() => {
    if (!controlledState) {
      internalStateRef.current = createPlayerForProfile(activeProfile, initialSwitches, {
        autoPlay,
        loop,
      });
      const snap = getCaptionSnapshot(internalStateRef.current);
      lastCaptionKeyRef.current = `${snap.machineId}:${snap.configHash}:${snap.stepIndex}:${snap.status}`;
      machineCaptionStore.publish(snap);
      onCaptionChange?.(snap);
    }
  }, [activeProfile, controlledState, initialSwitches, autoPlay, loop, onCaptionChange]);

  const stationCount = activeProfile.stations.length;
  const edgeCount = activeProfile.edges.length;
  const packetCount = Math.max(1, Math.min(3, edgeCount));
  const switchCount = activeProfile.switches.length;

  const budgetReport = useMemo(
    () =>
      estimateMachineRoomDrawCalls({
        stationCount,
        edgeCount,
        packetCount,
        switchCount,
        includeCodeRealmPortal: showCodeRealmPortal,
      }),
    [stationCount, edgeCount, packetCount, switchCount, showCodeRealmPortal],
  );

  useEffect(() => {
    onBudgetReport?.(budgetReport);
  }, [budgetReport, onBudgetReport]);

  const platformGeo = useMemo(
    () => buildPlatformGeometry(activeProfile.accentColor),
    [activeProfile.accentColor],
  );

  useEffect(() => {
    return () => {
      platformGeo.dispose();
    };
  }, [platformGeo]);

  const stationMap = useMemo(() => {
    const map = new Map<string, readonly [number, number, number]>();
    for (const st of activeProfile.stations) map.set(st.id, st.position);
    return map;
  }, [activeProfile.stations]);

  const stationsRef = useRef<THREE.InstancedMesh>(null);
  const edgesRef = useRef<THREE.InstancedMesh>(null);
  const packetsRef = useRef<THREE.InstancedMesh>(null);
  const switchesRef = useRef<THREE.InstancedMesh>(null);
  const portalRef = useRef<THREE.Mesh>(null);

  const handleSwitchClick = (e: ThreeEvent<MouseEvent>) => {
    e.stopPropagation();
    const idx = e.instanceId;
    if (typeof idx !== "number" || idx < 0 || idx >= activeProfile.switches.length) return;
    const sw = activeProfile.switches[idx];
    const current = controlledState ?? internalStateRef.current;
    const next = cycleProfileSwitch(current, activeProfile, sw.id);
    if (!controlledState) {
      internalStateRef.current = next;
    }
    const snap = getCaptionSnapshot(next);
    lastCaptionKeyRef.current = `${snap.machineId}:${snap.configHash}:${snap.stepIndex}:${snap.status}`;
    machineCaptionStore.publish(snap);
    onCaptionChange?.(snap);
    onSwitchChange?.(sw.id, next);
  };

  const handlePortalClick = (e: ThreeEvent<MouseEvent>) => {
    e.stopPropagation();
    if (onOpenCodeRealm) {
      onOpenCodeRealm();
    } else {
      setCodeRealmMode((prev) => !prev);
    }
  };

  useFrame((_, delta) => {
    const clampedMs = Math.min(100, Math.max(0, delta * 1000));
    let current = controlledState ?? internalStateRef.current;
    if (!controlledState) {
      current = tick(current, clampedMs);
      internalStateRef.current = current;
    }

    // Publish live caption snapshot only when step, config, or status changes.
    const key = `${current.machineId}:${current.events.config_hash}:${current.stepIndex}:${current.status}`;
    if (key !== lastCaptionKeyRef.current) {
      lastCaptionKeyRef.current = key;
      const snap = getCaptionSnapshot(current);
      machineCaptionStore.publish(snap);
      onCaptionChange?.(snap);
    }

    const visual = computeVisualPulse(current, activeProfile.stations, activeProfile.edges);
    _accent.set(activeProfile.accentColor);
    _base.set("#334155");

    // 1. Update instanced pipeline stations
    if (stationsRef.current && stationCount > 0) {
      activeProfile.stations.forEach((st, i) => {
        const pulse = visual.stationPulses[st.id] ?? 0.08;
        const scaleY = 0.85 + pulse * 0.55;
        const scaleXZ = 0.92 + pulse * 0.16;
        _p.set(st.position[0], st.position[1] * scaleY, st.position[2]);
        _s.set(scaleXZ, scaleY, scaleXZ);
        stationsRef.current!.setMatrixAt(i, _m.compose(_p, _q.identity(), _s));
        _col.copy(_base).lerp(_accent, pulse);
        stationsRef.current!.setColorAt(i, _col);
      });
      stationsRef.current.instanceMatrix.needsUpdate = true;
      if (stationsRef.current.instanceColor) stationsRef.current.instanceColor.needsUpdate = true;
    }

    // 2. Update instanced pipeline conduit edges
    if (edgesRef.current && edgeCount > 0) {
      activeProfile.edges.forEach((edge, i) => {
        const fromPos = stationMap.get(edge.from);
        const toPos = stationMap.get(edge.to);
        if (!fromPos || !toPos) return;
        _a.set(fromPos[0], 0.45, fromPos[2]);
        _b.set(toPos[0], 0.45, toPos[2]);
        _dir.subVectors(_b, _a);
        const len = Math.max(0.01, _dir.length());
        _p.addVectors(_a, _b).multiplyScalar(0.5);
        _q.setFromUnitVectors(UP, _dir.normalize());
        const pulse = visual.edgePulses[edge.id] ?? 0.08;
        const thickness = 0.75 + pulse * 0.6;
        _s.set(thickness, len, thickness);
        edgesRef.current!.setMatrixAt(i, _m.compose(_p, _q, _s));
        _col.set("#475569").lerp(_accent, pulse);
        edgesRef.current!.setColorAt(i, _col);
      });
      edgesRef.current.instanceMatrix.needsUpdate = true;
      if (edgesRef.current.instanceColor) edgesRef.current.instanceColor.needsUpdate = true;
    }

    // 3. Update instanced animated data packets
    if (packetsRef.current && packetCount > 0) {
      const fromPos = stationMap.get(visual.packet.fromStationId) ?? activeProfile.stations[0]?.position;
      const toPos = stationMap.get(visual.packet.toStationId) ?? fromPos;
      for (let i = 0; i < packetCount; i++) {
        if (fromPos && toPos) {
          const offsetT = (visual.packet.t + i * 0.16) % 1;
          const x = THREE.MathUtils.lerp(fromPos[0], toPos[0], offsetT);
          const z = THREE.MathUtils.lerp(fromPos[2], toPos[2], offsetT);
          const arcY = 0.75 + Math.sin(offsetT * Math.PI) * 0.55;
          const scale = i === 0 ? 1.0 : 0.55;
          _p.set(x, arcY, z);
          _s.set(scale, scale, scale);
          packetsRef.current.setMatrixAt(i, _m.compose(_p, _q.identity(), _s));
          _col.copy(visual.packet.verdict?.includes("warn") || visual.packet.verdict?.includes("fail") ? _fault : _accent);
          packetsRef.current.setColorAt(i, _col);
        }
      }
      packetsRef.current.instanceMatrix.needsUpdate = true;
      if (packetsRef.current.instanceColor) packetsRef.current.instanceColor.needsUpdate = true;
    }

    // 4. Update instanced interactive switch pedestals
    if (switchesRef.current && switchCount > 0) {
      activeProfile.switches.forEach((sw, i) => {
        const [sx, sy, sz] = switchPedestalPosition(i, switchCount);
        const val = current.switches[sw.id] ?? sw.defaultValue;
        const isActive = val === true || val === sw.options[0];
        const lift = isActive ? 1.08 : 0.84;
        _p.set(sx, sy * lift, sz);
        _s.set(1, lift, 1);
        switchesRef.current!.setMatrixAt(i, _m.compose(_p, _q.identity(), _s));
        if (sw.fault && !isActive) {
          _col.copy(_fault);
        } else {
          _col.copy(isActive ? _activeSwitch : _idleSwitch);
        }
        switchesRef.current!.setColorAt(i, _col);
      });
      switchesRef.current.instanceMatrix.needsUpdate = true;
      if (switchesRef.current.instanceColor) switchesRef.current.instanceColor.needsUpdate = true;
    }

    // 5. Gently animate the DSA Code Realm portal ring
    if (portalRef.current) {
      const t = worldState.simTime;
      portalRef.current.rotation.z = t * 0.45;
      portalRef.current.position.y = 2.35 + Math.sin(t * 1.2) * 0.1;
    }
  });

  const portalActive = activeProfile.id === CODE_REALM_PORTAL_META.id;

  return (
    <group name={`machine-room-${activeProfile.id}`} position={[position[0], position[1], position[2]]}>
      {/* Draw call 1: Merged machine platform + guide rings */}
      <mesh geometry={platformGeo} name="machine-platform">
        <meshStandardMaterial vertexColors roughness={0.78} metalness={0.18} />
      </mesh>

      {/* Draw call 2: Instanced pipeline stations */}
      {stationCount > 0 && (
        <instancedMesh
          ref={stationsRef}
          args={[undefined, undefined, stationCount]}
          name="machine-stations"
        >
          <boxGeometry args={[1.15, 1.4, 1.15]} />
          <meshStandardMaterial roughness={0.45} metalness={0.25} />
        </instancedMesh>
      )}

      {/* Draw call 3: Instanced pipeline edge conduits */}
      {edgeCount > 0 && (
        <instancedMesh
          ref={edgesRef}
          args={[undefined, undefined, edgeCount]}
          name="machine-edges"
        >
          <cylinderGeometry args={[0.08, 0.08, 1, 8]} />
          <meshStandardMaterial roughness={0.4} metalness={0.3} />
        </instancedMesh>
      )}

      {/* Draw call 4: Instanced animated data packets */}
      {packetCount > 0 && (
        <instancedMesh
          ref={packetsRef}
          args={[undefined, undefined, packetCount]}
          name="machine-packets"
        >
          <octahedronGeometry args={[0.26, 0]} />
          <meshBasicMaterial toneMapped={false} />
        </instancedMesh>
      )}

      {/* Draw call 5: Instanced interactive switch pedestals */}
      {switchCount > 0 && (
        <instancedMesh
          ref={switchesRef}
          args={[undefined, undefined, switchCount]}
          name="machine-switches"
          onClick={handleSwitchClick}
        >
          <cylinderGeometry args={[0.38, 0.48, 1.1, 16]} />
          <meshStandardMaterial roughness={0.5} metalness={0.2} />
        </instancedMesh>
      )}

      {/* Draw call 6: DSA Code Realm portal ring */}
      {showCodeRealmPortal && (
        <mesh
          ref={portalRef}
          position={[0, 2.35, -6.8]}
          name="code-realm-portal"
          onClick={handlePortalClick}
        >
          <torusGeometry args={[1.95, 0.14, 12, 48]} />
          <meshStandardMaterial
            color={portalActive ? CODE_REALM_PORTAL_META.accentColor : CODE_REALM_PORTAL_META.ringColor}
            emissive={portalActive ? "#0891b2" : "#7c3aed"}
            emissiveIntensity={portalActive ? 1.1 : 0.8}
            roughness={0.3}
          />
        </mesh>
      )}
    </group>
  );
}
