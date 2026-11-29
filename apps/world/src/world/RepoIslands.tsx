// Every public repo as a floating island: three InstancedMeshes (tops, rock, beacons), so 200+ islands
// cost three draw calls (docs/plans/01 §3, performance architecture). Instancing pattern from AI_World.
import { useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import { islandRadius } from "../domain/layout";
import type { WorldRepo } from "../domain/repos";
import { languageColour } from "../domain/repos";

const _m = new THREE.Matrix4();
const _q = new THREE.Quaternion();
const _p = new THREE.Vector3();
const _s = new THREE.Vector3();

export function RepoIslands({ repos }: { repos: readonly WorldRepo[] }) {
  const tops = useRef<THREE.InstancedMesh>(null);
  const rocks = useRef<THREE.InstancedMesh>(null);
  const beacons = useRef<THREE.InstancedMesh>(null);
  // Point down, built once.
  const rockGeometry = useMemo(() => new THREE.ConeGeometry(0.9, 1.5, 7, 1, true).rotateX(Math.PI), []);

  useLayoutEffect(() => {
    const colour = new THREE.Color();
    repos.forEach((repo, i) => {
      const r = islandRadius(repo);
      const { x, y, z } = repo.position;
      tops.current!.setMatrixAt(i, _m.compose(_p.set(x, y, z), _q.identity(), _s.set(r, 1, r)));
      rocks.current!.setMatrixAt(i, _m.compose(_p.set(x, y - 0.2 - r * 0.75, z), _q.identity(), _s.set(r, r, r)));
      const height = repo.flagship ? 3.4 : 1.1 + Math.min(1.4, Math.log10(1 + repo.stars));
      beacons.current!.setMatrixAt(i, _m.compose(_p.set(x, y + 0.2 + height / 2, z), _q.identity(), _s.set(1, height, 1)));
      colour.set(languageColour(repo.language));
      tops.current!.setColorAt(i, colour.clone().lerp(new THREE.Color("#4ade80"), repo.kind === "original" ? 0.25 : 0));
      beacons.current!.setColorAt(i, colour);
    });
    for (const ref of [tops, rocks, beacons]) {
      const mesh = ref.current!;
      mesh.instanceMatrix.needsUpdate = true;
      if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
      mesh.computeBoundingSphere();
    }
  }, [repos]);

  return (
    <group name="repo-islands">
      <instancedMesh ref={tops} args={[undefined, undefined, repos.length]} name="island-tops">
        <cylinderGeometry args={[1, 0.92, 0.4, 7]} />
        <meshStandardMaterial roughness={0.75} flatShading />
      </instancedMesh>
      <instancedMesh ref={rocks} args={[rockGeometry, undefined, repos.length]} name="island-rocks">
        {/* A little self-light: the undersides face away from the sun and would render black. */}
        <meshStandardMaterial color="#9aa3bd" emissive="#2a3358" emissiveIntensity={0.9} roughness={0.95} flatShading />
      </instancedMesh>
      <instancedMesh ref={beacons} args={[undefined, undefined, repos.length]} name="island-beacons">
        <cylinderGeometry args={[0.06, 0.12, 1, 6, 1, true]} />
        <meshBasicMaterial toneMapped={false} />
      </instancedMesh>
    </group>
  );
}
