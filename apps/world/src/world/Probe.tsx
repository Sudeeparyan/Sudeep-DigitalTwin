// Metrics and a small script API (window.__world) for the screenshot, perf and capture scripts, plus the
// island labels' screen positions for the HUD.
import { useFrame, useThree } from "@react-three/fiber";
import { useEffect, useRef } from "react";
import * as THREE from "three";
import { input } from "../core/input";
import { spawnBody, type MoveIntent } from "../domain/physics";
import { labelFor, nearestRepos, type WorldRepo } from "../domain/repos";
import { worldState } from "./worldState";

export interface Label { key: string; text: string; x: number; y: number }
export const labelStore = { labels: [] as Label[], listeners: new Set<() => void>() };

const _v = new THREE.Vector3();

declare global {
  interface Window {
    __world?: {
      ready: () => boolean;
      metrics: () => { drawCalls: number; triangles: number; frames: number };
      state: () => { x: number; y: number; z: number; heading: number; camYaw: number; anim: string; islands: number };
      breakdown: () => Record<string, { meshes: number; instances: number; triangles: number }>;
      captureBegin: () => void;
      captureStep: (intent: Partial<MoveIntent>, steps: number, yawPerSecond?: number) => Promise<void>;
      captureEnd: () => void;
    };
  }
}

export function Probe({ repos }: { repos: readonly WorldRepo[] }) {
  const tick = useRef(0);
  const gl = useThree((s) => s.gl), scene = useThree((s) => s.scene);

  useEffect(() => {
    window.__world = {
      ready: () => worldState.avatarReady && worldState.framesDrawn > 10,
      metrics: () => ({ drawCalls: gl.info.render.calls, triangles: gl.info.render.triangles, frames: worldState.framesDrawn }),
      state: () => ({
        x: worldState.body.x, y: worldState.body.y, z: worldState.body.z, heading: worldState.body.heading,
        camYaw: input.camYaw, anim: worldState.anim, islands: repos.length,
      }),
      breakdown: () => {
        const out: Record<string, { meshes: number; instances: number; triangles: number }> = {};
        scene.traverse((o) => {
          const mesh = o as THREE.Mesh;
          if (!mesh.isMesh) return;
          let top: THREE.Object3D = mesh;
          while (top.parent && top.parent !== scene) top = top.parent;
          const key = top.name || mesh.name || "(unnamed)";
          const geo = mesh.geometry;
          const tris = (geo.index ? geo.index.count : (geo.attributes.position?.count ?? 0)) / 3;
          const n = (mesh as THREE.InstancedMesh).isInstancedMesh ? (mesh as THREE.InstancedMesh).count : 1;
          out[key] ??= { meshes: 0, instances: 0, triangles: 0 };
          out[key].meshes += 1;
          out[key].instances += n;
          out[key].triangles += Math.round(tris * n);
        });
        return out;
      },
      captureBegin: () => {
        Object.assign(worldState.body, spawnBody());
        input.camYaw = 0;
        input.camPitch = 0.28;
        input.camDistance = 7.5;
        worldState.resetAvatar?.();
        worldState.simTime = 0;
        worldState.capture = { intent: { forward: 0, right: 0, run: false, walk: false, jump: false, camYaw: 0 }, yawPerSecond: 0, pendingSteps: 0, resolve: null };
      },
      captureStep: (intent, steps, yawPerSecond = 0) => new Promise<void>((resolve) => {
        const cap = worldState.capture;
        if (!cap) return resolve();
        cap.intent = { forward: 0, right: 0, run: false, walk: false, jump: false, camYaw: 0, ...intent };
        cap.yawPerSecond = yawPerSecond;
        cap.pendingSteps = Math.max(1, Math.round(steps) || 2);
        cap.resolve = resolve;
      }),
      captureEnd: () => { worldState.capture = null; },
    };
    return () => { delete window.__world; };
  }, [gl, scene, repos]);

  useFrame(({ camera, size }) => {
    worldState.framesDrawn++;
    if (++tick.current % 3 !== 0 && !worldState.capture) return; // labels ~20 times a second
    const b = worldState.body;
    const labels: Label[] = [];
    // The nearest islands that are on screen: up to 3, never two labels on top of each other.
    for (const repo of nearestRepos(repos, b.x, b.z, 24, 60)) {
      _v.set(repo.position.x, repo.position.y + 1.2, repo.position.z).project(camera);
      if (_v.z > 1 || Math.abs(_v.x) > 0.85 || _v.y > 0.72 || _v.y < -0.6) continue;
      const x = ((_v.x + 1) / 2) * size.width, y = ((1 - _v.y) / 2) * size.height;
      if (labels.some((l) => Math.abs(l.x - x) < 130 && Math.abs(l.y - y) < 26)) continue;
      labels.push({ key: repo.name, text: labelFor(repo), x, y });
      if (labels.length === 3) break;
    }
    labelStore.labels = labels;
    labelStore.listeners.forEach((f) => f());
  });
  return null;
}
