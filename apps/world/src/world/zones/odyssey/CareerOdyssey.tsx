// React Three Fiber Career Odyssey (Zone 2) renderer (SDT-WLD-003, AGENTS.md R13/R14).
// Renders the 5-era chronological skyway — deck slabs, milestone portal arches, beacon orbs,
// era progression line, and interactive kiosks — in strictly <= 5 instanced draw calls.
import { useFrame, type ThreeEvent } from "@react-three/fiber";
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { worldState } from "../../worldState";
import {
  buildCareerOdysseyModel,
  defaultCareerOdysseyModel,
  handleOdysseyKey,
  type CareerOdysseyModel,
  type OdysseyBiography,
  type OdysseyDrawCallBudget,
  type OdysseyEra,
  type OdysseyMilestone,
  type OdysseySelectionState,
} from "./model";

export interface OdysseySelectionSnapshot extends OdysseySelectionState {
  readonly milestone: OdysseyMilestone | null;
  readonly era: OdysseyEra | null;
}

/** Lightweight store allowing HUD overlays to subscribe to milestone selection without useFrame re-renders. */
export const odysseySelectionStore = {
  snapshot: {
    selectedMilestoneId: null,
    selectedEraSlug: null,
    hoveredMilestoneId: null,
    milestone: null,
    era: null,
  } as OdysseySelectionSnapshot,
  listeners: new Set<() => void>(),
  subscribe(listener: () => void): () => void {
    odysseySelectionStore.listeners.add(listener);
    return () => {
      odysseySelectionStore.listeners.delete(listener);
    };
  },
  publish(snapshot: OdysseySelectionSnapshot): void {
    odysseySelectionStore.snapshot = snapshot;
    odysseySelectionStore.listeners.forEach((fn) => fn());
  },
};

export interface CareerOdysseyProps {
  /** Prebuilt pure-domain model (defaults to defaultCareerOdysseyModel from biography.json). */
  readonly model?: CareerOdysseyModel;
  /** Optional custom biography input used when `model` is not supplied. */
  readonly biography?: OdysseyBiography;
  /** Optional world-space offset for the entire zone (default [0, 0, 0]; model already anchors at (-24, 0, 24)). */
  readonly position?: readonly [number, number, number];
  /** Optional controlled selected milestone ID. */
  readonly selectedMilestoneId?: string | null;
  /** Enable keyboard navigation (ArrowLeft/ArrowRight, 1..5 era jump, Escape) when mounted (default true). */
  readonly enableKeyboard?: boolean;
  /** Gently bob & pulse beacon orbs in useFrame (default true). */
  readonly animate?: boolean;
  /** Fired whenever a visitor selects a milestone via touch/click or keyboard. */
  readonly onSelectMilestone?: (milestone: OdysseyMilestone | null, era: OdysseyEra | null) => void;
  /** Fired on mount / model update with the exact instanced draw-call budget (<= 5). */
  readonly onBudgetReport?: (budget: OdysseyDrawCallBudget) => void;
}

// Reusable scratch math objects (zero allocations inside useLayoutEffect / useFrame).
const UP = new THREE.Vector3(0, 1, 0);
const _mat = new THREE.Matrix4();
const _pos = new THREE.Vector3();
const _quat = new THREE.Quaternion();
const _scale = new THREE.Vector3();
const _euler = new THREE.Euler();
const _dir = new THREE.Vector3();
const _col = new THREE.Color();
const _highlight = new THREE.Color("#ffffff");

function normalizePart(geo: THREE.BufferGeometry): THREE.BufferGeometry {
  const nonIndexed = geo.index ? geo.toNonIndexed() : geo;
  nonIndexed.deleteAttribute("uv");
  if (!nonIndexed.attributes.normal) {
    nonIndexed.computeVertexNormals();
  }
  return nonIndexed;
}

