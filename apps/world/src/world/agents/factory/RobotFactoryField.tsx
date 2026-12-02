// React Three Fiber Robot Factory instanced renderer (SDT-AVT-003, ADR-013, AGENTS.md R13/R14/R15).
// Renders an arbitrary roster of modular non-human robots using ONE THREE.InstancedMesh per active
// part mesh (<= 15 draw calls total even for 50+ robots) sharing the single PBR atlas material
// baked into models/robot-factory/robot-factory-kit.glb, with palette & L1..L5 trims via setColorAt.
import { useFrame, type ThreeEvent } from "@react-three/fiber";
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { worldState } from "../../worldState";
import {
  FACTORY_PART_ORDER,
  planFactoryBatches,
  robotFactoryKitUrl,
  SHARED_ATLAS_MATERIAL_NAME,
  type FactoryBatchPlan,
  type FactoryPartId,
  type PartBatch,
  type ResolvedRobotRecipe,
  type RobotPlacement,
} from "./recipes";

export interface RobotFactoryFieldProps {
  /** Roster and/or unknown agents to spawn into the field. */
  readonly agents: readonly (RobotPlacement | string)[];
  /** World-space origin offset for the whole field. */
  readonly position?: readonly [number, number, number];
  /** Optional custom URL override for robot-factory-kit.glb. */
  readonly kitUrl?: string;
  /** Gently bob hovering robots in useFrame (default true). */
  readonly animate?: boolean;
  /** Fired when a visitor clicks any instanced part belonging to a robot. */
  readonly onSelectAgent?: (agentId: string, resolved: ResolvedRobotRecipe) => void;
  /** Fired whenever the instanced batch plan is recomputed. */
  readonly onBatchPlan?: (plan: FactoryBatchPlan) => void;
}

interface LoadedFactoryKit {
  readonly geometries: ReadonlyMap<FactoryPartId, THREE.BufferGeometry>;
  readonly sharedMaterial: THREE.Material;
  readonly dispose: () => void;
}

const VALID_PART_IDS = new Set<string>(FACTORY_PART_ORDER);

// Reusable scratch math objects (zero per-frame / per-instance allocations).
const _mat = new THREE.Matrix4();
const _pos = new THREE.Vector3();
const _quat = new THREE.Quaternion();
const _scale = new THREE.Vector3();
const _euler = new THREE.Euler();
const _col = new THREE.Color();

async function loadRobotFactoryKit(url: string): Promise<LoadedFactoryKit> {
  const loader = new GLTFLoader();
  const gltf = await loader.loadAsync(url);

  const geometries = new Map<FactoryPartId, THREE.BufferGeometry>();
  let sharedMaterial: THREE.Material | null = null;
  const ownedTextures = new Set<THREE.Texture>();

  gltf.scene.updateWorldMatrix(true, true);
  gltf.scene.traverse((obj) => {
    if (!(obj instanceof THREE.Mesh)) return;
    const partName = obj.name;
    if (!VALID_PART_IDS.has(partName)) return;

    const geom = obj.geometry.clone();
    geometries.set(partName as FactoryPartId, geom);

    if (!sharedMaterial) {
      const sourceMat = Array.isArray(obj.material) ? obj.material[0] : obj.material;
      if (sourceMat) {
        const cloned = sourceMat.clone();
        cloned.name = SHARED_ATLAS_MATERIAL_NAME;
        // Ensure white base tint so THREE.InstancedMesh.setColorAt modulates cleanly.
        if (cloned instanceof THREE.MeshStandardMaterial) {
          cloned.color.set("#ffffff");
          if (cloned.map) ownedTextures.add(cloned.map);
          if (cloned.roughnessMap) ownedTextures.add(cloned.roughnessMap);
          if (cloned.metalnessMap) ownedTextures.add(cloned.metalnessMap);
          if (cloned.emissiveMap) ownedTextures.add(cloned.emissiveMap);
          if (cloned.normalMap) ownedTextures.add(cloned.normalMap);
        }
        sharedMaterial = cloned;
      }
    }
  });

  // Dispose source GLTF geometries/materials now that we hold clean clones.
  gltf.scene.traverse((obj) => {
    if (obj instanceof THREE.Mesh) {
      obj.geometry.dispose();
      const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
      for (const m of mats) m?.dispose();
    }
  });

  const finalMaterial =
    sharedMaterial ??
    new THREE.MeshStandardMaterial({
      name: SHARED_ATLAS_MATERIAL_NAME,
      color: "#ffffff",
      roughness: 0.48,
      metalness: 0.42,
    });

  return {
    geometries,
    sharedMaterial: finalMaterial,
    dispose: () => {
      for (const geo of geometries.values()) geo.dispose();
      finalMaterial.dispose();
      for (const tex of ownedTextures) tex.dispose();
    },
  };
}

