// Zone 3: Floating Repo Archipelago Flagship Portals + Interactive Lite Lab Staging Pad (SDT-WLD-004).
// Renders strictly <= 3 Archipelago draw calls:
//   1. InstancedMesh: 12 flagship portal rings (clickable to inspect/swap Lite Lab diorama)
//   2. InstancedMesh: 12 luminous flagship beacon beams
//   3. Single merged mesh: Lite Lab staging pad at (36, 0, -36) + orbital ring guide ribbons
// Combined with <LiteLabDiorama /> (<= 4 draw calls), total Zone 3 budget stays strictly <= 7 draw calls (R14).
import { useFrame, type ThreeEvent } from "@react-three/fiber";
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import type { RepoGraph } from "../../../../../../packages/world-data/generated/ts/repo-graph";
import defaultRagGraph from "../../../../../../packages/world-data/repo-graphs/graphs/DSW-Local-RAG.json";
import { repoList, type WorldRepo } from "../../../domain/repos";
import {
  LiteLabDiorama,
  type DioramaLayout,
  type DioramaTower,
} from "../../diorama";
import { worldState } from "../../worldState";
import {
  LITE_LAB_STAGING_PAD,
  buildArchipelagoModel,
  estimateArchipelagoDrawCalls,
  type ArchipelagoBudgetReport,
  type ArchipelagoFlagshipPortal,
  type ArchipelagoOrbitalGuide,
} from "./model";

export interface RepoArchipelagoProps {
  /** Synced public repo catalog (defaults to packages/world-data/repos/repos.json). */
  repos?: readonly WorldRepo[];
  /** Controlled codebase graph displayed on the Lite Lab staging pad (pass null to hide diorama). */
  activeGraph?: RepoGraph | null;
  /** Optional map of repoName -> RepoGraph enabling click-to-swap on flagship portals. */
  graphsByRepo?: Readonly<Record<string, RepoGraph>>;
  /** Controlled active flagship repo name. */
  selectedRepo?: string | null;
  /** Called when a visitor clicks one of the 12 flagship portal rings. */
  onSelectFlagship?: (portal: ArchipelagoFlagshipPortal) => void;
  /** Called when a visitor clicks a module tower inside the Lite Lab diorama. */
  onSelectNode?: (tower: DioramaTower) => void;
  /** Called when a visitor clicks the Lite Lab staging pad at (36, 0, -36). */
  onStagingPadClick?: () => void;
  /** Reports exact Archipelago + Diorama draw-call budget on mount/graph change. */
  onBudgetReport?: (report: ArchipelagoBudgetReport) => void;
}

const DEFAULT_DIORAMA_GRAPH = defaultRagGraph as unknown as RepoGraph;

const _m = new THREE.Matrix4();
const _q = new THREE.Quaternion();
const _spin = new THREE.Quaternion();
const _p = new THREE.Vector3();
const _s = new THREE.Vector3();
const _col = new THREE.Color();
const _selectedTint = new THREE.Color("#ffffff");
const _axisY = new THREE.Vector3(0, 1, 0);
const _flatTorusQ = new THREE.Quaternion().setFromAxisAngle(
  new THREE.Vector3(1, 0, 0),
  Math.PI / 2,
);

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

/**
 * Single merged static geometry (1 draw call):
 * - Interactive Lite Lab staging pad deck & accent rings at (36, 0, -36)
 * - Orbital guide ring ribbons tracing each occupied repo ring
 */
function buildStagingAndGuidesGeometry(
  guides: readonly ArchipelagoOrbitalGuide[],
): THREE.BufferGeometry {
  const { x, y, z, radius, height } = LITE_LAB_STAGING_PAD;
  const parts: THREE.BufferGeometry[] = [
    colouredGeometry(
      new THREE.CylinderGeometry(radius, radius + 0.4, height, 48).translate(x, y - height / 2, z),
      "#1e293b",
    ),
    colouredGeometry(
      new THREE.RingGeometry(radius - 1.55, radius - 1.3, 64)
        .rotateX(-Math.PI / 2)
        .translate(x, y + 0.015, z),
      "#22d3ee",
    ),
    colouredGeometry(
      new THREE.RingGeometry(radius - 0.3, radius - 0.05, 64)
        .rotateX(-Math.PI / 2)
        .translate(x, y + 0.015, z),
      "#475569",
    ),
  ];

  for (const guide of guides) {
    const inner = Math.max(1, guide.radius - guide.ribbonWidth / 2);
    const outer = guide.radius + guide.ribbonWidth / 2;
    parts.push(
      colouredGeometry(
        new THREE.RingGeometry(inner, outer, 96)
          .rotateX(-Math.PI / 2)
          .translate(0, guide.y, 0),
        guide.color,
      ),
    );
  }

  const merged = mergeGeometries(parts);
  parts.forEach((g) => g.dispose());
  if (!merged) {
    throw new Error("Failed to merge RepoArchipelago staging pad and orbital guide geometry");
  }
  return merged;
}