/** Single merged portal arch geometry (left pillar + right pillar + overhead crown beam + cap). */
function buildPortalArchGeometry(): THREE.BufferGeometry {
  const halfSpan = 2.15;
  const pillarHeight = 3.7;
  const parts: THREE.BufferGeometry[] = [
    normalizePart(new THREE.BoxGeometry(0.38, pillarHeight, 0.42).translate(-halfSpan, pillarHeight / 2, 0)),
    normalizePart(new THREE.BoxGeometry(0.38, pillarHeight, 0.42).translate(halfSpan, pillarHeight / 2, 0)),
    normalizePart(new THREE.BoxGeometry(halfSpan * 2 + 0.64, 0.36, 0.5).translate(0, pillarHeight + 0.16, 0)),
    normalizePart(new THREE.BoxGeometry(halfSpan * 1.4, 0.22, 0.32).translate(0, pillarHeight + 0.44, 0)),
  ];
  const merged = mergeGeometries(parts);
  parts.forEach((p) => p.dispose());
  if (!merged) {
    throw new Error("Failed to build CareerOdyssey portal arch geometry");
  }
  return merged;
}

/** Single merged interactive kiosk geometry (pedestal column + tilted display screen slab). */
function buildKioskGeometry(): THREE.BufferGeometry {
  const parts: THREE.BufferGeometry[] = [
    normalizePart(new THREE.CylinderGeometry(0.18, 0.28, 1.15, 10).translate(0, 0, 0)),
    normalizePart(
      new THREE.BoxGeometry(0.95, 0.62, 0.08).rotateX(-0.35).translate(0, 0.78, 0.06),
    ),
  ];
  const merged = mergeGeometries(parts);
  parts.forEach((p) => p.dispose());
  if (!merged) {
    throw new Error("Failed to build CareerOdyssey kiosk geometry");
  }
  return merged;
}

