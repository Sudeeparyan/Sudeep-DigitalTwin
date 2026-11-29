// Command Nexus blockout (docs/plans/01 §2 Zone 1): plaza on a floating rock, central core, five empty
// robot desk pads and portal ring placeholders. Geometry only reads domain/layout, so what you see is
// what physics collides with.
import { useFrame } from "@react-three/fiber";
import { useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { CORE, DESK_PADS, PLAZA_RADIUS, PORTALS } from "../domain/layout";
import { worldState } from "./worldState";

function coloured(geo: THREE.BufferGeometry, color: string): THREE.BufferGeometry {
  const g = geo.index ? geo.toNonIndexed() : geo;
  const c = new THREE.Color(color);
  const n = g.attributes.position.count;
  const col = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) col.set([c.r, c.g, c.b], i * 3);
  g.setAttribute("color", new THREE.BufferAttribute(col, 3));
  g.deleteAttribute("uv");
  return g;
}

/** Plaza top, inlaid guide rings, rim and the rock underneath: one mesh. */
function plazaGeometry(): THREE.BufferGeometry {
  const parts: THREE.BufferGeometry[] = [];
  const top = new THREE.CircleGeometry(PLAZA_RADIUS, 64).rotateX(-Math.PI / 2);
  parts.push(coloured(top, "#1e293b"));
  for (const [r, w, c] of [[4, 0.12, "#38bdf8"], [9, 0.08, "#334155"], [13.5, 0.06, "#334155"], [PLAZA_RADIUS - 0.25, 0.35, "#5eead4"]] as const) {
    parts.push(coloured(new THREE.RingGeometry(r - w, r, 96).rotateX(-Math.PI / 2).translate(0, 0.012, 0), c));
  }
  parts.push(coloured(new THREE.CylinderGeometry(PLAZA_RADIUS, PLAZA_RADIUS - 1.2, 1.2, 64, 1, true).translate(0, -0.6, 0), "#475569"));
  parts.push(coloured(new THREE.ConeGeometry(PLAZA_RADIUS - 1.2, 14, 24, 3, true).rotateX(Math.PI).translate(0, -8.2, 0), "#3b4260"));
  return mergeGeometries(parts)!;
}

export function Nexus() {
  const plaza = useMemo(plazaGeometry, []);
  const core = useRef<THREE.Mesh>(null);
  const ring = useRef<THREE.Mesh>(null);
  const pads = useRef<THREE.InstancedMesh>(null);
  const screens = useRef<THREE.InstancedMesh>(null);
  const portals = useRef<THREE.InstancedMesh>(null);

  useLayoutEffect(() => {
    const m = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    DESK_PADS.forEach((p, i) => {
      pads.current!.setMatrixAt(i, m.makeTranslation(p.x, p.top / 2, p.z));
      q.setFromAxisAngle(new THREE.Vector3(0, 1, 0), Math.atan2(-p.x, -p.z)); // face the core
      screens.current!.setMatrixAt(i, m.compose(new THREE.Vector3(p.x, p.top + 0.55, p.z), q, new THREE.Vector3(1, 1, 1)));
    });
    PORTALS.forEach((p, i) => {
      q.setFromAxisAngle(new THREE.Vector3(0, 1, 0), Math.atan2(p.x, p.z));
      portals.current!.setMatrixAt(i, m.compose(new THREE.Vector3(p.x, 2.1, p.z), q, new THREE.Vector3(1, 1, 1)));
    });
    for (const ref of [pads, screens, portals]) {
      ref.current!.instanceMatrix.needsUpdate = true;
      ref.current!.computeBoundingSphere();
    }
  }, []);

  useFrame(() => {
    const t = worldState.simTime;
    if (core.current) { core.current.rotation.y = t * 0.35; core.current.position.y = 3.4 + Math.sin(t * 1.1) * 0.15; }
    if (ring.current) { ring.current.rotation.x = Math.PI / 2 + Math.sin(t * 0.5) * 0.25; ring.current.rotation.z = t * 0.6; }
  });

  return (
    <group name="nexus">
      <mesh geometry={plaza} name="plaza">
        <meshStandardMaterial vertexColors roughness={0.82} metalness={0.15} />
      </mesh>
      <mesh position={[CORE.x, 0.6, CORE.z]} name="core-base">
        <cylinderGeometry args={[CORE.r, CORE.r + 0.25, 1.2, 32]} />
        <meshStandardMaterial color="#334155" emissive="#0ea5e9" emissiveIntensity={0.15} roughness={0.5} />
      </mesh>
      <mesh ref={core} position={[CORE.x, 3.4, CORE.z]} name="core">
        <icosahedronGeometry args={[1.15, 1]} />
        <meshStandardMaterial color="#67e8f9" emissive="#0891b2" emissiveIntensity={0.45} roughness={0.35} metalness={0.2} flatShading />
      </mesh>
      <mesh ref={ring} position={[CORE.x, 3.4, CORE.z]} name="core-ring">
        <torusGeometry args={[1.9, 0.05, 8, 96]} />
        <meshBasicMaterial color="#a5f3fc" />
      </mesh>
      <instancedMesh ref={pads} args={[undefined, undefined, DESK_PADS.length]} name="desk-pads">
        <cylinderGeometry args={[0.9, 1.0, 1.1, 24]} />
        <meshStandardMaterial color="#1f2a44" emissive="#6366f1" emissiveIntensity={0.25} roughness={0.6} />
      </instancedMesh>
      <instancedMesh ref={screens} args={[undefined, undefined, DESK_PADS.length]} name="desk-screens">
        <planeGeometry args={[1.2, 0.7]} />
        <meshBasicMaterial color="#38bdf8" transparent opacity={0.35} side={THREE.DoubleSide} depthWrite={false} />
      </instancedMesh>
      <instancedMesh ref={portals} args={[undefined, undefined, PORTALS.length]} name="portals">
        <torusGeometry args={[1.8, 0.14, 10, 48]} />
        <meshStandardMaterial color="#c4b5fd" emissive="#8b5cf6" emissiveIntensity={0.9} />
      </instancedMesh>
    </group>
  );
}