interface InstancedPartBatchMeshProps {
  readonly batch: PartBatch;
  readonly geometry: THREE.BufferGeometry;
  readonly material: THREE.Material;
  readonly animate: boolean;
  readonly onPickAgent?: (agentId: string) => void;
}

function InstancedPartBatchMesh({
  batch,
  geometry,
  material,
  animate,
  onPickAgent,
}: InstancedPartBatchMeshProps) {
  const meshRef = useRef<THREE.InstancedMesh>(null);
  const hasHoveringInstances = useMemo(
    () => batch.instances.some((inst) => inst.hoverAmplitude > 0),
    [batch.instances],
  );

  useLayoutEffect(() => {
    const mesh = meshRef.current;
    if (!mesh) return;
    batch.instances.forEach((inst, i) => {
      _pos.set(inst.position[0], inst.position[1], inst.position[2]);
      _euler.set(0, inst.rotationY, 0);
      _quat.setFromEuler(_euler);
      _scale.set(inst.scale[0], inst.scale[1], inst.scale[2]);
      mesh.setMatrixAt(i, _mat.compose(_pos, _quat, _scale));
      _col.set(inst.colorHex);
      mesh.setColorAt(i, _col);
    });
    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    mesh.computeBoundingSphere();
  }, [batch]);

  useFrame(() => {
    if (!animate || !hasHoveringInstances) return;
    const mesh = meshRef.current;
    if (!mesh) return;
    const t = worldState.simTime;
    let dirty = false;
    batch.instances.forEach((inst, i) => {
      if (inst.hoverAmplitude <= 0) return;
      const bobY = Math.sin(t * 2.1 + inst.phaseOffset) * inst.hoverAmplitude;
      _pos.set(inst.position[0], inst.position[1] + bobY, inst.position[2]);
      _euler.set(0, inst.rotationY, 0);
      _quat.setFromEuler(_euler);
      _scale.set(inst.scale[0], inst.scale[1], inst.scale[2]);
      mesh.setMatrixAt(i, _mat.compose(_pos, _quat, _scale));
      dirty = true;
    });
    if (dirty) {
      mesh.instanceMatrix.needsUpdate = true;
    }
  });

  const handleClick = (e: ThreeEvent<MouseEvent>) => {
    if (!onPickAgent) return;
    e.stopPropagation();
    const idx = e.instanceId;
    if (typeof idx !== "number" || idx < 0 || idx >= batch.instances.length) return;
    onPickAgent(batch.instances[idx].agentId);
  };

  return (
    <instancedMesh
      ref={meshRef}
      key={`${batch.partId}:${batch.instances.length}`}
      name={`robot-factory-${batch.partId}`}
      args={[geometry, material, batch.instances.length]}
      onClick={onPickAgent ? handleClick : undefined}
    />
  );
}

export function RobotFactoryField({
  agents,
  position = [0, 0, 0],
  kitUrl,
  animate = true,
  onSelectAgent,
  onBatchPlan,
}: RobotFactoryFieldProps) {
  const resolvedKitUrl = kitUrl ?? robotFactoryKitUrl(import.meta.env.BASE_URL ?? "/");
  const [kit, setKit] = useState<LoadedFactoryKit | null>(null);

  const plan = useMemo(() => planFactoryBatches(agents), [agents]);

  const resolvedById = useMemo(() => {
    const map = new Map<string, ResolvedRobotRecipe>();
    for (const item of plan.resolvedAgents) {
      map.set(item.recipe.agent, item);
    }
    return map;
  }, [plan.resolvedAgents]);

  useEffect(() => {
    onBatchPlan?.(plan);
  }, [plan, onBatchPlan]);

  useEffect(() => {
    let alive = true;
    let loaded: LoadedFactoryKit | null = null;
    loadRobotFactoryKit(resolvedKitUrl)
      .then((nextKit) => {
        if (!alive) {
          nextKit.dispose();
          return;
        }
        loaded = nextKit;
        setKit(nextKit);
      })
      .catch((err) => {
        console.error(`robot-factory kit ${resolvedKitUrl} failed to load`, err);
      });
    return () => {
      alive = false;
      loaded?.dispose();
      setKit(null);
    };
  }, [resolvedKitUrl]);

  const handlePickAgent = onSelectAgent
    ? (agentId: string) => {
        const resolved = resolvedById.get(agentId);
        if (resolved) onSelectAgent(agentId, resolved);
      }
    : undefined;

  if (!kit || plan.batches.length === 0) {
    return <group name="robot-factory-field" position={[position[0], position[1], position[2]]} />;
  }

  return (
    <group name="robot-factory-field" position={[position[0], position[1], position[2]]}>
      {plan.batches.map((batch) => {
        const geometry = kit.geometries.get(batch.partId);
        if (!geometry) return null;
        return (
          <InstancedPartBatchMesh
            key={batch.partId}
            batch={batch}
            geometry={geometry}
            material={kit.sharedMaterial}
            animate={animate}
            onPickAgent={handlePickAgent}
          />
        );
      })}
    </group>
  );
}
