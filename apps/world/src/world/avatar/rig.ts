// One animated VRM avatar: loading, clip cross-fades, blinking. Plain three.js (no React).
// Ported from the owner's AI_World (apps/world/src/world/avatar/rig.ts), without dialogue features.
import { VRM, VRMLoaderPlugin, VRMUtils } from "@pixiv/three-vrm";
import * as THREE from "three";
import { GLTFLoader, type GLTFParser } from "three/examples/jsm/loaders/GLTFLoader.js";
import { buildClips, SOURCE_HIPS_HEIGHT, type ClipName, type MotionSet } from "./motion";

const FADE: Partial<Record<string, number>> = {
  "Idle>Walking": 0.3, "Walking>Idle": 0.3, "Walking>Running": 0.3, "Running>Walking": 0.35,
  "Running>Sprinting": 0.3, "Sprinting>Running": 0.35,
};

export async function loadVrm(url: string): Promise<VRM> {
  const loader = new GLTFLoader();
  loader.register((parser: GLTFParser) => new VRMLoaderPlugin(parser));
  const gltf = await loader.loadAsync(url);
  const vrm = gltf.userData.vrm as VRM;
  VRMUtils.removeUnnecessaryVertices(vrm.scene);
  VRMUtils.combineSkeletons(vrm.scene);
  VRMUtils.rotateVRM0(vrm);
  vrm.scene.traverse((o) => {
    o.frustumCulled = false; // skinned bounds are not updated per frame
  });
  return vrm;
}

export class AvatarRig {
  readonly mixer: THREE.AnimationMixer;
  readonly height: number;
  readonly stride: number;
  current: ClipName = "Idle";
  private actions = new Map<string, THREE.AnimationAction>();
  private natural = new Map<string, number>();
  private clock = 0;
  private blinkAt = 2.2;
  private settleNext = false;

  constructor(readonly vrm: VRM, motion: MotionSet) {
    vrm.scene.updateWorldMatrix(true, true);
    this.height = new THREE.Box3().setFromObject(vrm.scene).getSize(new THREE.Vector3()).y;
    const built = buildClips(vrm, motion);
    this.stride = built.hipsHeight / SOURCE_HIPS_HEIGHT;
    this.mixer = new THREE.AnimationMixer(vrm.scene);
    for (const [name, clip] of built.clips) {
      this.actions.set(name, this.mixer.clipAction(clip));
      const ns = motion.clips.get(name)?.naturalSpeed;
      if (ns) this.natural.set(name, ns);
    }
    this.actions.get("Idle")?.play();
  }

  play(next: ClipName) {
    if (next === this.current) return;
    const from = this.actions.get(this.current);
    const to = this.actions.get(next);
    if (!to) return;
    const fade = FADE[`${this.current}>${next}`] ?? 0.22;
    to.reset().setEffectiveTimeScale(1).setEffectiveWeight(1).play();
    if (from) from.crossFadeTo(to, fade, false);
    this.current = next;
  }

  /** Match the walk/run cycle to the ground speed so feet do not slide. */
  matchGroundSpeed(speed: number) {
    const ns = this.natural.get(this.current);
    const action = this.actions.get(this.current);
    if (!ns || !action) return;
    action.setEffectiveTimeScale(THREE.MathUtils.clamp(speed / (ns * this.stride), 0.55, 1.6));
  }

  /** Back to the first frame of Idle (capture mode starts every run from the same pose). */
  reset() {
    this.mixer.stopAllAction();
    this.mixer.setTime(0);
    this.current = "Idle";
    this.clock = 0;
    this.blinkAt = 2.2;
    this.actions.get("Idle")?.reset().setEffectiveWeight(1).play();
    this.settleNext = true;
  }

  update(dt: number) {
    this.mixer.update(dt);
    if (this.settleNext) {
      // Springs start from rest at the pose and place the avatar has now.
      this.settleNext = false;
      this.vrm.humanoid?.update();
      this.vrm.scene.updateWorldMatrix(true, true);
      this.vrm.springBoneManager?.reset();
    }
    this.clock += dt;
    const ex = this.vrm.expressionManager;
    if (ex) {
      const since = this.clock - this.blinkAt; // deterministic blink pattern
      let blink = 0;
      if (since >= 0) {
        blink = since < 0.07 ? since / 0.07 : since < 0.2 ? 1 - (since - 0.07) / 0.13 : 0;
        if (since >= 0.2) this.blinkAt = this.clock + 2.4 + ((Math.sin(this.clock * 12.9898) + 1) / 2) * 2.6;
      }
      ex.setValue("blink", blink);
    }
    this.vrm.update(dt);
  }

  dispose() {
    this.mixer.stopAllAction();
    VRMUtils.deepDispose(this.vrm.scene);
  }
}
