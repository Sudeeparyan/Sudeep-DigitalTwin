/**
 * Pure multi-touch PUBG / Free-Fire free-roam controller & state store (SDT-MOB-001; docs/plans/03 §2).
 *
 * Pure domain/core module (AGENTS.md R13): zero Three.js or React dependencies so it runs
 * identically in Vitest, browser runtime, and Playwright/CDP touch verification.
 *
 * Key guarantees:
 * - Strict pointer-ID isolation across 3+ simultaneous touches (left floating thumbstick,
 *   right-half camera drag, and concurrent action button taps).
 * - Floating left thumbstick with 0.12 dead-zone, quadratic sensitivity curve, clamped knob,
 *   and PUBG-style upward sprint-lock latch (> 1.25 * JOYSTICK_RADIUS).
 * - Right-half camera look with configurable sensitivity [0.5, 2.0], pitch clamp [-0.85, 0.95],
 *   and optional DeviceOrientation gyroscope delta adapter (disabled by default).
 * - Safe-area aware thumb-arc layout calculator with >= 48px hit targets (56px+ primary Jump)
 *   and guaranteed zero overlap at both 390x844 (portrait) and 844x390 (landscape).
 */

export const MOBILE_JOYSTICK_RADIUS = 60;
export const MOBILE_DEAD_ZONE = 0.12;
/** Left fraction of viewport width dedicated to spawning the floating thumbstick. */
export const MOBILE_MOVE_ZONE_RATIO = 0.48;
/** Upward drag distance (as multiple of JOYSTICK_RADIUS) that engages auto-sprint lock. */
export const SPRINT_LOCK_THRESHOLD_RATIO = 1.25;
/** Upward fraction below which pulling back while holding disengages sprint lock. */
export const SPRINT_UNLOCK_PULLBACK_RATIO = 0.45;

export const MIN_LOOK_SENSITIVITY = 0.5;
export const MAX_LOOK_SENSITIVITY = 2.0;
export const DEFAULT_LOOK_SENSITIVITY = 1.0;

export const CAMERA_PITCH_MIN = -0.85;
export const CAMERA_PITCH_MAX = 0.95;

export const BASE_LOOK_YAW_RAD_PER_PX = 0.0052;
export const BASE_LOOK_PITCH_RAD_PER_PX = 0.0042;
export const BASE_GYRO_RAD_PER_DEG = 0.015;
/** Reject malformed orientation spikes larger than this single-step delta (degrees). */
export const MAX_GYRO_STEP_DEG = 45;

export const MIN_TOUCH_TARGET_PX = 48;
export const PRIMARY_JUMP_TARGET_PX = 58;

export interface Vec2 {
  readonly x: number;
  readonly y: number;
}

export type MobilePointerKind = "touch" | "mouse" | "pen";

export type MobileActionId = "jump" | "sprint" | "interact" | "dash";

export interface SafeAreaInsets {
  readonly top: number;
  readonly right: number;
  readonly bottom: number;
  readonly left: number;
}

export interface StickVisualState {
  readonly pointerId: number;
  readonly origin: Vec2;
  readonly knob: Vec2;
  /** Raw upward drag distance in pixels (positive when dragging up). */
  readonly upwardPx: number;
  /** Progress toward sprint-lock latch in [0, 1]. */
  readonly sprintLockProgress: number;
  /** True while the thumb is currently inside the upward sprint-lock trigger zone. */
  readonly inSprintLockZone: boolean;
}

export interface ActionButtonState {
  readonly id: MobileActionId;
  readonly pressed: boolean;
  readonly pointerId: number | null;
  readonly lastTriggeredAt: number | null;
  readonly triggerCount: number;
  readonly pending: boolean;
}

export interface GyroOrientationSample {
  /** Compass yaw around Z axis in degrees [0, 360). */
  readonly alpha: number | null;
  /** Front-to-back tilt around X axis in degrees [-180, 180]. */
  readonly beta: number | null;
  /** Left-to-right tilt around Y axis in degrees [-90, 90]. */
  readonly gamma: number | null;
  /** Screen orientation in degrees: 0 (portrait), 90 (landscape-left), -90 or 270 (landscape-right). */
  readonly screenOrientationDeg?: number;
}

export type GyroPermissionState = "unknown" | "granted" | "denied" | "unsupported";

export interface MobilePointerInput {
  readonly pointerId: number;
  readonly pointerType: MobilePointerKind;
  readonly clientX: number;
  readonly clientY: number;
  readonly viewportWidth?: number;
  readonly viewportHeight?: number;
  readonly nowMs?: number;
}

export interface ThumbButtonRect {
  readonly id: MobileActionId | "gyro";
  readonly label: string;
  readonly ariaLabel: string;
  readonly cx: number;
  readonly cy: number;
  readonly width: number;
  readonly height: number;
  readonly radius: number;
  readonly left: number;
  readonly top: number;
  readonly right: number;
  readonly bottom: number;
  readonly isPrimary: boolean;
}

export interface ThumbArcLayout {
  readonly viewportWidth: number;
  readonly viewportHeight: number;
  readonly orientation: "portrait" | "landscape";
  readonly moveZoneWidth: number;
  readonly safeArea: SafeAreaInsets;
  readonly buttons: Readonly<Record<MobileActionId, ThumbButtonRect>>;
  readonly gyro: ThumbButtonRect;
  readonly allTargets: readonly ThumbButtonRect[];
}