export function RepoArchipelago({
  repos = repoList.repos,
  activeGraph,
  graphsByRepo,
  selectedRepo: controlledSelectedRepo,
  onSelectFlagship,
  onSelectNode,
  onStagingPadClick,
  onBudgetReport,
}: RepoArchipelagoProps) {
  const model = useMemo(() => buildArchipelagoModel(repos), [repos]);

  const [internalSelectedRepo, setInternalSelectedRepo] = useState<string>(
    DEFAULT_DIORAMA_GRAPH.repo,
  );
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [dioramaDrawCalls, setDioramaDrawCalls] = useState<number>(0);

  const currentRepo = controlledSelectedRepo ?? internalSelectedRepo;

  const resolvedGraph: RepoGraph | null = useMemo(() => {
    if (activeGraph !== undefined) return activeGraph;
    if (graphsByRepo && currentRepo && graphsByRepo[currentRepo]) {
      return graphsByRepo[currentRepo];
    }
    return DEFAULT_DIORAMA_GRAPH;
  }, [activeGraph, graphsByRepo, currentRepo]);

  const stagingAndGuidesGeo = useMemo(
    () => buildStagingAndGuidesGeometry(model.orbitalGuides),
    [model.orbitalGuides],
  );

  useEffect(() => {
    return () => {
      stagingAndGuidesGeo.dispose();
    };
  }, [stagingAndGuidesGeo]);

  const budgetReport = useMemo(
    () =>
      estimateArchipelagoDrawCalls({
        flagshipCount: model.flagships.length,
        dioramaDrawCalls: resolvedGraph ? dioramaDrawCalls : 0,
      }),
    [model.flagships.length, resolvedGraph, dioramaDrawCalls],
  );

  useEffect(() => {
    onBudgetReport?.(budgetReport);
  }, [budgetReport, onBudgetReport]);

  const handleLayoutReady = useCallback((layout: DioramaLayout) => {
    setDioramaDrawCalls(layout.drawCalls.totalDrawCalls);
  }, []);

  const portalsRef = useRef<THREE.InstancedMesh>(null);
  const beaconsRef = useRef<THREE.InstancedMesh>(null);

  useLayoutEffect(() => {
    if (portalsRef.current && model.flagships.length > 0) {
      model.flagships.forEach((portal, i) => {
        const isSelected = portal.repoName === currentRepo;
        const scale = portal.ringRadius * (isSelected ? 1.12 : 1);
        _p.set(portal.portalCenter.x, portal.portalCenter.y, portal.portalCenter.z);
        _s.set(scale, scale, scale);
        portalsRef.current!.setMatrixAt(i, _m.compose(_p, _flatTorusQ, _s));
        _col.set(portal.color);
        if (isSelected) _col.lerp(_selectedTint, 0.4);
        portalsRef.current!.setColorAt(i, _col);
      });
      portalsRef.current.instanceMatrix.needsUpdate = true;
      if (portalsRef.current.instanceColor) portalsRef.current.instanceColor.needsUpdate = true;
      portalsRef.current.computeBoundingSphere();
    }

    if (beaconsRef.current && model.flagships.length > 0) {
      model.flagships.forEach((portal, i) => {
        const isSelected = portal.repoName === currentRepo;
        const height = portal.beaconHeight * (isSelected ? 1.2 : 1);
        const centerY = portal.islandPosition.y + 0.25 + height / 2;
        _p.set(portal.islandPosition.x, centerY, portal.islandPosition.z);
        _s.set(isSelected ? 1.35 : 1, height, isSelected ? 1.35 : 1);
        beaconsRef.current!.setMatrixAt(i, _m.compose(_p, _q.identity(), _s));
        _col.set(portal.color);
        beaconsRef.current!.setColorAt(i, _col);
      });
      beaconsRef.current.instanceMatrix.needsUpdate = true;
      if (beaconsRef.current.instanceColor) beaconsRef.current.instanceColor.needsUpdate = true;
      beaconsRef.current.computeBoundingSphere();
    }
  }, [model.flagships, currentRepo]);

  // Gentle deterministic hover & rotation for flagship portal rings (zero React renders).
  useFrame(() => {
    if (!portalsRef.current || model.flagships.length === 0) return;
    const t = worldState.simTime;
    model.flagships.forEach((portal, i) => {
      const isSelected = portal.repoName === currentRepo;
      const bob = Math.sin(t * 1.4 + i * 0.65) * 0.14;
      const scale = portal.ringRadius * (isSelected ? 1.12 + Math.sin(t * 3.0) * 0.04 : 1);
      _spin.setFromAxisAngle(_axisY, t * (isSelected ? 0.9 : 0.35) + i * 0.4);
      _q.multiplyQuaternions(_spin, _flatTorusQ);
      _p.set(portal.portalCenter.x, portal.portalCenter.y + bob, portal.portalCenter.z);
      _s.set(scale, scale, scale);
      portalsRef.current!.setMatrixAt(i, _m.compose(_p, _q, _s));
    });
    portalsRef.current.instanceMatrix.needsUpdate = true;
  });

  const handlePortalClick = (e: ThreeEvent<MouseEvent>) => {
    e.stopPropagation();
    const idx = e.instanceId;
    if (typeof idx !== "number" || idx < 0 || idx >= model.flagships.length) return;
    const portal = model.flagships[idx];
    if (controlledSelectedRepo === undefined) {
      setInternalSelectedRepo(portal.repoName);
    }
    setSelectedNodeId(null);
    onSelectFlagship?.(portal);
  };

  const handleSelectTower = useCallback(
    (tower: DioramaTower) => {
      setSelectedNodeId(tower.id);
      onSelectNode?.(tower);
    },
    [onSelectNode],
  );

  const handleStagingPadClick = (e: ThreeEvent<MouseEvent>) => {
    if (!onStagingPadClick) return;
    e.stopPropagation();
    onStagingPadClick();
  };

  return (
    <group name="zone-repo-archipelago">
      {/* Draw call 1: Instanced flagship portal rings */}
      {model.flagships.length > 0 && (
        <instancedMesh
          key={`flagship-portals-${model.flagships.length}`}
          ref={portalsRef}
          args={[undefined, undefined, model.flagships.length]}
          name="archipelago-flagship-portals"
          onClick={handlePortalClick}
        >
          <torusGeometry args={[1, 0.085, 10, 32]} />
          <meshStandardMaterial
            emissive="#1d4ed8"
            emissiveIntensity={0.65}
            roughness={0.28}
            metalness={0.35}
          />
        </instancedMesh>
      )}

      {/* Draw call 2: Instanced flagship beacon beams */}
      {model.flagships.length > 0 && (
        <instancedMesh
          key={`flagship-beacons-${model.flagships.length}`}
          ref={beaconsRef}
          args={[undefined, undefined, model.flagships.length]}
          name="archipelago-flagship-beacons"
        >
          <cylinderGeometry args={[0.14, 0.28, 1, 8, 1, true]} />
          <meshBasicMaterial
            transparent
            opacity={0.42}
            depthWrite={false}
            toneMapped={false}
            side={THREE.DoubleSide}
          />
        </instancedMesh>
      )}

      {/* Draw call 3: Merged Lite Lab staging pad at (36, 0, -36) + orbital guide rings */}
      <mesh
        geometry={stagingAndGuidesGeo}
        name="archipelago-staging-and-guides"
        onClick={handleStagingPadClick}
      >
        <meshStandardMaterial vertexColors roughness={0.72} metalness={0.2} side={THREE.DoubleSide} />
      </mesh>

      {/* Interactive Lite Lab 3D Codebase Diorama hosted on the staging pad (<= 4 draw calls) */}
      {resolvedGraph && (
        <LiteLabDiorama
          graph={resolvedGraph}
          position={[LITE_LAB_STAGING_PAD.x, LITE_LAB_STAGING_PAD.y + 0.02, LITE_LAB_STAGING_PAD.z]}
          fitRadius={LITE_LAB_STAGING_PAD.dioramaFitRadius}
          selectedNodeId={selectedNodeId}
          onSelectNode={handleSelectTower}
          onLayoutReady={handleLayoutReady}
        />
      )}
    </group>
  );
}
