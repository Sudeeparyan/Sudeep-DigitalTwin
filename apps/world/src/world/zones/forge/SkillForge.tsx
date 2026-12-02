// Zone 4: Skill Forge 3D mastery monoliths & orbital mastery rings (SDT-WLD-005).
// Strictly <= 3 draw calls (AGENTS.md R14):
//   1. Merged vertex-colored octagonal forge deck, constellation guide rings, radial spokes & underside rock
//   2. InstancedMesh of faceted crystal skill monoliths (scaled & colored by pure-domain XP/mastery tier)
//   3. InstancedMesh of animated orbital mastery rings (ring count driven by unlocked mastery tier)
import { useFrame, type ThreeEvent } from "@react-three/fiber";
import { useEffect, useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import type { Biography } from "../../../../../../packages/world-data/generated/ts/biography";
import type { RepoList } from "../../../../../../packages/world-data/generated/ts/repo-list";
import { worldState } from "../../worldState";
import {
  buildSkillForgeLayout,
  defaultForgeBiography,
  defaultForgeRepos,
  SKILL_FORGE_ANCHOR,
  type ProgressionSignals,
  type SkillForgeLayout,
  type SkillMonolith,
  type Vec3,
} from "./model";

export interface SkillForgeProps {
  /** Public biography data (defaults to packages/world-data/biography/biography.json). */
  readonly biography?: Biography;
  /** Public GitHub repo catalog (defaults to packages/world-data/repos/repos.json). */
  readonly repos?: RepoList;
  /** World-space East-sector anchor (defaults to [40, 0, 0]). */
  readonly anchor?: Vec3;
  /** Optional deterministic activity/streak XP boost signals. */
  readonly signals?: ProgressionSignals;
  /** Animate orbital mastery rings using deterministic worldState.simTime (default true). */
  readonly animate?: boolean;
  /** Fired when a visitor clicks a crystal skill monolith. */
  readonly onSelectMonolith?: (monolith: SkillMonolith) => void;
  /** Fired whenever the pure-domain layout is computed. */
  readonly onLayoutReady?: (layout: SkillForgeLayout) => void;
}

const _m = new THREE.Matrix4();
const _q = new THREE.Quaternion();
const _p = new THREE.Vector3();
const _s = new THREE.Vector3();
const _e = new THREE.Euler();
const _c = new THREE.Color();

function coloured(geo: THREE.BufferGeometry, hex: string): THREE.BufferGeometry {
  const nonIndexed = geo.index ? geo.toNonIndexed() : geo;
  const col = new THREE.Color(hex);
  const n = nonIndexed.attributes.position.count;
  const arr = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) {
    arr[i * 3] = col.r;
    arr[i * 3 + 1] = col.g;
    arr[i * 3 + 2] = col.b;
  }
  nonIndexed.setAttribute("color", new THREE.BufferAttribute(arr, 3));
  nonIndexed.deleteAttribute("uv");
  return nonIndexed;
}

/** Draw call 1: single merged octagonal Forge deck + constellation rings + spokes + floating rock underside. */
function buildForgeDeckGeometry(layout: SkillForgeLayout): THREE.BufferGeometry {
  const r = layout.deckRadius;
  const parts: THREE.BufferGeometry[] = [
    coloured(new THREE.CylinderGeometry(r, r - 0.85, 0.75, 8).translate(0, -0.375, 0), "#1e293b"),
    coloured(
      new THREE.ConeGeometry(r - 0.85, 8.2, 8, 2, true).rotateX(Math.PI).translate(0, -4.85, 0),
      "#2d3756",
    ),
    // Central forge anvil plinth
    coloured(new THREE.CylinderGeometry(2.1, 2.55, 0.65, 6).translate(0, 0.325, 0), "#334155"),
    // Inlaid constellation guide rings
    coloured(new THREE.RingGeometry(3.6, 3.82, 48).rotateX(-Math.PI / 2).translate(0, 0.016, 0), "#38bdf8"),
    coloured(
      new THREE.RingGeometry(layout.ringRadius - 0.14, layout.ringRadius + 0.14, 64)
        .rotateX(-Math.PI / 2)
        .translate(0, 0.016, 0),
      "#5eead4",
    ),
    coloured(
      new THREE.RingGeometry(r - 0.35, r - 0.08, 64).rotateX(-Math.PI / 2).translate(0, 0.016, 0),
      "#475569",
    ),
  ];

  // Radial constellation energy conduits linking the central anvil to every skill monolith pad.
  for (const monolith of layout.monoliths) {
    const spokeLen = Math.max(0.5, layout.ringRadius - 2.1);
    const midR = 2.1 + spokeLen * 0.5;
    const spoke = new THREE.BoxGeometry(spokeLen, 0.04, 0.18)
      .rotateY(-monolith.angleRad)
      .translate(Math.cos(monolith.angleRad) * midR, 0.02, Math.sin(monolith.angleRad) * midR);
    parts.push(coloured(spoke, monolith.colorHex));
  }

  const merged = mergeGeometries(parts);
  parts.forEach((g) => g.dispose());
  if (!merged) {
    throw new Error("Failed to build SkillForge merged deck geometry");
  }
  return merged;
}

