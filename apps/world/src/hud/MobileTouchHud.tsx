/**
 * Accessible PUBG / Free-Fire mobile touch HUD overlay (SDT-MOB-001; docs/plans/03 §2).
 *
 * Renders:
 * - Floating left thumbstick + upward sprint-lock chevron indicator
 * - Ergonomic right-thumb action arc (Jump, Interact, Dash, Sprint) with >= 48px targets (>= 56px Jump)
 * - Subtle Gyroscope camera toggle pill with safe permission fallback
 *
 * Supports automatic touch-device detection OR `forceVisible` preview mode for testing/accessibility.
 */
import {
  useEffect,
  useState,
  useSyncExternalStore,
  type CSSProperties,
  type KeyboardEvent,
  type PointerEvent as ReactPointerEvent,
} from "react";
import {
  MOBILE_JOYSTICK_RADIUS,
  SPRINT_LOCK_THRESHOLD_RATIO,
  mobileControls,
  type MobileActionId,
  type MobileControlsController,
  type ThumbButtonRect,
} from "../core/mobileControls";
import "./mobile-touch-hud.css";

export interface MobileTouchHudProps {
  readonly controller?: MobileControlsController;
  /** Force the overlay visible on non-touch devices for testing or accessibility preview. */
  readonly forceVisible?: boolean;
  /** Highlight the Interact button when the player is near a repo pad, exhibit, or terminal. */
  readonly interactAvailable?: boolean;
  /** Optional callback fired whenever a thumb-arc action button is triggered. */
  readonly onAction?: (action: MobileActionId) => void;
  readonly className?: string;
}

const ACTION_ORDER: readonly MobileActionId[] = ["jump", "interact", "dash", "sprint"];

function detectTouchDevice(): boolean {
  if (typeof window === "undefined") return false;
  const coarse = window.matchMedia?.("(pointer: coarse)").matches ?? false;
  const touchPoints = typeof navigator !== "undefined" ? navigator.maxTouchPoints > 0 : false;
  return coarse || touchPoints;
}

function rectToStyle(rect: ThumbButtonRect): CSSProperties {
  return {
    left: `${rect.left}px`,
    top: `${rect.top}px`,
    width: `${rect.width}px`,
    height: `${rect.height}px`,
  };
}

function stickBaseStyle(originX: number, originY: number, radius: number): CSSProperties {
  return {
    left: `${Math.round(originX - radius)}px`,
    top: `${Math.round(originY - radius)}px`,
    width: `${Math.round(radius * 2)}px`,
    height: `${Math.round(radius * 2)}px`,
  };
}

function stickKnobStyle(knobX: number, knobY: number): CSSProperties {
  return {
    left: `${Math.round(knobX - 24)}px`,
    top: `${Math.round(knobY - 24)}px`,
  };
}

function sprintChevronStyle(originX: number, originY: number, radius: number): CSSProperties {
  return {
    left: `${Math.round(originX)}px`,
    top: `${Math.round(originY - radius * SPRINT_LOCK_THRESHOLD_RATIO - 16)}px`,
  };
}

