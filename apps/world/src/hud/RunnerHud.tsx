/**
 * Accessible HUD overlay for Temple Run 3-lane spline pathway mode (SDT-MOB-002; docs/plans/03 §3).
 *
 * Renders:
 * - Full-screen touch swipe surface classifying 4-way swipes (Left / Right / Up / Down)
 * - Live telemetry: Score, Distance (m), XP Orbs, Combo Multiplier, Speed/Zone badge, Shields, Lane
 * - Exit Runner button and accessible >= 48px on-screen lane / jump / slide fallback controls
 * - Run-complete summary dialog with High Score tracking and Run Again / Exit Runner actions
 */
import {
  useRef,
  useSyncExternalStore,
  type PointerEvent as ReactPointerEvent,
} from "react";
import {
  RUNNER_ZONES,
  runnerLaneLabel,
  runnerStore,
  type RunnerInput,
  type RunnerStore,
  type RunnerSwipeDirection,
} from "../world/runner/physics";
import "./runner-hud.css";

export interface RunnerHudProps {
  /** Runner store bridge (defaults to shared `runnerStore`). */
  readonly store?: RunnerStore;
  /** Force the HUD visible even when runner mode is inactive (testing / preview). */
  readonly forceVisible?: boolean;
  /** Callback invoked after the player exits Runner mode. */
  readonly onExit?: () => void;
  /** Optional callback fired whenever a touch swipe is recognized. */
  readonly onSwipe?: (direction: RunnerSwipeDirection) => void;
  readonly className?: string;
}

interface SwipeStart {
  readonly pointerId: number;
  readonly x: number;
  readonly y: number;
  readonly timeMs: number;
}

function ControlGlyph({ kind }: { readonly kind: "left" | "right" | "jump" | "slide" | "exit" }) {
  switch (kind) {
    case "left":
      return (
        <svg className="runner-hud-glyph-icon" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path
            d="M15 6L9 12L15 18"
            stroke="currentColor"
            strokeWidth="2.4"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      );
    case "right":
      return (
        <svg className="runner-hud-glyph-icon" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path
            d="M9 6L15 12L9 18"
            stroke="currentColor"
            strokeWidth="2.4"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      );
    case "jump":
      return (
        <svg className="runner-hud-glyph-icon" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path
            d="M12 19V5M12 5L6 11M12 5L18 11"
            stroke="currentColor"
            strokeWidth="2.4"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      );
    case "slide":
      return (
        <svg className="runner-hud-glyph-icon" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path
            d="M12 5V19M12 19L6 13M12 19L18 13"
            stroke="currentColor"
            strokeWidth="2.4"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      );
    case "exit":
      return (
        <svg className="runner-hud-glyph-icon" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path
            d="M6 6L18 18M18 6L6 18"
            stroke="currentColor"
            strokeWidth="2.2"
            strokeLinecap="round"
          />
        </svg>
      );
  }
}

function buildAnnouncement(
  status: string,
  zoneLabel: string,
  lastEvent: string,
  score: number,
  shields: number,
): string {
  if (status === "completed") {
    return `Run complete. Final score ${score}.`;
  }
  if (lastEvent === "checkpoint") {
    return `Entered ${zoneLabel}.`;
  }
  if (lastEvent === "stumble") {
    return `Obstacle hit. ${shields} shield remaining.`;
  }
  return `Zone ${zoneLabel}.`;
}

