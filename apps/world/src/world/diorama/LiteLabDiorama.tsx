// Interactive Lite Lab 3D Codebase Diorama (SDT-WLD-004, AGENTS.md R14).
// Renders any sdt.repo-graph/1 graph in strictly <= 4 draw calls:
//   1. InstancedMesh: district base pads
//   2. InstancedMesh: module towers (scaled by loc/fn, coloured by language)
//   3. InstancedMesh: green test-coverage shield halos (sh > 0 only)
//   4. LineSegments:  quadratic Bezier dependency arcs
import { useFrame, type ThreeEvent } from "@react-three/fiber";
import { useEffect, useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import type { RepoGraph } from "../../../../../packages/world-data/generated/ts/repo-graph";
import { worldState } from "../worldState";
import {
  buildDioramaLayout,
  type DioramaArcSpline,
  type DioramaLayout,
  type DioramaLayoutOptions,
  type DioramaTower,
} from "./layout";

export interface LiteLabDioramaProps {
  /** Any sdt.repo-graph/1 document from packages/world-data/repo-graphs/. */
  graph: RepoGraph;
  /** Local or world-space origin of this diorama (default [0, 0, 0]). */
  position?: readonly [number, number, number];
  /** Optional uniform XZ radius cap to fit onto a staging pad (metres). */
  fitRadius?: number;
  /** Optional layout spacing overrides. */
  layoutOptions?: Omit<DioramaLayoutOptions, "fitRadius">;
  /** Highlight a selected module tower by node id (e.g. "n4"). */
  selectedNodeId?: string | null;
  /** Called when a visitor clicks a module tower in 3D. */
  onSelectNode?: (tower: DioramaTower) => void;
  /** Called whenever a new diorama layout is computed. */
  onLayoutReady?: (layout: DioramaLayout) => void;
  /** Gently hover/rotate shield halos (default true). */
  animate?: boolean;
}

const _m = new THREE.Matrix4();
const _q = new THREE.Quaternion();
const _spin = new THREE.Quaternion();
const _p = new THREE.Vector3();
const _s = new THREE.Vector3();
const _col = new THREE.Color();
const _highlight = new THREE.Color("#ffffff");
const _axisY = new THREE.Vector3(0, 1, 0);
const _flatTorusQ = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), Math.PI / 2);

function buildArcLineGeometry(arcs: readonly DioramaArcSpline[]): THREE.BufferGeometry | null {
  let segmentCount = 0;
  for (const arc of arcs) {
    if (arc.points.length >= 2) segmentCount += arc.points.length - 1;
  }
  if (segmentCount === 0) return null;

  const positions = new Float32Array(segmentCount * 2 * 3);
  const colors = new Float32Array(segmentCount * 2 * 3);
  const c = new THREE.Color();
  let offset = 0;

  for (const arc of arcs) {
    c.set(arc.color);
    for (let i = 0; i < arc.points.length - 1; i++) {
      const a = arc.points[i];
      const b = arc.points[i + 1];
      positions[offset] = a[0];
      positions[offset + 1] = a[1];
      positions[offset + 2] = a[2];
      colors[offset] = c.r;
      colors[offset + 1] = c.g;
      colors[offset + 2] = c.b;
      offset += 3;

      positions[offset] = b[0];
      positions[offset + 1] = b[1];
      positions[offset + 2] = b[2];
      colors[offset] = c.r;
      colors[offset + 1] = c.g;
      colors[offset + 2] = c.b;
      offset += 3;
    }
  }

  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  geometry.setAttribute("color", new THREE.BufferAttribute(colors, 3));
  geometry.computeBoundingSphere();
  return geometry;
}

