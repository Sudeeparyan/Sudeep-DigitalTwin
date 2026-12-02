// Zone 5: Future Horizon North-Star observatory tower (SDT-WLD-005).
// Strictly <= 2 draw calls (AGENTS.md R14):
//   1. InstancedMesh of North-Star observatory deck, plinth, 3 beacon pillars & milestone elevation pylons
//   2. InstancedMesh of animated telescope aperture rings & per-beacon horizon milestone rings
// Strictly public vision only (AGENTS.md R16): never renders private Goal-GPS items.
import { useFrame, type ThreeEvent } from "@react-three/fiber";
import { useEffect, useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import { worldState } from "../../worldState";
import {
  buildFutureHorizonLayout,
  FUTURE_HORIZON_ANCHOR,
  PUBLIC_HORIZON_BEACONS,
  type FutureHorizonLayout,
  type HorizonBeacon,
  type PublicHorizonBeaconInput,
  type Vec3,
} from "./model";

export interface FutureHorizonProps {
  /** World-space North-sector anchor (defaults to [0, 0, -44]). */
  readonly anchor?: Vec3;
  /** Strictly public North-Star beacons (non-public inputs are filtered out defensively). */
  readonly beacons?: readonly PublicHorizonBeaconInput[];
  /** Animate observatory telescope & horizon rings via deterministic worldState.simTime (default true). */
  readonly animate?: boolean;
  /** Fired when a visitor clicks a North-Star beacon pillar or one of its milestone pylons. */
  readonly onSelectBeacon?: (beacon: HorizonBeacon) => void;
  /** Fired whenever the pure-domain layout is computed. */
  readonly onLayoutReady?: (layout: FutureHorizonLayout) => void;
}

const _m = new THREE.Matrix4();
const _q = new THREE.Quaternion();
const _p = new THREE.Vector3();
const _s = new THREE.Vector3();
const _e = new THREE.Euler();
const _c = new THREE.Color();

export function FutureHorizon({
  anchor = FUTURE_HORIZON_ANCHOR,
  beacons = PUBLIC_HORIZON_BEACONS,
  animate = true,
  onSelectBeacon,
  onLayoutReady,
}: FutureHorizonProps) {
  const layout = useMemo(() => buildFutureHorizonLayout(anchor, beacons), [anchor, beacons]);

  const beaconById = useMemo(() => {
    const map = new Map<string, HorizonBeacon>();
    for (const beacon of layout.beacons) {
      map.set(beacon.id, beacon);
    }
    return map;
  }, [layout.beacons]);

  useEffect(() => {
    onLayoutReady?.(layout);
  }, [layout, onLayoutReady]);

  const structuresRef = useRef<THREE.InstancedMesh>(null);
  const ringsRef = useRef<THREE.InstancedMesh>(null);

  useLayoutEffect(() => {
    const structMesh = structuresRef.current;
    if (structMesh && layout.structures.length > 0) {
      layout.structures.forEach((inst, i) => {
        _p.set(inst.localPosition[0], inst.localPosition[1], inst.localPosition[2]);
        _q.identity();
        _s.set(inst.scale[0], inst.scale[1], inst.scale[2]);
        structMesh.setMatrixAt(i, _m.compose(_p, _q, _s));
        _c.set(inst.colorHex);
        structMesh.setColorAt(i, _c);
      });
      structMesh.instanceMatrix.needsUpdate = true;
      if (structMesh.instanceColor) structMesh.instanceColor.needsUpdate = true;
      structMesh.computeBoundingSphere();
    }

    const ringMesh = ringsRef.current;
    if (ringMesh && layout.rings.length > 0) {
      layout.rings.forEach((ring, i) => {
        _p.set(ring.localPosition[0], ring.localPosition[1], ring.localPosition[2]);
        _e.set(Math.PI / 2 + ring.tiltX, ring.phase, ring.tiltZ);
        _q.setFromEuler(_e);
        _s.set(ring.radius, ring.radius, ring.radius);
        ringMesh.setMatrixAt(i, _m.compose(_p, _q, _s));
        _c.set(ring.colorHex);
        ringMesh.setColorAt(i, _c);
      });
      ringMesh.instanceMatrix.needsUpdate = true;
      if (ringMesh.instanceColor) ringMesh.instanceColor.needsUpdate = true;
      ringMesh.computeBoundingSphere();
    }
  }, [layout]);

  useFrame(() => {
    if (!animate) return;
    const ringMesh = ringsRef.current;
    if (!ringMesh || layout.rings.length === 0) return;

    const t = worldState.simTime;
    layout.rings.forEach((ring, i) => {
      const liftY = Math.sin(t * 0.75 + ring.phase) * (ring.kind === "telescope-aperture" ? 0.1 : 0.16);
      _p.set(ring.localPosition[0], ring.localPosition[1] + liftY, ring.localPosition[2]);
      _e.set(
        Math.PI / 2 + ring.tiltX + Math.sin(t * 0.35 + ring.phase) * 0.06,
        ring.phase + t * ring.spinSpeed,
        ring.tiltZ,
      );
      _q.setFromEuler(_e);
      _s.set(ring.radius, ring.radius, ring.radius);
      ringMesh.setMatrixAt(i, _m.compose(_p, _q, _s));
    });
    ringMesh.instanceMatrix.needsUpdate = true;
  });

  const handleStructureClick = (e: ThreeEvent<MouseEvent>) => {
    if (!onSelectBeacon) return;
    e.stopPropagation();
    const idx = e.instanceId;
    if (typeof idx !== "number" || idx < 0 || idx >= layout.structures.length) return;
    const beaconId = layout.structures[idx].beaconId;
    if (!beaconId) return;
    const beacon = beaconById.get(beaconId);
    if (beacon) onSelectBeacon(beacon);
  };

  return (
    <group
      name="zone-future-horizon"
      position={[layout.anchor[0], layout.anchor[1], layout.anchor[2]]}
    >
      {/* Draw call 1: Instanced North-Star observatory deck, central plinth, 3 beacon pillars & milestone pylons */}
      {layout.structures.length > 0 && (
        <instancedMesh
          ref={structuresRef}
          key={`horizon-structures-${layout.structures.length}`}
          args={[undefined, undefined, layout.structures.length]}
          name="horizon-deck-and-beacons"
          onClick={onSelectBeacon ? handleStructureClick : undefined}
        >
          <cylinderGeometry args={[0.88, 1.0, 1.0, 8]} />
          <meshStandardMaterial
            roughness={0.42}
            metalness={0.32}
            emissive="#0f172a"
            emissiveIntensity={0.3}
            flatShading
          />
        </instancedMesh>
      )}

      {/* Draw call 2: Instanced observatory telescope aperture rings & per-beacon horizon milestone rings */}
      {layout.rings.length > 0 && (
        <instancedMesh
          ref={ringsRef}
          key={`horizon-rings-${layout.rings.length}`}
          args={[undefined, undefined, layout.rings.length]}
          name="horizon-telescope-rings"
        >
          <torusGeometry args={[1, 0.045, 10, 48]} />
          <meshBasicMaterial toneMapped={false} />
        </instancedMesh>
      )}
    </group>
  );
}