export interface MobileControlsSnapshot {
  readonly move: Vec2;
  readonly camYaw: number;
  readonly camPitch: number;
  readonly lookSensitivity: number;
  readonly stick: StickVisualState | null;
  readonly movePointerId: number | null;
  readonly lookPointerId: number | null;
  readonly sprintLocked: boolean;
  readonly sprintToggled: boolean;
  readonly sprinting: boolean;
  readonly gyroEnabled: boolean;
  readonly gyroPermission: GyroPermissionState;
  readonly actions: Readonly<Record<MobileActionId, ActionButtonState>>;
  readonly activePointerCount: number;
  readonly layout: ThumbArcLayout;
}

export interface MobileControlsEvent {
  readonly moveChanged: boolean;
  readonly lookChanged: boolean;
  readonly actionTriggered?: MobileActionId;
  readonly sprintLockChanged: boolean;
  readonly move: Vec2;
  readonly lookDelta: { readonly yaw: number; readonly pitch: number };
}

export interface ConsumedMobileActions {
  readonly jump: boolean;
  readonly interact: boolean;
  readonly dash: boolean;
  readonly sprint: boolean;
  readonly sprintLocked: boolean;
  readonly timestamps: Readonly<Record<MobileActionId, number | null>>;
}

export interface MobileMoveIntent {
  readonly forward: number;
  readonly right: number;
  readonly run: boolean;
  readonly walk: boolean;
  readonly jump: boolean;
  readonly interact: boolean;
  readonly dash: boolean;
  readonly camYaw: number;
  readonly camPitch: number;
}

export interface MobileControlsOptions {
  readonly joystickRadius?: number;
  readonly deadZone?: number;
  readonly moveZoneRatio?: number;
  readonly sprintLockRatio?: number;
  readonly lookSensitivity?: number;
  readonly initialYaw?: number;
  readonly initialPitch?: number;
  readonly viewportWidth?: number;
  readonly viewportHeight?: number;
  readonly safeArea?: Partial<SafeAreaInsets>;
  readonly onHaptic?: (durationMs: number) => void;
}

export function clamp(value: number, min: number, max: number): number {
  if (!Number.isFinite(value)) return min;
  return Math.min(max, Math.max(min, value));
}

export function clampPitch(pitch: number): number {
  return clamp(pitch, CAMERA_PITCH_MIN, CAMERA_PITCH_MAX);
}

export function clampSensitivity(sensitivity: number): number {
  return clamp(sensitivity, MIN_LOOK_SENSITIVITY, MAX_LOOK_SENSITIVITY);
}

/** Wrap an angular difference in degrees into [-180, 180]. */
export function wrapAngleDeltaDeg(deltaDeg: number): number {
  let d = ((deltaDeg + 180) % 360 + 360) % 360 - 180;
  if (d === -180) d = 180;
  return d;
}

/**
 * Convert raw screen-space stick displacement (dx right, dy down) into a normalized
 * movement vector (x right, y forward) with dead-zone and smooth quadratic sensitivity curve.
 */
export function computeStickVector(
  dx: number,
  dy: number,
  radius = MOBILE_JOYSTICK_RADIUS,
  deadZone = MOBILE_DEAD_ZONE,
): Vec2 {
  const safeRadius = Math.max(1, radius);
  const dist = Math.hypot(dx, dy);
  const normalized = dist / safeRadius;
  if (normalized <= deadZone || dist < 1e-6) {
    return { x: 0, y: 0 };
  }
  const linear = Math.min(1, (normalized - deadZone) / Math.max(1e-6, 1 - deadZone));
  // Smooth quadratic response curve: fine precision near dead-zone, full speed at outer rim.
  const curved = linear * linear;
  const ux = dx / dist;
  const uy = -dy / dist; // screen up (-dy) maps to forward (+y)
  const x = ux * curved;
  const y = uy * curved;
  return { x: x || 0, y: y || 0 };
}

/** Clamp the visual stick knob inside the base circle of `radius`. */
export function clampStickKnob(origin: Vec2, pointerX: number, pointerY: number, radius = MOBILE_JOYSTICK_RADIUS): Vec2 {
  const dx = pointerX - origin.x;
  const dy = pointerY - origin.y;
  const dist = Math.hypot(dx, dy);
  if (dist <= radius || dist < 1e-6) {
    return { x: pointerX, y: pointerY };
  }
  const scale = radius / dist;
  return {
    x: origin.x + dx * scale,
    y: origin.y + dy * scale,
  };
}

function makeCircleRect(
  id: MobileActionId,
  label: string,
  ariaLabel: string,
  cx: number,
  cy: number,
  size: number,
  isPrimary: boolean,
): ThumbButtonRect {
  const roundedSize = Math.round(size);
  const radius = roundedSize / 2;
  const rx = Math.round(cx);
  const ry = Math.round(cy);
  return {
    id,
    label,
    ariaLabel,
    cx: rx,
    cy: ry,
    width: roundedSize,
    height: roundedSize,
    radius,
    left: Math.round(rx - radius),
    top: Math.round(ry - radius),
    right: Math.round(rx + radius),
    bottom: Math.round(ry + radius),
    isPrimary,
  };
}

function makePillRect(
  id: "gyro",
  label: string,
  ariaLabel: string,
  rightEdge: number,
  topEdge: number,
  width: number,
  height: number,
): ThumbButtonRect {
  const w = Math.round(width);
  const h = Math.round(height);
  const left = Math.round(rightEdge - w);
  const top = Math.round(topEdge);
  return {
    id,
    label,
    ariaLabel,
    cx: Math.round(left + w / 2),
    cy: Math.round(top + h / 2),
    width: w,
    height: h,
    radius: h / 2,
    left,
    top,
    right: left + w,
    bottom: top + h,
    isPrimary: false,
  };
}

