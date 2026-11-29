// Input as a mutable singleton read by the fixed-step loop (no React re-render per event).
// Keyboard from AI_World's core/input.ts; pointers go through domain/controls.PointerRouter.
import { PointerRouter, type PointerKind, type Vec } from "../domain/controls";
import type { MoveIntent } from "../domain/physics";

export const input = {
  camYaw: 0, // behind the player (south), looking north
  camPitch: 0.28,
  camDistance: 6.5,
  jumpQueued: false,
  touchSprint: false,
};

const keys = new Set<string>();
const touchMove: Vec = { x: 0, y: 0 };
export const router = new PointerRouter();
/** HUD subscribes to redraw the floating joystick. */
export const stickListeners = new Set<() => void>();
const notifyStick = () => stickListeners.forEach((f) => f());

export function queueJump() {
  input.jumpQueued = true;
}

/** The movement intent for one physics step. `jump` is consumed. */
export function readIntent(): MoveIntent {
  const kf = (keys.has("KeyW") || keys.has("ArrowUp") ? 1 : 0) - (keys.has("KeyS") || keys.has("ArrowDown") ? 1 : 0);
  const kr = (keys.has("KeyD") || keys.has("ArrowRight") ? 1 : 0) - (keys.has("KeyA") || keys.has("ArrowLeft") ? 1 : 0);
  const jump = input.jumpQueued;
  input.jumpQueued = false;
  return {
    forward: kf + touchMove.y,
    right: kr + touchMove.x,
    run: keys.has("ShiftLeft") || keys.has("ShiftRight") || input.touchSprint,
    walk: keys.has("KeyC"),
    jump,
    camYaw: input.camYaw,
  };
}

export function applyLook(dx: number, dy: number) {
  input.camYaw -= dx * 0.005;
  input.camPitch = Math.min(1.1, Math.max(-0.1, input.camPitch + dy * 0.004));
}

const MOVE_KEYS = new Set(["KeyW", "KeyA", "KeyS", "KeyD", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "Space"]);

export function installInput(target: HTMLElement): () => void {
  const down = (e: KeyboardEvent) => {
    const el = e.target as HTMLElement | null;
    if (el && (el.tagName === "INPUT" || el.tagName === "TEXTAREA" || el.isContentEditable)) return;
    if (el?.tagName === "BUTTON" && (e.code === "Space" || e.code === "Enter")) return; // let buttons work
    if (MOVE_KEYS.has(e.code)) e.preventDefault();
    if (e.code === "Space" && !e.repeat) queueJump();
    keys.add(e.code);
  };
  const up = (e: KeyboardEvent) => keys.delete(e.code);
  const reset = () => {
    keys.clear();
    router.reset();
    touchMove.x = touchMove.y = 0;
    notifyStick();
  };

  const apply = (ev: { move?: Vec; look?: Vec }) => {
    if (ev.move) {
      touchMove.x = ev.move.x;
      touchMove.y = ev.move.y;
      notifyStick();
    }
    if (ev.look) applyLook(ev.look.x, ev.look.y);
  };
  const pdown = (e: PointerEvent) => {
    if (e.pointerType === "mouse" && e.button !== 0) return;
    target.setPointerCapture?.(e.pointerId);
    apply(router.down(e.pointerId, e.pointerType as PointerKind, e.clientX, e.clientY, window.innerWidth));
  };
  const pmove = (e: PointerEvent) => apply(router.move(e.pointerId, e.clientX, e.clientY));
  const pup = (e: PointerEvent) => {
    apply(router.up(e.pointerId));
    notifyStick();
  };
  const wheel = (e: WheelEvent) => {
    input.camDistance = Math.min(16, Math.max(2.8, input.camDistance + Math.sign(e.deltaY) * 0.6));
  };

  window.addEventListener("keydown", down);
  window.addEventListener("keyup", up);
  window.addEventListener("blur", reset);
  target.addEventListener("pointerdown", pdown);
  target.addEventListener("pointermove", pmove);
  target.addEventListener("pointerup", pup);
  target.addEventListener("pointercancel", pup);
  target.addEventListener("wheel", wheel, { passive: true });
  return () => {
    window.removeEventListener("keydown", down);
    window.removeEventListener("keyup", up);
    window.removeEventListener("blur", reset);
    target.removeEventListener("pointerdown", pdown);
    target.removeEventListener("pointermove", pmove);
    target.removeEventListener("pointerup", pup);
    target.removeEventListener("pointercancel", pup);
    target.removeEventListener("wheel", wheel);
    reset();
  };
}
