// The protagonist placeholder: loads the chosen VRM look, runs the fixed-step movement and the
// third-person camera. Ported and reduced from the owner's AI_World Player.tsx.
import { useFrame, useThree } from "@react-three/fiber";
import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { input, readIntent } from "../core/input";
import { clipForBody, STEP, stepBody } from "../domain/physics";
import { loadMotion } from "./avatar/motion";
import { AvatarRig, loadVrm } from "./avatar/rig";
import { worldState } from "./worldState";

const _want = new THREE.Vector3();
const _look = new THREE.Vector3();

function useAvatar(url: string): AvatarRig | null {
  const gl = useThree((s) => s.gl), scene = useThree((s) => s.scene), camera = useThree((s) => s.camera);
  const [rig, setRig] = useState<AvatarRig | null>(null);
  useEffect(() => {
    let alive = true;
    let made: AvatarRig | null = null;
    worldState.avatarReady = false;
    Promise.all([loadVrm(url), loadMotion()])
      .then(async ([vrm, motion]) => {
        const fresh = new AvatarRig(vrm, motion);
        if (!alive) return fresh.dispose();
        made = fresh;
        // Build shader programs before the first draw, so the avatar appears without a stall.
        await gl.compileAsync(fresh.vrm.scene, camera, scene).catch(() => undefined);
        if (alive) setRig(fresh);
      })
      .catch((e) => console.error(`avatar ${url} failed to load`, e));
    return () => {
      alive = false;
      made?.dispose();
      setRig(null);
    };
  }, [url, gl, scene, camera]);
  return rig;
}

export function Player({ avatarUrl }: { avatarUrl: string }) {
  const rig = useAvatar(avatarUrl);
  const group = useRef<THREE.Group>(null);
  const shadow = useRef<THREE.Mesh>(null);
  const { camera } = useThree();
  const acc = useRef(0);
  const camPos = useRef(new THREE.Vector3());
  const camTarget = useRef(new THREE.Vector3());

  useEffect(() => {
    if (!rig) return;
    worldState.heroHeight = rig.height;
    worldState.avatarReady = true;
    worldState.resetAvatar = () => rig.reset();
    return () => { worldState.avatarReady = false; worldState.resetAvatar = null; };
  }, [rig]);

  useFrame((_, delta) => {
    const b = worldState.body;
    const cap = worldState.capture;
    let dt = Math.min(delta, 0.1);
    if (cap) {
      const steps = cap.pendingSteps;
      for (let i = 0; i < steps; i++) {
        input.camYaw += cap.yawPerSecond * STEP;
        stepBody(b, { ...cap.intent, camYaw: input.camYaw });
      }
      cap.pendingSteps = 0;
      dt = steps * STEP;
    } else {
      acc.current += dt;
      while (acc.current >= STEP) {
        stepBody(b, readIntent());
        acc.current -= STEP;
      }
    }

    worldState.simTime += dt;
    const clip = clipForBody(b);
    worldState.anim = clip;
    // Place first, then animate: after a jump in place (capture start) the hair settles where the body is.
    if (group.current) {
      group.current.position.set(b.x, b.y, b.z);
      group.current.rotation.y = b.heading;
    }
    if (rig && dt > 0) {
      rig.play(clip);
      rig.matchGroundSpeed(b.speed);
      rig.update(dt);
    }
    if (shadow.current) {
      shadow.current.position.set(b.x, 0.02, b.z);
      shadow.current.scale.setScalar(Math.max(0.4, 1 - b.y * 0.2));
    }

    const head = worldState.heroHeight * 0.82;
    const d = input.camDistance;
    const cp = Math.cos(input.camPitch);
    _want.set(b.x + Math.sin(input.camYaw) * d * cp, b.y + head + Math.sin(input.camPitch) * d, b.z + Math.cos(input.camYaw) * d * cp);
    if (_want.y < 0.5) _want.y = 0.5;
    _look.set(b.x, b.y + head, b.z);
    const k = cap ? 1 : 1 - Math.exp(-delta * 9);
    if (camPos.current.lengthSq() === 0 || cap) {
      camPos.current.copy(_want);
      camTarget.current.copy(_look);
    } else {
      camPos.current.lerp(_want, k);
      camTarget.current.lerp(_look, Math.min(1, k * 1.4));
    }
    camera.position.copy(camPos.current);
    camera.lookAt(camTarget.current);
    worldState.cameraPos.copy(camera.position);
    if (cap?.resolve) {
      const done = cap.resolve;
      cap.resolve = null;
      // Two frames: the first draws this state, the second guarantees it has been presented before a screenshot
      // (one frame sometimes caught the previous image). Capture time does not advance in between.
      requestAnimationFrame(() => requestAnimationFrame(() => done()));
    }
    // Priority -1: this runs before every other animation, so they all read this frame's simTime (otherwise
    // the core could be drawn one step behind and captured frames differed). Negative keeps auto-rendering.
  }, -1);

  return (
    <>
      <group ref={group} name="player">
        {rig && <primitive object={rig.vrm.scene} />}
      </group>
      <mesh ref={shadow} rotation-x={-Math.PI / 2} name="blob-shadow" renderOrder={1}>
        <circleGeometry args={[0.55, 24]} />
        <meshBasicMaterial color="#020617" transparent opacity={0.35} depthWrite={false} />
      </mesh>
    </>
  );
}