/**
 * Compute ergonomic, non-overlapping right-thumb arc & gyro toggle positions for any viewport.
 * Guarantees >= 48px hit targets (>= 56px primary Jump), safe-area clearance, and zero
 * intrusion into the left thumbstick zone at both 390x844 (portrait) and 844x390 (landscape).
 */
export function computeThumbArcLayout(
  viewportWidth: number,
  viewportHeight: number,
  safeAreaInput: Partial<SafeAreaInsets> = {},
): ThumbArcLayout {
  const width = Math.max(320, Math.round(viewportWidth));
  const height = Math.max(320, Math.round(viewportHeight));
  const orientation: "portrait" | "landscape" = width >= height ? "landscape" : "portrait";

  const safeArea: SafeAreaInsets = {
    top: Math.max(0, Math.round(safeAreaInput.top ?? 0)),
    right: Math.max(0, Math.round(safeAreaInput.right ?? 0)),
    bottom: Math.max(0, Math.round(safeAreaInput.bottom ?? 0)),
    left: Math.max(0, Math.round(safeAreaInput.left ?? 0)),
  };

  const moveZoneWidth = Math.round(width * MOBILE_MOVE_ZONE_RATIO);

  // Outer margins on top of hardware safe-area insets.
  const marginRight = safeArea.right + (orientation === "landscape" ? 20 : 14);
  const marginBottom = safeArea.bottom + (orientation === "landscape" ? 18 : 24);
  const marginTop = safeArea.top + 12;

  const anchorRight = width - marginRight;
  const anchorBottom = height - marginBottom;

  const jumpSize = orientation === "landscape" ? 60 : PRIMARY_JUMP_TARGET_PX;
  const secondarySize = orientation === "landscape" ? 50 : MIN_TOUCH_TARGET_PX;
  const jumpRadius = jumpSize / 2;
  const secondaryRadius = secondarySize / 2;

  // Keep the arc comfortably inside the right-hand zone without crossing moveZoneWidth.
  const availableRightWidth = anchorRight - (moveZoneWidth + 10);
  const desiredArcRadius = orientation === "landscape" ? 94 : 88;
  const minSafeArcRadius = jumpRadius + secondaryRadius + 24; // guarantees >= 12px AABB clearance
  const maxArcRadius = Math.max(minSafeArcRadius, availableRightWidth - jumpRadius - secondaryRadius);
  const arcRadius = Math.round(clamp(desiredArcRadius, minSafeArcRadius, maxArcRadius));

  const jumpCx = anchorRight - jumpRadius;
  const jumpCy = anchorBottom - jumpRadius;

  // Quarter-arc radiating up (90 deg), diagonal up-left (135 deg), and left (180 deg) from Jump.
  const diagOffset = Math.round(arcRadius * Math.SQRT1_2);

  const jump = makeCircleRect("jump", "Jump", "Jump", jumpCx, jumpCy, jumpSize, true);
  const interact = makeCircleRect(
    "interact",
    "Interact",
    "Interact",
    jumpCx,
    jumpCy - arcRadius,
    secondarySize,
    false,
  );
  const dash = makeCircleRect(
    "dash",
    "Dash",
    "Dash",
    jumpCx - diagOffset,
    jumpCy - diagOffset,
    secondarySize,
    false,
  );
  const sprint = makeCircleRect(
    "sprint",
    "Sprint",
    "Sprint",
    jumpCx - arcRadius,
    jumpCy,
    secondarySize,
    false,
  );

  // Subtle Gyro toggle pill placed cleanly above Interact with >= 14px gap.
  const gyroWidth = 84;
  const gyroHeight = MIN_TOUCH_TARGET_PX;
  const gyroTop = Math.max(marginTop, interact.top - 16 - gyroHeight);
  const gyro = makePillRect("gyro", "Gyro", "Gyro camera toggle", anchorRight, gyroTop, gyroWidth, gyroHeight);

  const buttons: Record<MobileActionId, ThumbButtonRect> = {
    jump,
    sprint,
    interact,
    dash,
  };

  return {
    viewportWidth: width,
    viewportHeight: height,
    orientation,
    moveZoneWidth,
    safeArea,
    buttons,
    gyro,
    allTargets: [jump, interact, dash, sprint, gyro],
  };
}

/** Pure AABB overlap test between two thumb targets (strict overlap, touching edges allowed if gap=0). */
export function targetsOverlap(a: ThumbButtonRect, b: ThumbButtonRect, minGapPx = 0): boolean {
  return !(
    a.right + minGapPx <= b.left ||
    b.right + minGapPx <= a.left ||
    a.bottom + minGapPx <= b.top ||
    b.bottom + minGapPx <= a.top
  );
}

/** Returns all pairs of targets that overlap or violate `minGapPx`. */
export function findOverlappingTargets(
  targets: readonly ThumbButtonRect[],
  minGapPx = 0,
): Array<readonly [ThumbButtonRect, ThumbButtonRect]> {
  const overlaps: Array<readonly [ThumbButtonRect, ThumbButtonRect]> = [];
  for (let i = 0; i < targets.length; i++) {
    for (let j = i + 1; j < targets.length; j++) {
      if (targetsOverlap(targets[i], targets[j], minGapPx)) {
        overlaps.push([targets[i], targets[j]]);
      }
    }
  }
  return overlaps;
}

/** Hit-test whether a screen coordinate falls inside a target rect. */
export function hitTestTarget(target: ThumbButtonRect, x: number, y: number): boolean {
  return x >= target.left && x <= target.right && y >= target.top && y <= target.bottom;
}