export function RunnerHud({
  store = runnerStore,
  forceVisible = false,
  onExit,
  onSwipe,
  className,
}: RunnerHudProps) {
  const snapshot = useSyncExternalStore(store.subscribe, store.getSnapshot, store.getSnapshot);
  const swipeStartRef = useRef<SwipeStart | null>(null);

  if (!snapshot.active && !forceVisible) {
    return null;
  }

  const handleSwipePointerDown = (e: ReactPointerEvent<HTMLDivElement>) => {
    if (swipeStartRef.current !== null) return;
    e.currentTarget.setPointerCapture?.(e.pointerId);
    swipeStartRef.current = {
      pointerId: e.pointerId,
      x: e.clientX,
      y: e.clientY,
      timeMs: e.timeStamp || Date.now(),
    };
  };

  const handleSwipePointerUp = (e: ReactPointerEvent<HTMLDivElement>) => {
    const start = swipeStartRef.current;
    if (!start || start.pointerId !== e.pointerId) return;
    swipeStartRef.current = null;

    const dx = e.clientX - start.x;
    const dy = e.clientY - start.y;
    const nowMs = e.timeStamp || Date.now();
    const elapsedMs = Math.max(1, nowMs - start.timeMs);

    const direction = store.dispatchSwipe(dx, dy, elapsedMs);
    if (direction) {
      onSwipe?.(direction);
    }
  };

  const handleSwipePointerCancel = (e: ReactPointerEvent<HTMLDivElement>) => {
    if (swipeStartRef.current?.pointerId === e.pointerId) {
      swipeStartRef.current = null;
    }
  };

  const triggerControl = (input: RunnerInput) => () => {
    store.triggerAction(input);
  };

  const handleExit = () => {
    store.stop();
    onExit?.();
  };

  const handleRestart = () => {
    store.restart();
  };

  const distanceRounded = Math.round(snapshot.distanceMeters);
  const speedFormatted = snapshot.speed.toFixed(1);
  const comboFormatted = `${snapshot.comboMultiplier.toFixed(1)}x`;
  const laneText = runnerLaneLabel(snapshot.lane);
  const rootClassName = className ? `runner-hud-root ${className}` : "runner-hud-root";
  const announcement = buildAnnouncement(
    snapshot.status,
    snapshot.currentZoneLabel,
    snapshot.lastEvent,
    snapshot.score,
    snapshot.shields,
  );

  return (
    <div className={rootClassName} role="region" aria-label="Spline Pathway Runner HUD">
      {/* Touch swipe capture surface (active while running) */}
      {snapshot.status !== "completed" && (
        <div
          className="runner-hud-swipe-surface"
          data-runner-surface="swipe"
          aria-hidden="true"
          onPointerDown={handleSwipePointerDown}
          onPointerUp={handleSwipePointerUp}
          onPointerCancel={handleSwipePointerCancel}
        />
      )}

      <p className="runner-hud-sr-only" aria-live="polite" role="status">
        {announcement}
      </p>

      {/* Top telemetry bar */}
      <div className="runner-hud-topbar">
        <div className="runner-hud-telemetry">
          <div className="runner-hud-badges">
            <span className="runner-hud-zone-badge" data-runner-zone={snapshot.currentZoneId}>
              <span className="runner-hud-status-dot" aria-hidden="true" />
              <span>{snapshot.currentZoneLabel}</span>
            </span>
            <span className="runner-hud-speed-badge" data-runner-speed={speedFormatted}>
              {speedFormatted} m/s
            </span>
            {snapshot.stumbleTimer > 0 && (
              <span className="runner-hud-stumble-badge">Shield Absorbed</span>
            )}
          </div>

          <div className="runner-hud-stats" aria-label="Runner live telemetry">
            <div className="runner-hud-stat">
              <span className="runner-hud-stat-label">Score</span>
              <span className="runner-hud-stat-value runner-hud-stat-value--accent" data-runner-stat="score">
                {snapshot.score}
              </span>
            </div>
            <div className="runner-hud-stat">
              <span className="runner-hud-stat-label">Distance</span>
              <span className="runner-hud-stat-value" data-runner-stat="distance">
                {distanceRounded} m
              </span>
            </div>
            <div className="runner-hud-stat">
              <span className="runner-hud-stat-label">XP Orbs</span>
              <span className="runner-hud-stat-value" data-runner-stat="orbs">
                {snapshot.orbsCollected}
              </span>
            </div>
            <div className="runner-hud-stat">
              <span className="runner-hud-stat-label">Combo</span>
              <span className="runner-hud-stat-value runner-hud-stat-value--warn" data-runner-stat="combo">
                {comboFormatted}
              </span>
            </div>
            <div className="runner-hud-stat">
              <span className="runner-hud-stat-label">Shields</span>
              <span className="runner-hud-stat-value" data-runner-stat="shields">
                {snapshot.shields}/{snapshot.maxShields}
              </span>
            </div>
            <div className="runner-hud-stat">
              <span className="runner-hud-stat-label">Lane</span>
              <span className="runner-hud-stat-value" data-runner-stat="lane">
                {laneText}
              </span>
            </div>
          </div>
        </div>

        <button
          type="button"
          className="runner-hud-exit-btn"
          data-runner-action="exit"
          onClick={handleExit}
        >
          <ControlGlyph kind="exit" />
          <span>Exit Runner</span>
        </button>
      </div>

      {/* Bottom accessible control bar (touch fallback + keyboard parity) */}
      {snapshot.status !== "completed" && (
        <div className="runner-hud-footer">
          <p className="runner-hud-hint">
            Swipe or use A/D, W/Space, S to switch lanes, jump, and slide
          </p>
          <div className="runner-hud-controls" role="group" aria-label="Runner controls">
            <button
              type="button"
              className="runner-hud-control-btn"
              data-runner-action="left"
              onClick={triggerControl({ laneDelta: -1 })}
            >
              <ControlGlyph kind="left" />
              <span>Left</span>
            </button>

            <button
              type="button"
              className="runner-hud-control-btn"
              data-runner-action="slide"
              onClick={triggerControl({ slide: true })}
            >
              <ControlGlyph kind="slide" />
              <span>Slide</span>
            </button>

            <button
              type="button"
              className="runner-hud-control-btn runner-hud-control-btn--primary"
              data-runner-action="jump"
              onClick={triggerControl({ jump: true })}
            >
              <ControlGlyph kind="jump" />
              <span>Jump</span>
            </button>

            <button
              type="button"
              className="runner-hud-control-btn"
              data-runner-action="right"
              onClick={triggerControl({ laneDelta: 1 })}
            >
              <ControlGlyph kind="right" />
              <span>Right</span>
            </button>
          </div>
        </div>
      )}

      {/* Run-complete summary dialog */}
      {snapshot.status === "completed" && snapshot.summary && (
        <div
          className="runner-hud-summary-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="runner-summary-heading"
          data-runner-summary="visible"
        >
          <div className="runner-hud-summary-card">
            <div className="runner-hud-summary-header">
              <h2 id="runner-summary-heading" className="runner-hud-summary-title">
                {snapshot.summary.completionReason === "finished"
                  ? "Skyway Run Complete"
                  : "Skyway Run Ended"}
              </h2>
              {snapshot.summary.isNewHighScore && (
                <span className="runner-hud-highscore-badge">New High Score</span>
              )}
            </div>

            <dl className="runner-hud-summary-grid">
              <div className="runner-hud-summary-item">
                <dt className="runner-hud-stat-label">Final Score</dt>
                <dd className="runner-hud-stat-value runner-hud-stat-value--accent">
                  {snapshot.summary.score}
                </dd>
              </div>
              <div className="runner-hud-summary-item">
                <dt className="runner-hud-stat-label">High Score</dt>
                <dd className="runner-hud-stat-value">{snapshot.summary.highScore}</dd>
              </div>
              <div className="runner-hud-summary-item">
                <dt className="runner-hud-stat-label">Distance</dt>
                <dd className="runner-hud-stat-value">
                  {Math.round(snapshot.summary.distanceMeters)} m
                </dd>
              </div>
              <div className="runner-hud-summary-item">
                <dt className="runner-hud-stat-label">XP Orbs</dt>
                <dd className="runner-hud-stat-value">{snapshot.summary.orbsCollected}</dd>
              </div>
              <div className="runner-hud-summary-item">
                <dt className="runner-hud-stat-label">Max Combo</dt>
                <dd className="runner-hud-stat-value">{snapshot.summary.maxCombo}</dd>
              </div>
              <div className="runner-hud-summary-item">
                <dt className="runner-hud-stat-label">Checkpoints</dt>
                <dd className="runner-hud-stat-value">
                  {snapshot.summary.checkpointsReached.length}/{RUNNER_ZONES.length}
                </dd>
              </div>
            </dl>

            <div className="runner-hud-summary-actions">
              <button
                type="button"
                className="runner-hud-primary-btn"
                data-runner-action="restart"
                onClick={handleRestart}
              >
                Run Again
              </button>
              <button
                type="button"
                className="runner-hud-exit-btn"
                data-runner-action="summary-exit"
                onClick={handleExit}
              >
                Exit Runner
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