export function LiteLabDiorama({
  graph,
  position = [0, 0, 0],
  fitRadius,
  layoutOptions,
  selectedNodeId = null,
  onSelectNode,
  onLayoutReady,
  animate = true,
}: LiteLabDioramaProps) {
  const layout = useMemo(
    () =>
      buildDioramaLayout(graph, {
        ...layoutOptions,
        ...(fitRadius !== undefined ? { fitRadius } : {}),
      }),
    [graph, fitRadius, layoutOptions],
  );

  useEffect(() => {
    onLayoutReady?.(layout);
  }, [layout, onLayoutReady]);

  const padsRef = useRef<THREE.InstancedMesh>(null);
  const towersRef = useRef<THREE.InstancedMesh>(null);
  const shieldsRef = useRef<THREE.InstancedMesh>(null);

  const arcGeometry = useMemo(() => buildArcLineGeometry(layout.arcs), [layout.arcs]);

  useEffect(() => {
    return () => {
      arcGeometry?.dispose();
    };
  }, [arcGeometry]);

  // Populate instanced district pads, module towers, and initial shield halos.
  useLayoutEffect(() => {
    if (padsRef.current && layout.districts.length > 0) {
      layout.districts.forEach((pad, i) => {
        _p.set(pad.x, pad.y, pad.z);
        _s.set(pad.width, pad.height, pad.depth);
        padsRef.current!.setMatrixAt(i, _m.compose(_p, _q.identity(), _s));
        _col.set(pad.color);
        padsRef.current!.setColorAt(i, _col);
      });
      padsRef.current.instanceMatrix.needsUpdate = true;
      if (padsRef.current.instanceColor) padsRef.current.instanceColor.needsUpdate = true;
      padsRef.current.computeBoundingSphere();
    }

    if (towersRef.current && layout.towers.length > 0) {
      layout.towers.forEach((tower, i) => {
        const isSelected = selectedNodeId !== null && tower.id === selectedNodeId;
        const boost = isSelected ? 1.08 : 1;
        _p.set(tower.x, tower.y, tower.z);
        _s.set(tower.width * boost, tower.height, tower.depth * boost);
        towersRef.current!.setMatrixAt(i, _m.compose(_p, _q.identity(), _s));
        _col.set(tower.color);
        if (isSelected) _col.lerp(_highlight, 0.35);
        towersRef.current!.setColorAt(i, _col);
      });
      towersRef.current.instanceMatrix.needsUpdate = true;
      if (towersRef.current.instanceColor) towersRef.current.instanceColor.needsUpdate = true;
      towersRef.current.computeBoundingSphere();
    }

    if (shieldsRef.current && layout.shields.length > 0) {
      layout.shields.forEach((shield, i) => {
        _p.set(shield.x, shield.y, shield.z);
        _s.set(shield.radius, shield.radius, shield.radius);
        shieldsRef.current!.setMatrixAt(i, _m.compose(_p, _flatTorusQ, _s));
        _col.set(shield.color);
        shieldsRef.current!.setColorAt(i, _col);
      });
      shieldsRef.current.instanceMatrix.needsUpdate = true;
      if (shieldsRef.current.instanceColor) shieldsRef.current.instanceColor.needsUpdate = true;
      shieldsRef.current.computeBoundingSphere();
    }
  }, [layout, selectedNodeId]);

  // Subtle deterministic animation for test-coverage shield halos (zero React renders).
  useFrame(() => {
    if (!animate || !shieldsRef.current || layout.shields.length === 0) return;
    const t = worldState.simTime;
    layout.shields.forEach((shield, i) => {
      const hover = Math.sin(t * 2.1 + i * 0.7) * 0.04;
      _spin.setFromAxisAngle(_axisY, t * 0.8 + i * 0.5);
      _q.multiplyQuaternions(_spin, _flatTorusQ);
      _p.set(shield.x, shield.y + hover, shield.z);
      _s.set(shield.radius, shield.radius, shield.radius);
      shieldsRef.current!.setMatrixAt(i, _m.compose(_p, _q, _s));
    });
    shieldsRef.current.instanceMatrix.needsUpdate = true;
  });

  const handleTowerClick = (e: ThreeEvent<MouseEvent>) => {
    if (!onSelectNode) return;
    e.stopPropagation();
    const idx = e.instanceId;
    if (typeof idx !== "number" || idx < 0 || idx >= layout.towers.length) return;
    onSelectNode(layout.towers[idx]);
  };

  return (
    <group
      name={`lite-lab-diorama-${layout.repo}`}
      position={[position[0], position[1], position[2]]}
    >
      {/* Draw call 1: Instanced district base pads */}
      {layout.districts.length > 0 && (
        <instancedMesh
          key={`pads-${layout.repo}-${layout.districts.length}`}
          ref={padsRef}
          args={[undefined, undefined, layout.districts.length]}
          name="diorama-district-pads"
        >
          <boxGeometry args={[1, 1, 1]} />
          <meshStandardMaterial roughness={0.74} metalness={0.18} />
        </instancedMesh>
      )}

      {/* Draw call 2: Instanced module towers */}
      {layout.towers.length > 0 && (
        <instancedMesh
          key={`towers-${layout.repo}-${layout.towers.length}`}
          ref={towersRef}
          args={[undefined, undefined, layout.towers.length]}
          name="diorama-module-towers"
          onClick={handleTowerClick}
        >
          <boxGeometry args={[1, 1, 1]} />
          <meshStandardMaterial roughness={0.42} metalness={0.24} />
        </instancedMesh>
      )}

      {/* Draw call 3: Instanced green test-coverage shield halos (only when sh > 0) */}
      {layout.shields.length > 0 && (
        <instancedMesh
          key={`shields-${layout.repo}-${layout.shields.length}`}
          ref={shieldsRef}
          args={[undefined, undefined, layout.shields.length]}
          name="diorama-shield-halos"
        >
          <torusGeometry args={[1, 0.08, 8, 24]} />
          <meshBasicMaterial toneMapped={false} />
        </instancedMesh>
      )}

      {/* Draw call 4: Dependency arc splines (single LineSegments draw call) */}
      {arcGeometry && (
        <lineSegments
          key={`arcs-${layout.repo}-${layout.arcs.length}`}
          geometry={arcGeometry}
          name="diorama-dependency-arcs"
        >
          <lineBasicMaterial vertexColors transparent opacity={0.72} />
        </lineSegments>
      )}
    </group>
  );
}
