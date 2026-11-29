// A one-draw-call gradient sky with seeded stars, plus the scene lights (no shadow maps: mobile-first).
import { useMemo } from "react";
import * as THREE from "three";

export function Sky() {
  const material = useMemo(() => new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, fog: false,
    uniforms: {},
    vertexShader: /* glsl */ `
      varying vec3 vDir;
      void main() { vDir = position; vec4 p = projectionMatrix * modelViewMatrix * vec4(position, 1.0); gl_Position = p.xyww; }`,
    fragmentShader: /* glsl */ `
      varying vec3 vDir;
      float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
      void main() {
        vec3 d = normalize(vDir);
        float h = clamp(d.y * 0.9 + 0.15, 0.0, 1.0);
        vec3 col = mix(vec3(0.10, 0.17, 0.36), vec3(0.015, 0.03, 0.09), pow(h, 0.6));
        col += vec3(0.09, 0.05, 0.16) * pow(max(1.0 - abs(d.y), 0.0), 6.0);
        if (d.y > 0.02) {
          vec2 g = d.xz / (d.y + 0.35) * 55.0; vec2 cell = floor(g); float r = hash(cell);
          float star = smoothstep(0.08, 0.0, length(fract(g) - 0.5)) * step(0.86, r);
          col += vec3(0.8, 0.86, 1.0) * star * smoothstep(0.02, 0.3, d.y);
        }
        gl_FragColor = vec4(col, 1.0);
        #include <colorspace_fragment>
      }`,
  }), []);
  return (
    <>
      <mesh material={material} scale={500} frustumCulled={false} renderOrder={-10} name="sky">
        <sphereGeometry args={[1, 32, 16]} />
      </mesh>
      <fog attach="fog" args={["#0b1530", 60, 240]} />
      <hemisphereLight args={["#c7d2fe", "#1e1b4b", 1.15]} />
      <directionalLight position={[30, 60, 20]} intensity={1.6} color="#fff7ed" />
    </>
  );
}