/**
 * Request iOS 13+ DeviceOrientationEvent permission when required, with safe fallback
 * on Android/Desktop/non-browser environments. Never throws.
 */
export async function requestGyroPermission(): Promise<GyroPermissionState> {
  if (typeof globalThis === "undefined") return "unsupported";
  const g = globalThis as unknown as {
    DeviceOrientationEvent?: {
      requestPermission?: () => Promise<"granted" | "denied">;
    };
  };
  const ctor = g.DeviceOrientationEvent;
  if (!ctor) return "unsupported";
  if (typeof ctor.requestPermission === "function") {
    try {
      const result = await ctor.requestPermission();
      return result === "granted" ? "granted" : "denied";
    } catch {
      return "denied";
    }
  }
  return "granted";
}

function createInitialActions(): Record<MobileActionId, ActionButtonState> {
  return {
    jump: { id: "jump", pressed: false, pointerId: null, lastTriggeredAt: null, triggerCount: 0, pending: false },
    sprint: { id: "sprint", pressed: false, pointerId: null, lastTriggeredAt: null, triggerCount: 0, pending: false },
    interact: { id: "interact", pressed: false, pointerId: null, lastTriggeredAt: null, triggerCount: 0, pending: false },
    dash: { id: "dash", pressed: false, pointerId: null, lastTriggeredAt: null, triggerCount: 0, pending: false },
  };
}

/**
 * Stateful multi-touch PUBG/Free-Fire controller & observable store (useSyncExternalStore-compatible).
 */
export class MobileControlsController {
  private readonly joystickRadius: number;
  private readonly deadZone: number;
  private readonly moveZoneRatio: number;
  private readonly sprintLockRatio: number;
  private readonly onHaptic?: (durationMs: number) => void;

  private movePointerId: number | null = null;
  private stickOrigin: Vec2 = { x: 0, y: 0 };
  private stickKnob: Vec2 = { x: 0, y: 0 };
  private stickUpwardPx = 0;
  private inSprintLockZone = false;

  private lookPointerId: number | null = null;
  private lookLast: Vec2 = { x: 0, y: 0 };

  private readonly actionPointers = new Map<number, MobileActionId>();
  private actions: Record<MobileActionId, ActionButtonState> = createInitialActions();

  private move: Vec2 = { x: 0, y: 0 };
  private camYaw: number;
  private camPitch: number;
  private lookSensitivity: number;
  private pendingLookDelta = { yaw: 0, pitch: 0 };

  private sprintLocked = false;
  private sprintToggled = false;
  private sprintLockedDuringCurrentDrag = false;

  private gyroEnabled = false;
  private gyroPermission: GyroPermissionState = "unknown";
  private lastGyroSample: { alpha: number; beta: number; gamma: number } | null = null;

  private layout: ThumbArcLayout;
  private snapshot: MobileControlsSnapshot;
  private readonly listeners = new Set<() => void>();

  constructor(options: MobileControlsOptions = {}) {
    this.joystickRadius = Math.max(24, options.joystickRadius ?? MOBILE_JOYSTICK_RADIUS);
    this.deadZone = clamp(options.deadZone ?? MOBILE_DEAD_ZONE, 0, 0.5);
    this.moveZoneRatio = clamp(options.moveZoneRatio ?? MOBILE_MOVE_ZONE_RATIO, 0.25, 0.75);
    this.sprintLockRatio = Math.max(1.05, options.sprintLockRatio ?? SPRINT_LOCK_THRESHOLD_RATIO);
    this.lookSensitivity = clampSensitivity(options.lookSensitivity ?? DEFAULT_LOOK_SENSITIVITY);
    this.camYaw = options.initialYaw ?? 0;
    this.camPitch = clampPitch(options.initialPitch ?? 0.28);
    this.onHaptic = options.onHaptic;
    this.layout = computeThumbArcLayout(
      options.viewportWidth ?? 390,
      options.viewportHeight ?? 844,
      options.safeArea,
    );
    this.snapshot = this.buildSnapshot();
  }