function ActionGlyph({ action }: { readonly action: MobileActionId }) {
  switch (action) {
    case "jump":
      return (
        <svg className="mth-glyph-icon" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path
            d="M12 19V5M12 5L6 11M12 5L18 11"
            stroke="currentColor"
            strokeWidth="2.2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      );
    case "interact":
      return (
        <svg className="mth-glyph-icon" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <rect x="4" y="4" width="16" height="16" rx="3" stroke="currentColor" strokeWidth="2" />
          <path d="M9 12H15M12 9V15" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
        </svg>
      );
    case "dash":
      return (
        <svg className="mth-glyph-icon" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path
            d="M4 12H18M13 6L19 12L13 18"
            stroke="currentColor"
            strokeWidth="2.2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      );
    case "sprint":
      return (
        <svg className="mth-glyph-icon" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path
            d="M5 17L10 7L14 13L19 7"
            stroke="currentColor"
            strokeWidth="2.2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      );
  }
}

export function MobileTouchHud({
  controller = mobileControls,
  forceVisible = false,
  interactAvailable = false,
  onAction,
  className,
}: MobileTouchHudProps) {
  const [isTouch, setIsTouch] = useState<boolean>(detectTouchDevice);
  const snapshot = useSyncExternalStore(
    controller.subscribe,
    controller.getSnapshot,
    controller.getSnapshot,
  );

  useEffect(() => {
    if (typeof window === "undefined") return;
    const updateViewport = () => {
      controller.setViewport(window.innerWidth, window.innerHeight);
    };
    updateViewport();

    const mq = window.matchMedia?.("(pointer: coarse)");
    const updateTouch = () => setIsTouch(detectTouchDevice());
    mq?.addEventListener?.("change", updateTouch);
    window.addEventListener("resize", updateViewport);
    window.addEventListener("orientationchange", updateViewport);

    return () => {
      mq?.removeEventListener?.("change", updateTouch);
      window.removeEventListener("resize", updateViewport);
      window.removeEventListener("orientationchange", updateViewport);
    };
  }, [controller]);

  if (!forceVisible && !isTouch) {
    return null;
  }

  const { stick, layout, sprintLocked, sprinting, gyroEnabled, gyroPermission, actions } = snapshot;

  const handleActionPointerDown =
    (action: MobileActionId) => (e: ReactPointerEvent<HTMLButtonElement>) => {
      e.stopPropagation();
      e.preventDefault();
      e.currentTarget.setPointerCapture?.(e.pointerId);
      controller.pressAction(action, e.pointerId);
      onAction?.(action);
    };

  const handleActionPointerUp =
    (action: MobileActionId) => (e: ReactPointerEvent<HTMLButtonElement>) => {
      e.stopPropagation();
      controller.releaseAction(action, e.pointerId);
    };

  const handleActionKeyDown =
    (action: MobileActionId) => (e: KeyboardEvent<HTMLButtonElement>) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        controller.pressAction(action, -1);
        onAction?.(action);
      }
    };

  const handleGyroPointerDown = (e: ReactPointerEvent<HTMLButtonElement>) => {
    e.stopPropagation();
  };

  const handleGyroClick = () => {
    void controller.toggleGyroWithPermission();
  };

  const handleCancelSprintLock = (e: ReactPointerEvent<HTMLButtonElement>) => {
    e.stopPropagation();
    e.preventDefault();
    controller.setSprintLocked(false);
  };

  const gyroStatusLabel =
    gyroPermission === "denied"
      ? "Blocked"
      : gyroPermission === "unsupported"
        ? "N/A"
        : gyroEnabled
          ? "On"
          : "Off";

  const rootClassName = className ? `mth-layer ${className}` : "mth-layer";

  return (
    <div className={rootClassName} role="region" aria-label="Mobile touch controls">
      {stick && (
        <>
          <div
            className={
              sprintLocked || stick.inSprintLockZone
                ? "mth-sprint-chevron mth-sprint-chevron--active"
                : "mth-sprint-chevron"
            }
            style={sprintChevronStyle(stick.origin.x, stick.origin.y, MOBILE_JOYSTICK_RADIUS)}
            aria-hidden="true"
          >
            <svg className="mth-glyph-icon" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path
                d="M7 15L12 10L17 15M7 10L12 5L17 10"
                stroke="currentColor"
                strokeWidth="2.2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
            <span>{sprintLocked ? "Sprint Locked" : "Sprint Lock"}</span>
          </div>
          <div
            className={sprintLocked ? "mth-stick-base mth-stick-base--locked" : "mth-stick-base"}
            style={stickBaseStyle(stick.origin.x, stick.origin.y, MOBILE_JOYSTICK_RADIUS)}
            aria-hidden="true"
          />
          <div
            className={sprintLocked ? "mth-stick-knob mth-stick-knob--locked" : "mth-stick-knob"}
            style={stickKnobStyle(stick.knob.x, stick.knob.y)}
            aria-hidden="true"
          />
        </>
      )}

      {sprintLocked && !stick && (
        <button
          type="button"
          className="mth-sprint-lock-btn"
          aria-label="Sprint Locked, tap to release"
          onPointerDown={handleCancelSprintLock}
          onClick={() => controller.setSprintLocked(false)}
        >
          <span className="mth-label-text">Sprint Locked</span>
        </button>
      )}

      <button
        type="button"
        className={gyroEnabled ? "mth-gyro-btn mth-gyro-btn--on" : "mth-gyro-btn"}
        style={rectToStyle(layout.gyro)}
        aria-pressed={gyroEnabled}
        aria-label={`Gyro ${gyroStatusLabel}`}
        data-control="gyro"
        onPointerDown={handleGyroPointerDown}
        onClick={handleGyroClick}
      >
        <span
          className={gyroEnabled ? "mth-status-dot mth-status-dot--on" : "mth-status-dot"}
          aria-hidden="true"
        />
        <span className="mth-label-text">Gyro {gyroStatusLabel}</span>
      </button>

      {ACTION_ORDER.map((actionId) => {
        const rect = layout.buttons[actionId];
        const state = actions[actionId];
        const isSprintActive = actionId === "sprint" && sprinting;
        const isContextHighlighted = actionId === "interact" && interactAvailable;

        const classes = ["mth-action-btn"];
        if (rect.isPrimary) classes.push("mth-action-btn--primary");
        if (isSprintActive) classes.push("mth-action-btn--active");
        if (state.pressed) classes.push("mth-action-btn--pressed");
        if (isContextHighlighted) classes.push("mth-action-btn--context");

        return (
          <button
            key={actionId}
            type="button"
            className={classes.join(" ")}
            style={rectToStyle(rect)}
            data-action={actionId}
            aria-label={rect.ariaLabel}
            aria-pressed={actionId === "sprint" ? sprinting : undefined}
            onPointerDown={handleActionPointerDown(actionId)}
            onPointerUp={handleActionPointerUp(actionId)}
            onPointerCancel={handleActionPointerUp(actionId)}
            onKeyDown={handleActionKeyDown(actionId)}
          >
            <ActionGlyph action={actionId} />
            <span className="mth-label-text">{rect.label}</span>
          </button>
        );
      })}
    </div>
  );
}