export function CareerOdyssey({
  model: providedModel,
  biography,
  position = [0, 0, 0],
  selectedMilestoneId: controlledSelection,
  enableKeyboard = true,
  animate = true,
  onSelectMilestone,
  onBudgetReport,
}: CareerOdysseyProps) {
  const model = useMemo<CareerOdysseyModel>(() => {
    if (providedModel) return providedModel;
    if (biography) return buildCareerOdysseyModel(biography);
    return defaultCareerOdysseyModel;
  }, [providedModel, biography]);

  const [internalSelectedId, setInternalSelectedId] = useState<string | null>(null);
  const [hoveredId, setHoveredId] = useState<string | null>(null);

  const activeSelectedId = controlledSelection !== undefined ? controlledSelection : internalSelectedId;

  const milestoneById = useMemo(() => {
    const map = new Map<string, OdysseyMilestone>();
    for (const m of model.milestones) map.set(m.id, m);
    return map;
  }, [model.milestones]);

  const eraBySlug = useMemo(() => {
    const map = new Map<string, OdysseyEra>();
    for (const e of model.eras) map.set(e.slug, e);
    return map;
  }, [model.eras]);

  const selectById = useCallback(
    (milestoneId: string | null) => {
      if (controlledSelection === undefined) {
        setInternalSelectedId(milestoneId);
      }
      const milestone = milestoneId ? (milestoneById.get(milestoneId) ?? null) : null;
      const era = milestone ? (eraBySlug.get(milestone.eraSlug) ?? null) : null;
      onSelectMilestone?.(milestone, era);
    },
    [controlledSelection, milestoneById, eraBySlug, onSelectMilestone],
  );

  // Publish selection & hover updates to the store for HUD consumers.
  useEffect(() => {
    const milestone = activeSelectedId ? (milestoneById.get(activeSelectedId) ?? null) : null;
    const era = milestone ? (eraBySlug.get(milestone.eraSlug) ?? null) : null;
    odysseySelectionStore.publish({
      selectedMilestoneId: activeSelectedId,
      selectedEraSlug: milestone?.eraSlug ?? null,
      hoveredMilestoneId: hoveredId,
      milestone,
      era,
    });
  }, [activeSelectedId, hoveredId, milestoneById, eraBySlug]);

  useEffect(() => {
    onBudgetReport?.(model.drawCallBudget);
  }, [model.drawCallBudget, onBudgetReport]);

  // Keyboard interaction: ArrowLeft/ArrowRight, [/], 1..5 era jump, Escape clear.
  useEffect(() => {
    if (!enableKeyboard || typeof window === "undefined") return;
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
      const result = handleOdysseyKey(model, activeSelectedId, event.key);
      if (result.handled) {
        selectById(result.milestoneId);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [enableKeyboard, model, activeSelectedId, selectById]);

  // Shared geometries built once and disposed cleanly on unmount.
  const deckGeo = useMemo(() => new THREE.BoxGeometry(1, 1, 1), []);
  const archGeo = useMemo(buildPortalArchGeometry, []);
  const beaconGeo = useMemo(() => new THREE.OctahedronGeometry(1, 1), []);
  const segmentGeo = useMemo(() => new THREE.CylinderGeometry(0.08, 0.08, 1, 8), []);
  const kioskGeo = useMemo(buildKioskGeometry, []);

  useEffect(() => {
    return () => {
      deckGeo.dispose();
      archGeo.dispose();
      beaconGeo.dispose();
      segmentGeo.dispose();
      kioskGeo.dispose();
    };
  }, [deckGeo, archGeo, beaconGeo, segmentGeo, kioskGeo]);

  const decksRef = useRef<THREE.InstancedMesh>(null);
  const archesRef = useRef<THREE.InstancedMesh>(null);
  const beaconsRef = useRef<THREE.InstancedMesh>(null);
  const lineRef = useRef<THREE.InstancedMesh>(null);
  const kiosksRef = useRef<THREE.InstancedMesh>(null);

  // Populate static instance matrices and era/selection colors (draw calls 1..5).
  useLayoutEffect(() => {
    // 1. Skyway deck slabs (stepping decks + milestone plazas)
    if (decksRef.current) {
      model.decks.forEach((deck, i) => {
        _pos.set(deck.position.x, deck.position.y, deck.position.z);
        _euler.set(0, deck.yaw, 0);
        _quat.setFromEuler(_euler);
        _scale.set(deck.width, deck.thickness, deck.depth);
        decksRef.current!.setMatrixAt(i, _mat.compose(_pos, _quat, _scale));

        _col.set(deck.colorHex);
        if (deck.milestoneId && deck.milestoneId === activeSelectedId) {
          _col.lerp(_highlight, 0.35);
        } else if (deck.milestoneId && deck.milestoneId === hoveredId) {
          _col.lerp(_highlight, 0.18);
        }
        decksRef.current!.setColorAt(i, _col);
      });
      decksRef.current.instanceMatrix.needsUpdate = true;
      if (decksRef.current.instanceColor) decksRef.current.instanceColor.needsUpdate = true;
      decksRef.current.computeBoundingSphere();
    }

    // 2. Milestone portal arches
    if (archesRef.current) {
      model.arches.forEach((arch, i) => {
        _pos.set(arch.position.x, arch.position.y, arch.position.z);
        _euler.set(0, arch.yaw, 0);
        _quat.setFromEuler(_euler);
        _scale.set(arch.scale, arch.scale, arch.scale);
        archesRef.current!.setMatrixAt(i, _mat.compose(_pos, _quat, _scale));

        _col.set(arch.colorHex);
        if (arch.milestoneId === activeSelectedId) {
          _col.lerp(_highlight, 0.42);
        } else if (arch.milestoneId === hoveredId) {
          _col.lerp(_highlight, 0.2);
        }
        archesRef.current!.setColorAt(i, _col);
      });
      archesRef.current.instanceMatrix.needsUpdate = true;
      if (archesRef.current.instanceColor) archesRef.current.instanceColor.needsUpdate = true;
      archesRef.current.computeBoundingSphere();
    }

    // 3. Initial beacon orb matrices & colors
    if (beaconsRef.current) {
      model.beacons.forEach((beacon, i) => {
        const isSelected = beacon.milestoneId === activeSelectedId;
        const r = beacon.radius * (isSelected ? 1.28 : 1.0);
        _pos.set(beacon.position.x, beacon.position.y, beacon.position.z);
        _scale.set(r, r, r);
        beaconsRef.current!.setMatrixAt(i, _mat.compose(_pos, _quat.identity(), _scale));

        _col.set(beacon.colorHex);
        if (isSelected) _col.lerp(_highlight, 0.5);
        beaconsRef.current!.setColorAt(i, _col);
      });
      beaconsRef.current.instanceMatrix.needsUpdate = true;
      if (beaconsRef.current.instanceColor) beaconsRef.current.instanceColor.needsUpdate = true;
      beaconsRef.current.computeBoundingSphere();
    }

    // 4. Era progression line segments connecting consecutive skyway decks
    if (lineRef.current) {
      model.progressionSegments.forEach((seg, i) => {
        _pos.set(seg.midpoint.x, seg.midpoint.y, seg.midpoint.z);
        _dir.set(seg.direction.x, seg.direction.y, seg.direction.z).normalize();
        _quat.setFromUnitVectors(UP, _dir);
        _scale.set(1, seg.length, 1);
        lineRef.current!.setMatrixAt(i, _mat.compose(_pos, _quat, _scale));

        _col.set(seg.colorHex);
        lineRef.current!.setColorAt(i, _col);
      });
      lineRef.current.instanceMatrix.needsUpdate = true;
      if (lineRef.current.instanceColor) lineRef.current.instanceColor.needsUpdate = true;
      lineRef.current.computeBoundingSphere();
    }

    // 5. Interactive touch/keyboard kiosk pedestals
    if (kiosksRef.current) {
      model.kiosks.forEach((kiosk, i) => {
        const isSelected = kiosk.milestoneId === activeSelectedId;
        const s = isSelected ? 1.12 : 1.0;
        _pos.set(kiosk.position.x, kiosk.position.y, kiosk.position.z);
        _euler.set(0, kiosk.yaw, 0);
        _quat.setFromEuler(_euler);
        _scale.set(s, s, s);
        kiosksRef.current!.setMatrixAt(i, _mat.compose(_pos, _quat, _scale));

        _col.set(kiosk.colorHex);
        if (isSelected) _col.lerp(_highlight, 0.45);
        else if (kiosk.milestoneId === hoveredId) _col.lerp(_highlight, 0.22);
        kiosksRef.current!.setColorAt(i, _col);
      });
      kiosksRef.current.instanceMatrix.needsUpdate = true;
      if (kiosksRef.current.instanceColor) kiosksRef.current.instanceColor.needsUpdate = true;
      kiosksRef.current.computeBoundingSphere();
    }
  }, [model, activeSelectedId, hoveredId]);

  // Subtle deterministic beacon orb hover & spin animation (zero allocations).
  useFrame(() => {
    if (!animate || !beaconsRef.current || model.beacons.length === 0) return;
    const t = worldState.simTime;
    model.beacons.forEach((beacon, i) => {
      const isSelected = beacon.milestoneId === activeSelectedId;
      const bob = Math.sin(t * 1.8 + beacon.phaseOffset) * 0.22;
      const pulse = 1 + Math.sin(t * 2.6 + beacon.phaseOffset) * (isSelected ? 0.14 : 0.06);
      const r = beacon.radius * (isSelected ? 1.28 : 1.0) * pulse;
      _pos.set(beacon.position.x, beacon.position.y + bob, beacon.position.z);
      _euler.set(t * 0.4 + beacon.phaseOffset, t * 0.8 + beacon.phaseOffset, 0);
      _quat.setFromEuler(_euler);
      _scale.set(r, r, r);
      beaconsRef.current!.setMatrixAt(i, _mat.compose(_pos, _quat, _scale));
    });
    beaconsRef.current.instanceMatrix.needsUpdate = true;
  });

  // Pointer / touch handlers for interactive milestones.
  const handleDeckClick = (event: ThreeEvent<MouseEvent>) => {
    const idx = event.instanceId;
    if (typeof idx !== "number") return;
    const deck = model.decks[idx];
    if (!deck?.milestoneId) return;
    event.stopPropagation();
    selectById(deck.milestoneId);
  };

  const handleArchClick = (event: ThreeEvent<MouseEvent>) => {
    const idx = event.instanceId;
    if (typeof idx !== "number") return;
    const arch = model.arches[idx];
    if (!arch) return;
    event.stopPropagation();
    selectById(arch.milestoneId);
  };

  const handleBeaconClick = (event: ThreeEvent<MouseEvent>) => {
    const idx = event.instanceId;
    if (typeof idx !== "number") return;
    const beacon = model.beacons[idx];
    if (!beacon) return;
    event.stopPropagation();
    selectById(beacon.milestoneId);
  };

  const handleKioskClick = (event: ThreeEvent<MouseEvent>) => {
    const idx = event.instanceId;
    if (typeof idx !== "number") return;
    const kiosk = model.kiosks[idx];
    if (!kiosk) return;
    event.stopPropagation();
    selectById(kiosk.milestoneId);
  };

  const handleKioskHover = (event: ThreeEvent<PointerEvent>) => {
    const idx = event.instanceId;
    if (typeof idx !== "number") return;
    const kiosk = model.kiosks[idx];
    if (!kiosk) return;
    event.stopPropagation();
    setHoveredId(kiosk.milestoneId);
  };

  const handleHoverClear = () => {
    setHoveredId(null);
  };

  return (
    <group name="career-odyssey" position={[position[0], position[1], position[2]]}>
      {/* Draw call 1: Instanced glowing skyway deck slabs (stepping bridges + milestone plazas) */}
      {model.decks.length > 0 && (
        <instancedMesh
          ref={decksRef}
          key={`odyssey-decks-${model.decks.length}`}
          name="odyssey-decks"
          args={[deckGeo, undefined, model.decks.length]}
          onClick={handleDeckClick}
        >
          <meshStandardMaterial
            color="#ffffff"
            emissive="#1e293b"
            emissiveIntensity={0.45}
            roughness={0.42}
            metalness={0.28}
          />
        </instancedMesh>
      )}

      {/* Draw call 2: Instanced milestone portal arches */}
      {model.arches.length > 0 && (
        <instancedMesh
          ref={archesRef}
          key={`odyssey-arches-${model.arches.length}`}
          name="odyssey-arches"
          args={[archGeo, undefined, model.arches.length]}
          onClick={handleArchClick}
        >
          <meshStandardMaterial
            color="#ffffff"
            emissive="#0f172a"
            emissiveIntensity={0.35}
            roughness={0.35}
            metalness={0.45}
          />
        </instancedMesh>
      )}

      {/* Draw call 3: Instanced glowing beacon orbs */}
      {model.beacons.length > 0 && (
        <instancedMesh
          ref={beaconsRef}
          key={`odyssey-beacons-${model.beacons.length}`}
          name="odyssey-beacons"
          args={[beaconGeo, undefined, model.beacons.length]}
          onClick={handleBeaconClick}
        >
          <meshBasicMaterial toneMapped={false} />
        </instancedMesh>
      )}

      {/* Draw call 4: Instanced era progression line spine */}
      {model.progressionSegments.length > 0 && (
        <instancedMesh
          ref={lineRef}
          key={`odyssey-line-${model.progressionSegments.length}`}
          name="odyssey-progression-line"
          args={[segmentGeo, undefined, model.progressionSegments.length]}
        >
          <meshBasicMaterial toneMapped={false} />
        </instancedMesh>
      )}

      {/* Draw call 5: Instanced interactive milestone kiosks (touch + keyboard) */}
      {model.kiosks.length > 0 && (
        <instancedMesh
          ref={kiosksRef}
          key={`odyssey-kiosks-${model.kiosks.length}`}
          name="odyssey-kiosks"
          args={[kioskGeo, undefined, model.kiosks.length]}
          onClick={handleKioskClick}
          onPointerOver={handleKioskHover}
          onPointerOut={handleHoverClear}
        >
          <meshStandardMaterial
            color="#ffffff"
            emissive="#1e293b"
            emissiveIntensity={0.4}
            roughness={0.38}
            metalness={0.35}
          />
        </instancedMesh>
      )}
    </group>
  );
}