  /** Subscribe for React `useSyncExternalStore` or imperative HUD updates. */
  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  };

  /** Returns an immutable snapshot whose reference only changes when state mutates. */
  getSnapshot = (): MobileControlsSnapshot => this.snapshot;

  private emit(): void {
    this.snapshot = this.buildSnapshot();
    for (const listener of this.listeners) {
      listener();
    }
  }

  private triggerHaptic(durationMs: number): void {
    if (this.onHaptic) {
      this.onHaptic(durationMs);
      return;
    }
    if (typeof navigator !== "undefined" && typeof navigator.vibrate === "function") {
      try {
        navigator.vibrate(durationMs);
      } catch {
        // Ignore blocked haptics in restricted contexts.
      }
    }
  }

  private buildSnapshot(): MobileControlsSnapshot {
    const sprintLockThresholdPx = this.joystickRadius * this.sprintLockRatio;
    const stick: StickVisualState | null =
      this.movePointerId === null
        ? null
        : {
            pointerId: this.movePointerId,
            origin: { ...this.stickOrigin },
            knob: { ...this.stickKnob },
            upwardPx: this.stickUpwardPx,
            sprintLockProgress: clamp(this.stickUpwardPx / sprintLockThresholdPx, 0, 1),
            inSprintLockZone: this.inSprintLockZone,
          };

    const activePointerCount =
      (this.movePointerId !== null ? 1 : 0) +
      (this.lookPointerId !== null ? 1 : 0) +
      this.actionPointers.size;

    return {
      move: { ...this.move },
      camYaw: this.camYaw,
      camPitch: this.camPitch,
      lookSensitivity: this.lookSensitivity,
      stick,
      movePointerId: this.movePointerId,
      lookPointerId: this.lookPointerId,
      sprintLocked: this.sprintLocked,
      sprintToggled: this.sprintToggled,
      sprinting: this.sprintLocked || this.sprintToggled,
      gyroEnabled: this.gyroEnabled,
      gyroPermission: this.gyroPermission,
      actions: {
        jump: { ...this.actions.jump },
        sprint: { ...this.actions.sprint },
        interact: { ...this.actions.interact },
        dash: { ...this.actions.dash },
      },
      activePointerCount,
      layout: this.layout,
    };
  }

  /** Update viewport dimensions & safe-area insets (recomputes thumb-arc layout). */
  setViewport(width: number, height: number, safeArea?: Partial<SafeAreaInsets>): ThumbArcLayout {
    const next = computeThumbArcLayout(width, height, safeArea ?? this.layout.safeArea);
    if (
      next.viewportWidth !== this.layout.viewportWidth ||
      next.viewportHeight !== this.layout.viewportHeight ||
      next.safeArea.top !== this.layout.safeArea.top ||
      next.safeArea.right !== this.layout.safeArea.right ||
      next.safeArea.bottom !== this.layout.safeArea.bottom ||
      next.safeArea.left !== this.layout.safeArea.left
    ) {
      this.layout = next;
      this.emit();
    }
    return this.layout;
  }

  /** Configure right-half look & gyro sensitivity in [0.5, 2.0]. */
  setLookSensitivity(sensitivity: number): number {
    const clamped = clampSensitivity(sensitivity);
    if (clamped !== this.lookSensitivity) {
      this.lookSensitivity = clamped;
      this.emit();
    }
    return this.lookSensitivity;
  }

  /** Enable or disable gyroscope camera assist (disabled by default). */
  setGyroEnabled(enabled: boolean, permission?: GyroPermissionState): boolean {
    let changed = false;
    if (permission && permission !== this.gyroPermission) {
      this.gyroPermission = permission;
      changed = true;
    }
    if (this.gyroEnabled !== enabled) {
      this.gyroEnabled = enabled;
      this.lastGyroSample = null; // establish fresh baseline on next sample (no snap)
      changed = true;
    }
    if (changed) this.emit();
    return this.gyroEnabled;
  }

  toggleGyro(): boolean {
    return this.setGyroEnabled(!this.gyroEnabled);
  }

  /** Request permission (when needed) and toggle gyro safely. */
  async toggleGyroWithPermission(): Promise<boolean> {
    if (this.gyroEnabled) {
      return this.setGyroEnabled(false);
    }
    const perm = await requestGyroPermission();
    if (perm === "granted") {
      return this.setGyroEnabled(true, perm);
    }
    return this.setGyroEnabled(false, perm);
  }

  /** Explicitly engage or cancel auto-sprint lock. */
  setSprintLocked(locked: boolean): void {
    if (this.sprintLocked === locked) return;
    this.sprintLocked = locked;
    if (locked && this.movePointerId === null) {
      this.move = { x: 0, y: 1 };
    } else if (!locked && this.movePointerId === null) {
      this.move = { x: 0, y: 0 };
    }
    this.emit();
  }

  /**
   * Handle touch/pointer down on the primary play surface (canvas / touch layer).
   * - Left half (`clientX < width * 0.48`, non-mouse): spawns floating left thumbstick.
   *   If sprint-lock was coasting with no active stick, re-tapping disengages sprint-lock.
   * - Right half (or mouse anywhere): binds independent `lookPointerId` for free-look drag.
   * - Already-bound pointer IDs (e.g. an action button pointer) are never clobbered.
   */
  handlePointerDown(ev: MobilePointerInput): MobileControlsEvent {
    const width = ev.viewportWidth ?? this.layout.viewportWidth;
    if (ev.viewportWidth && ev.viewportHeight) {
      this.setViewport(ev.viewportWidth, ev.viewportHeight);
    }

    // Never hijack a pointer already bound to another role.
    if (
      ev.pointerId === this.movePointerId ||
      ev.pointerId === this.lookPointerId ||
      this.actionPointers.has(ev.pointerId)
    ) {
      return {
        moveChanged: false,
        lookChanged: false,
        sprintLockChanged: false,
        move: { ...this.move },
        lookDelta: { yaw: 0, pitch: 0 },
      };
    }

    const isLeftMoveZone = ev.pointerType !== "mouse" && ev.clientX < width * this.moveZoneRatio;
    if (isLeftMoveZone) {
      if (this.movePointerId !== null) {
        // Second finger on left half must not clobber the active thumbstick.
        return {
          moveChanged: false,
          lookChanged: false,
          sprintLockChanged: false,
          move: { ...this.move },
          lookDelta: { yaw: 0, pitch: 0 },
        };
      }
      const prevSprintLocked = this.sprintLocked;
      // Re-tapping after releasing auto-sprint disengages sprint lock cleanly.
      if (this.sprintLocked) {
        this.sprintLocked = false;
      }
      this.movePointerId = ev.pointerId;
      this.stickOrigin = { x: ev.clientX, y: ev.clientY };
      this.stickKnob = { x: ev.clientX, y: ev.clientY };
      this.stickUpwardPx = 0;
      this.inSprintLockZone = false;
      this.sprintLockedDuringCurrentDrag = false;
      this.move = { x: 0, y: 0 };
      this.emit();
      return {
        moveChanged: true,
        lookChanged: false,
        sprintLockChanged: prevSprintLocked !== this.sprintLocked,
        move: { ...this.move },
        lookDelta: { yaw: 0, pitch: 0 },
      };
    }

    // Right half (or mouse) binds camera look only if no look pointer is currently active.
    if (this.lookPointerId === null) {
      this.lookPointerId = ev.pointerId;
      this.lookLast = { x: ev.clientX, y: ev.clientY };
      this.emit();
    }

    return {
      moveChanged: false,
      lookChanged: false,
      sprintLockChanged: false,
      move: { ...this.move },
      lookDelta: { yaw: 0, pitch: 0 },
    };
  }

  /** Handle pointer movement for active thumbstick or right-half camera drag. */
  handlePointerMove(ev: MobilePointerInput): MobileControlsEvent {
    // Action button pointers do not move the stick or camera.
    if (this.actionPointers.has(ev.pointerId)) {
      return {
        moveChanged: false,
        lookChanged: false,
        sprintLockChanged: false,
        move: { ...this.move },
        lookDelta: { yaw: 0, pitch: 0 },
      };
    }

    if (ev.pointerId === this.movePointerId) {
      const dx = ev.clientX - this.stickOrigin.x;
      const dy = ev.clientY - this.stickOrigin.y;
      const upwardPx = -dy;
      const thresholdPx = this.joystickRadius * this.sprintLockRatio;
      const pullbackPx = this.joystickRadius * SPRINT_UNLOCK_PULLBACK_RATIO;

      this.stickKnob = clampStickKnob(this.stickOrigin, ev.clientX, ev.clientY, this.joystickRadius);
      this.stickUpwardPx = Math.max(0, upwardPx);

      const prevSprintLocked = this.sprintLocked;
      const predominantlyUpward = upwardPx >= thresholdPx && Math.abs(dx) <= upwardPx * 0.85;
      this.inSprintLockZone = predominantlyUpward;

      if (predominantlyUpward) {
        if (!this.sprintLocked) {
          this.sprintLocked = true;
          this.sprintLockedDuringCurrentDrag = true;
          this.triggerHaptic(14);
        }
      } else if (this.sprintLocked && this.sprintLockedDuringCurrentDrag && upwardPx < pullbackPx) {
        // Dragging the stick back down cancels the auto-sprint latch.
        this.sprintLocked = false;
        this.sprintLockedDuringCurrentDrag = false;
      }

      this.move = computeStickVector(dx, dy, this.joystickRadius, this.deadZone);
      this.emit();
      return {
        moveChanged: true,
        lookChanged: false,
        sprintLockChanged: prevSprintLocked !== this.sprintLocked,
        move: { ...this.move },
        lookDelta: { yaw: 0, pitch: 0 },
      };
    }

    if (ev.pointerId === this.lookPointerId) {
      const dx = ev.clientX - this.lookLast.x;
      const dy = ev.clientY - this.lookLast.y;
      this.lookLast = { x: ev.clientX, y: ev.clientY };

      const prevYaw = this.camYaw;
      const prevPitch = this.camPitch;
      const dYaw = -dx * BASE_LOOK_YAW_RAD_PER_PX * this.lookSensitivity;
      const nextPitch = clampPitch(prevPitch + dy * BASE_LOOK_PITCH_RAD_PER_PX * this.lookSensitivity);
      const dPitch = nextPitch - prevPitch;

      this.camYaw = prevYaw + dYaw;
      this.camPitch = nextPitch;
      this.pendingLookDelta.yaw += dYaw;
      this.pendingLookDelta.pitch += dPitch;
      this.emit();

      return {
        moveChanged: false,
        lookChanged: dYaw !== 0 || dPitch !== 0,
        sprintLockChanged: false,
        move: { ...this.move },
        lookDelta: { yaw: dYaw, pitch: dPitch },
      };
    }

    return {
      moveChanged: false,
      lookChanged: false,
      sprintLockChanged: false,
      move: { ...this.move },
      lookDelta: { yaw: 0, pitch: 0 },
    };
  }

  /** Handle pointer release for move, look, or an action button (strictly isolated by pointerId). */
  handlePointerUp(pointerId: number): MobileControlsEvent {
    const actionId = this.actionPointers.get(pointerId);
    if (actionId) {
      return this.releaseAction(actionId, pointerId);
    }

    if (pointerId === this.movePointerId) {
      this.movePointerId = null;
      this.stickUpwardPx = 0;
      this.inSprintLockZone = false;
      this.sprintLockedDuringCurrentDrag = false;
      // PUBG auto-sprint latch: releasing while sprintLocked keeps forward sprint active.
      this.move = this.sprintLocked ? { x: 0, y: 1 } : { x: 0, y: 0 };
      this.emit();
      return {
        moveChanged: true,
        lookChanged: false,
        sprintLockChanged: false,
        move: { ...this.move },
        lookDelta: { yaw: 0, pitch: 0 },
      };
    }

    if (pointerId === this.lookPointerId) {
      this.lookPointerId = null;
      this.emit();
    }

    return {
      moveChanged: false,
      lookChanged: false,
      sprintLockChanged: false,
      move: { ...this.move },
      lookDelta: { yaw: 0, pitch: 0 },
    };
  }

  handlePointerCancel(pointerId: number): MobileControlsEvent {
    return this.handlePointerUp(pointerId);
  }

  /**
   * Trigger a right-thumb action button (`jump`, `sprint`, `interact`, `dash`) on its own pointerId.
   * Never interferes with active left-stick movement or right-half camera drag.
   */
  pressAction(action: MobileActionId, pointerId: number, nowMs = Date.now()): MobileControlsEvent {
    // Only register non-negative pointer IDs (keyboard fallback may pass -1).
    if (pointerId >= 0) {
      this.actionPointers.set(pointerId, action);
    }

    const prev = this.actions[action];
    const prevSprintLocked = this.sprintLocked;

    if (action === "sprint") {
      if (this.sprintLocked) {
        this.sprintLocked = false;
        this.sprintToggled = false;
        if (this.movePointerId === null) {
          this.move = { x: 0, y: 0 };
        }
      } else {
        this.sprintToggled = !this.sprintToggled;
      }
    }

    this.actions[action] = {
      id: action,
      pressed: pointerId >= 0,
      pointerId: pointerId >= 0 ? pointerId : null,
      lastTriggeredAt: nowMs,
      triggerCount: prev.triggerCount + 1,
      pending: true,
    };

    this.triggerHaptic(action === "jump" || action === "interact" ? 12 : 8);
    this.emit();

    return {
      moveChanged: prevSprintLocked !== this.sprintLocked && this.movePointerId === null,
      lookChanged: false,
      actionTriggered: action,
      sprintLockChanged: prevSprintLocked !== this.sprintLocked,
      move: { ...this.move },
      lookDelta: { yaw: 0, pitch: 0 },
    };
  }

  /** Release a right-thumb action button without affecting move or look pointers. */
  releaseAction(action: MobileActionId, pointerId?: number): MobileControlsEvent {
    if (pointerId !== undefined) {
      const bound = this.actionPointers.get(pointerId);
      if (bound === action) {
        this.actionPointers.delete(pointerId);
      }
    } else {
      for (const [pid, act] of this.actionPointers.entries()) {
        if (act === action) this.actionPointers.delete(pid);
      }
    }

    // Check if another pointer is still holding the same action.
    let remainingPointerId: number | null = null;
    for (const [pid, act] of this.actionPointers.entries()) {
      if (act === action) {
        remainingPointerId = pid;
        break;
      }
    }

    const prev = this.actions[action];
    if (prev.pressed !== (remainingPointerId !== null) || prev.pointerId !== remainingPointerId) {
      this.actions[action] = {
        ...prev,
        pressed: remainingPointerId !== null,
        pointerId: remainingPointerId,
      };
      this.emit();
    }

    return {
      moveChanged: false,
      lookChanged: false,
      sprintLockChanged: false,
      move: { ...this.move },
      lookDelta: { yaw: 0, pitch: 0 },
    };
  }

  /**
   * Apply a DeviceOrientationEvent gyroscope sample as incremental yaw/pitch deltas.
   * No-op when `gyroEnabled === false` (disabled by default safe mode).
   */
  applyGyroOrientation(sample: GyroOrientationSample): MobileControlsEvent {
    if (!this.gyroEnabled) {
      return {
        moveChanged: false,
        lookChanged: false,
        sprintLockChanged: false,
        move: { ...this.move },
        lookDelta: { yaw: 0, pitch: 0 },
      };
    }

    const { alpha, beta, gamma } = sample;
    if (
      alpha === null ||
      beta === null ||
      gamma === null ||
      !Number.isFinite(alpha) ||
      !Number.isFinite(beta) ||
      !Number.isFinite(gamma)
    ) {
      return {
        moveChanged: false,
        lookChanged: false,
        sprintLockChanged: false,
        move: { ...this.move },
        lookDelta: { yaw: 0, pitch: 0 },
      };
    }

    if (this.lastGyroSample === null) {
      this.lastGyroSample = { alpha, beta, gamma };
      return {
        moveChanged: false,
        lookChanged: false,
        sprintLockChanged: false,
        move: { ...this.move },
        lookDelta: { yaw: 0, pitch: 0 },
      };
    }

    const dAlpha = wrapAngleDeltaDeg(alpha - this.lastGyroSample.alpha);
    const dBeta = wrapAngleDeltaDeg(beta - this.lastGyroSample.beta);
    const dGamma = wrapAngleDeltaDeg(gamma - this.lastGyroSample.gamma);
    this.lastGyroSample = { alpha, beta, gamma };

    // Reject single-frame sensor wrap/gimbal spikes.
    if (
      Math.abs(dAlpha) > MAX_GYRO_STEP_DEG ||
      Math.abs(dBeta) > MAX_GYRO_STEP_DEG ||
      Math.abs(dGamma) > MAX_GYRO_STEP_DEG
    ) {
      return {
        moveChanged: false,
        lookChanged: false,
        sprintLockChanged: false,
        move: { ...this.move },
        lookDelta: { yaw: 0, pitch: 0 },
      };
    }

    const orient = ((sample.screenOrientationDeg ?? 0) % 360 + 360) % 360;
    let rawPitchDeg = dBeta;
    let rawYawDeg = dAlpha;
    if (orient === 90) {
      rawPitchDeg = -dGamma;
      rawYawDeg = dAlpha;
    } else if (orient === 270) {
      rawPitchDeg = dGamma;
      rawYawDeg = dAlpha;
    }

    const gain = BASE_GYRO_RAD_PER_DEG * this.lookSensitivity;
    const dYaw = rawYawDeg * gain;
    const prevPitch = this.camPitch;
    const nextPitch = clampPitch(prevPitch + rawPitchDeg * gain);
    const dPitch = nextPitch - prevPitch;

    this.camYaw += dYaw;
    this.camPitch = nextPitch;
    this.pendingLookDelta.yaw += dYaw;
    this.pendingLookDelta.pitch += dPitch;
    this.emit();

    return {
      moveChanged: false,
      lookChanged: dYaw !== 0 || dPitch !== 0,
      sprintLockChanged: false,
      move: { ...this.move },
      lookDelta: { yaw: dYaw, pitch: dPitch },
    };
  }

  /** Consume one-shot action edge triggers (jump, interact, dash, sprint) for one physics tick. */
  consumeActions(): ConsumedMobileActions {
    const result: ConsumedMobileActions = {
      jump: this.actions.jump.pending,
      interact: this.actions.interact.pending,
      dash: this.actions.dash.pending,
      sprint: this.sprintLocked || this.sprintToggled,
      sprintLocked: this.sprintLocked,
      timestamps: {
        jump: this.actions.jump.lastTriggeredAt,
        sprint: this.actions.sprint.lastTriggeredAt,
        interact: this.actions.interact.lastTriggeredAt,
        dash: this.actions.dash.lastTriggeredAt,
      },
    };

    let cleared = false;
    for (const id of ["jump", "sprint", "interact", "dash"] as const) {
      if (this.actions[id].pending) {
        this.actions[id] = { ...this.actions[id], pending: false };
        cleared = true;
      }
    }
    if (cleared) this.emit();
    return result;
  }

  /** Consume accumulated camera yaw/pitch delta since the last frame. */
  consumeLookDelta(): { yaw: number; pitch: number } {
    const delta = { yaw: this.pendingLookDelta.yaw, pitch: this.pendingLookDelta.pitch };
    this.pendingLookDelta.yaw = 0;
    this.pendingLookDelta.pitch = 0;
    return delta;
  }

  /** Build a fixed-step MoveIntent-compatible object (consumes one-shot triggers). */
  readMoveIntent(): MobileMoveIntent {
    const acts = this.consumeActions();
    return {
      forward: this.move.y,
      right: this.move.x,
      run: acts.sprint,
      walk: false,
      jump: acts.jump,
      interact: acts.interact,
      dash: acts.dash,
      camYaw: this.camYaw,
      camPitch: this.camPitch,
    };
  }

  /** Clear all active touches, movement, sprint-lock, and pending actions (e.g. on window blur). */
  reset(): void {
    this.movePointerId = null;
    this.lookPointerId = null;
    this.actionPointers.clear();
    this.stickUpwardPx = 0;
    this.inSprintLockZone = false;
    this.sprintLockedDuringCurrentDrag = false;
    this.sprintLocked = false;
    this.sprintToggled = false;
    this.move = { x: 0, y: 0 };
    this.pendingLookDelta.yaw = 0;
    this.pendingLookDelta.pitch = 0;
    this.lastGyroSample = null;
    this.actions = createInitialActions();
    this.emit();
  }
}