/** Unit-height (y in [0, 1]) faceted hexagonal crystal monolith geometry (shaft + pyramidal crown). */
function buildCrystalMonolithGeometry(): THREE.BufferGeometry {
  const shaft = new THREE.CylinderGeometry(0.62, 0.96, 0.78, 6).translate(0, 0.39, 0);
  const crown = new THREE.ConeGeometry(0.62, 0.22, 6).translate(0, 0.89, 0);
  const nonIndexedParts = [shaft, crown].map((g) => {
    const out = g.index ? g.toNonIndexed() : g;
    out.deleteAttribute("uv");
    return out;
  });
  const merged = mergeGeometries(nonIndexedParts);
  shaft.dispose();
  crown.dispose();
  nonIndexedParts.forEach((g) => g.dispose());
  if (!merged) {
    throw new Error("Failed to build SkillForge crystal monolith geometry");
  }
  return merged;
}

export function SkillForge({
  biography = defaultForgeBiography,
  repos = defaultForgeRepos,
  anchor = SKILL_FORGE_ANCHOR,
  signals,
  animate = true,
  onSelectMonolith,
  onLayoutReady,
}: SkillForgeProps) {
  const layout = useMemo(
    () => buildSkillForgeLayout(biography, repos, { anchor, signals }),
    [biography, repos, anchor, signals],
  );

  useEffect(() => {
    onLayoutReady?.(layout);
  }, [layout, onLayoutReady]);

  const deckGeometry = useMemo(() => buildForgeDeckGeometry(layout), [layout]);
  const crystalGeometry = useMemo(() => buildCrystalMonolithGeometry(), []);

  useEffect(() => {
    return () => {
      deckGeometry.dispose();
    };
  }, [deckGeometry]);

  useEffect(() => {
    return () => {
      crystalGeometry.dispose();
    };
  }, [crystalGeometry]);

  const monolithsRef = useRef<THREE.InstancedMesh>(null);
  const ringsRef = useRef<THREE.InstancedMesh>(null);

  useLayoutEffect(() => {
    const mesh = monolithsRef.current;
    if (mesh && layout.monoliths.length > 0) {
      layout.monoliths.forEach((monolith, i) => {
        _p.set(monolith.localPosition[0], monolith.localPosition[1], monolith.localPosition[2]);
        _e.set(0, -monolith.angleRad, 0);
        _q.setFromEuler(_e);
        _s.set(monolith.radius, monolith.height, monolith.radius);
        mesh.setMatrixAt(i, _m.compose(_p, _q, _s));
        _c.set(monolith.colorHex);
        mesh.setColorAt(i, _c);
      });
      mesh.instanceMatrix.needsUpdate = true;
      if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
      mesh.computeBoundingSphere();
    }

    const ringMesh = ringsRef.current;
    if (ringMesh && layout.orbitalRings.length > 0) {
      layout.orbitalRings.forEach((ring, i) => {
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
    if (!ringMesh || layout.orbitalRings.length === 0) return;

    const t = worldState.simTime;
    layout.orbitalRings.forEach((ring, i) => {
      const bobY = Math.sin(t * 0.9 + ring.phase) * 0.14;
      _p.set(ring.localPosition[0], ring.localPosition[1] + bobY, ring.localPosition[2]);
      _e.set(
        Math.PI / 2 + ring.tiltX + Math.sin(t * 0.45 + ring.phase) * 0.08,
        ring.phase + t * ring.spinSpeed,
        ring.tiltZ,
      );
      _q.setFromEuler(_e);
      _s.set(ring.radius, ring.radius, ring.radius);
      ringMesh.setMatrixAt(i, _m.compose(_p, _q, _s));
    });
    ringMesh.instanceMatrix.needsUpdate = true;
  });

  const handleMonolithClick = (e: ThreeEvent<MouseEvent>) => {
    if (!onSelectMonolith) return;
    e.stopPropagation();
    const idx = e.instanceId;
    if (typeof idx !== "number" || idx < 0 || idx >= layout.monoliths.length) return;
    onSelectMonolith(layout.monoliths[idx]);
  };

  return (
    <group
      name="zone-skill-forge"
      position={[layout.anchor[0], layout.anchor[1], layout.anchor[2]]}
    >
      {/* Draw call 1: Merged octagonal Skill Forge deck, constellation rings & radial conduits */}
      <mesh geometry={deckGeometry} name="forge-deck">
        <meshStandardMaterial vertexColors roughness={0.78} metalness={0.18} />
      </mesh>

      {/* Draw call 2: Instanced crystal skill monoliths */}
      {layout.monoliths.length > 0 && (
        <instancedMesh
          ref={monolithsRef}
          key={`forge-monoliths-${layout.monoliths.length}`}
          args={[crystalGeometry, undefined, layout.monoliths.length]}
          name="forge-monoliths"
          onClick={onSelectMonolith ? handleMonolithClick : undefined}
        >
          <meshStandardMaterial
            roughness={0.28}
            metalness={0.35}
            emissive="#0f172a"
            emissiveIntensity={0.35}
            flatShading
          />
        </instancedMesh>
      )}

      {/* Draw call 3: Instanced orbital mastery rings */}
      {layout.orbitalRings.length > 0 && (
        <instancedMesh
          ref={ringsRef}
          key={`forge-mastery-rings-${layout.orbitalRings.length}`}
          args={[undefined, undefined, layout.orbitalRings.length]}
          name="forge-mastery-rings"
        >
          <torusGeometry args={[1, 0.04, 10, 48]} />
          <meshBasicMaterial toneMapped={false} />
        </instancedMesh>
      )}
    </group>
  );
}
