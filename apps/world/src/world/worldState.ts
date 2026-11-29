// Shared mutable world state for the player, HUD and the screenshot/capture scripts (no React re-renders).
import * as THREE from "three";
import { spawnBody, type MoveIntent } from "../domain/physics";

export const worldState = {
  body: spawnBody(),
  anim: "Idle" as string,
  heroHeight: 1.6,
  avatarReady: false,
  framesDrawn: 0,
  /** Seconds of simulated time: animations read this (not the wall clock), so capture frames repeat. */
  simTime: 0,
  /** Set by the player while its avatar is loaded; capture mode calls it so every run starts alike. */
  resetAvatar: null as null | (() => void),
  /** Capture mode: scripts drive time and input, so frames repeat exactly. */
  capture: null as null | { intent: MoveIntent; yawPerSecond: number; pendingSteps: number; resolve: (() => void) | null },
  cameraPos: new THREE.Vector3(),
};