/** Shared singleton controller read by HUD and fixed-step loop. */
export const mobileControls = new MobileControlsController();

/**
 * Attach DOM pointer and DeviceOrientation listeners to a surface element.
 * Returns a clean unsubscribe callback.
 */
export function installMobileControls(
  target: HTMLElement,
  controller: MobileControlsController = mobileControls,
): () => void {
  const onPointerDown = (e: PointerEvent) => {
    if (e.pointerType === "mouse" && e.button !== 0) return;
    target.setPointerCapture?.(e.pointerId);
    controller.handlePointerDown({
      pointerId: e.pointerId,
      pointerType: (e.pointerType as MobilePointerKind) || "touch",
      clientX: e.clientX,
      clientY: e.clientY,
      viewportWidth: window.innerWidth,
      viewportHeight: window.innerHeight,
    });
  };

  const onPointerMove = (e: PointerEvent) => {
    controller.handlePointerMove({
      pointerId: e.pointerId,
      pointerType: (e.pointerType as MobilePointerKind) || "touch",
      clientX: e.clientX,
      clientY: e.clientY,
      viewportWidth: window.innerWidth,
      viewportHeight: window.innerHeight,
    });
  };

  const onPointerUp = (e: PointerEvent) => {
    controller.handlePointerUp(e.pointerId);
  };

  const onPointerCancel = (e: PointerEvent) => {
    controller.handlePointerCancel(e.pointerId);
  };

  const onDeviceOrientation = (e: DeviceOrientationEvent) => {
    const orient =
      typeof window.screen?.orientation?.angle === "number" ? window.screen.orientation.angle : 0;
    controller.applyGyroOrientation({
      alpha: e.alpha,
      beta: e.beta,
      gamma: e.gamma,
      screenOrientationDeg: orient,
    });
  };

  const onResize = () => {
    controller.setViewport(window.innerWidth, window.innerHeight);
  };

  const onBlur = () => {
    controller.reset();
  };

  onResize();
  target.addEventListener("pointerdown", onPointerDown);
  target.addEventListener("pointermove", onPointerMove);
  target.addEventListener("pointerup", onPointerUp);
  target.addEventListener("pointercancel", onPointerCancel);
  window.addEventListener("deviceorientation", onDeviceOrientation);
  window.addEventListener("resize", onResize);
  window.addEventListener("blur", onBlur);

  return () => {
    target.removeEventListener("pointerdown", onPointerDown);
    target.removeEventListener("pointermove", onPointerMove);
    target.removeEventListener("pointerup", onPointerUp);
    target.removeEventListener("pointercancel", onPointerCancel);
    window.removeEventListener("deviceorientation", onDeviceOrientation);
    window.removeEventListener("resize", onResize);
    window.removeEventListener("blur", onBlur);
    controller.reset();
  };
}
