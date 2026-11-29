// Body motion for VRM avatars. motion.json holds each clip in a model-independent form (CC0, see
// public/avatars/licences.json); this turns it into three.js AnimationClips for one avatar.
// Ported from the owner's AI_World (apps/world/src/world/avatar/motion.ts).
import type { VRM, VRMHumanBoneName } from "@pixiv/three-vrm";
import * as THREE from "three";

export const MOTION_URL = `${import.meta.env.BASE_URL}avatars/motion.json`;

export type ClipName = "Idle" | "Walking" | "Running" | "Sprinting" | "Jump";

interface RawClip { frames: number; duration: number; loop: boolean; quat: string; hips: string; naturalSpeed?: number }
interface RawMotion { fps: number; bones: string[]; clips: Record<string, RawClip> }

export interface MotionClip { name: string; frames: number; duration: number; loop: boolean; naturalSpeed?: number; quat: Int16Array; hips: Float32Array }
export interface MotionSet { fps: number; bones: VRMHumanBoneName[]; clips: Map<string, MotionClip> }

function bytes(base64: string): ArrayBuffer {
  const bin = atob(base64);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out.buffer;
}

export function decodeMotion(raw: RawMotion): MotionSet {
  const clips = new Map<string, MotionClip>();
  for (const [name, c] of Object.entries(raw.clips)) {
    clips.set(name, {
      name, frames: c.frames, duration: c.duration, loop: c.loop, naturalSpeed: c.naturalSpeed,
      quat: new Int16Array(bytes(c.quat)), hips: new Float32Array(bytes(c.hips)),
    });
  }
  return { fps: raw.fps, bones: raw.bones as VRMHumanBoneName[], clips };
}

let cached: Promise<MotionSet> | null = null;
export function loadMotion(): Promise<MotionSet> {
  cached ??= fetch(MOTION_URL).then((r) => {
    if (!r.ok) throw new Error(`motion set: HTTP ${r.status}`);
    return r.json();
  }).then(decodeMotion);
  return cached;
}

/** The source rig's hips height (metres); used to scale ground speed per avatar. */
export const SOURCE_HIPS_HEIGHT = 0.917;

/** AnimationClips on the avatar's normalized humanoid bones (VRM 0.x faces -Z, so x and z are mirrored). */
export function buildClips(vrm: VRM, motion: MotionSet): { clips: Map<string, THREE.AnimationClip>; hipsHeight: number } {
  const sx = vrm.meta?.metaVersion === "0" ? -1 : 1;
  const hipsNode = vrm.humanoid.getNormalizedBoneNode("hips");
  if (!hipsNode) throw new Error("avatar has no hips bone");
  const rest = hipsNode.position.clone();
  const hipsHeight = Math.abs(rest.y);
  const nodes = motion.bones.map((b) => vrm.humanoid.getNormalizedBoneNode(b));
  const out = new Map<string, THREE.AnimationClip>();
  const B = motion.bones.length;
  for (const clip of motion.clips.values()) {
    const times = new Float32Array(clip.frames);
    for (let f = 0; f < clip.frames; f++) times[f] = f / motion.fps;
    const tracks: THREE.KeyframeTrack[] = [];
    nodes.forEach((node, b) => {
      if (!node) return;
      const values = new Float32Array(clip.frames * 4);
      for (let f = 0; f < clip.frames; f++) {
        const o = (f * B + b) * 4;
        values[f * 4] = (clip.quat[o] / 32767) * sx;
        values[f * 4 + 1] = clip.quat[o + 1] / 32767;
        values[f * 4 + 2] = (clip.quat[o + 2] / 32767) * sx;
        values[f * 4 + 3] = clip.quat[o + 3] / 32767;
      }
      tracks.push(new THREE.QuaternionKeyframeTrack(`${node.name}.quaternion`, times, values));
    });
    const pos = new Float32Array(clip.frames * 3);
    for (let f = 0; f < clip.frames; f++) {
      pos[f * 3] = rest.x + clip.hips[f * 3] * hipsHeight * sx;
      pos[f * 3 + 1] = rest.y + clip.hips[f * 3 + 1] * hipsHeight;
      pos[f * 3 + 2] = rest.z + clip.hips[f * 3 + 2] * hipsHeight * sx;
    }
    tracks.push(new THREE.VectorKeyframeTrack(`${hipsNode.name}.position`, times, pos));
    out.set(clip.name, new THREE.AnimationClip(clip.name, clip.duration, tracks));
  }
  return { clips: out, hipsHeight };
}
