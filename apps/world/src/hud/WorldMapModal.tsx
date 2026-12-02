/**
 * Interactive Full World Fast-Travel Map Modal (SDT-UI-004; docs/plans/03-MOBILE-CONTROLS-AND-HUD.md).
 *
 * Toggled by pressing `M` (ignored while typing inside an input/textarea/select/contentEditable)
 * or by tapping the live Radar Minimap. Clicking any zone waypoint fires `onTeleport(waypoint)`
 * and closes cleanly; `Escape` or backdrop click also closes.
 */
import {
  useCallback,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent as ReactKeyboardEvent,
  type RefObject,
} from "react";
import { worldState } from "../world/worldState";
import {
  activateMapWaypoint,
  buildZoneWaypoints,
  computeCardinalHeading,
  computeHeadingArrowDegrees,
  computeNearestZone,
  computeWorldDistanceMeters,
  createWorldMapKeydownHandler,
  projectWorldToMap,
  WORLD_MAP_BOUNDS,
  WORLD_MAP_VIEWPORT,
  type MapBounds,
  type MapCallerMode,
  type WorldPoint2D,
  type ZoneWaypoint,
  type ZoneWaypointId,
} from "./map/model";
import "./world-map.css";

export interface WorldMapModalViewProps {
  readonly isOpen: boolean;
  readonly titleId: string;
  readonly playerPos: WorldPoint2D;
  readonly playerHeading: number;
  readonly waypoints: readonly ZoneWaypoint[];
  readonly bounds?: MapBounds;
  readonly callerMode: MapCallerMode;
  readonly highlightedZoneId: ZoneWaypointId | null;
  readonly onHighlightZone?: (id: ZoneWaypointId | null) => void;
  readonly onSelectWaypoint: (waypoint: ZoneWaypoint) => void;
  readonly onClose: () => void;
  readonly onDialogKeyDown?: (event: ReactKeyboardEvent<HTMLElement>) => void;
}

export interface WorldMapModalProps {
  /** Controlled open state. */
  readonly open?: boolean;
  /** Uncontrolled initial open state (default false). */
  readonly defaultOpen?: boolean;
  /** Called whenever the modal opens or closes. */
  readonly onOpenChange?: (open: boolean) => void;
  /** Called when the user clicks any zone waypoint to fast-travel. */
  readonly onTeleport?: (waypoint: ZoneWaypoint) => void;
  /** Optional explicit player pose (falls back to polling live `worldState.body`). */
  readonly playerPos?: WorldPoint2D;
  /** Optional explicit player heading in radians (falls back to live `worldState.body.heading`). */
  readonly playerHeading?: number;
  /** Access mode; visitor mode marks Privacy Vaults Airlock as Sealed. */
  readonly callerMode?: MapCallerMode;
  /** Owner passkey vault unlock flag (ignored in visitor mode). */
  readonly vaultUnlocked?: boolean;
  /** Optional custom waypoint list override. */
  readonly waypoints?: readonly ZoneWaypoint[];
  /** World coordinate bounds override. */
  readonly bounds?: MapBounds;
  /** Enable global `M` shortcut to toggle and `Escape` to close (default true). */
  readonly enableShortcut?: boolean;
  /** Optional focus target restored when the modal closes. */
  readonly returnFocusTo?: RefObject<HTMLElement | null>;
}

export function WorldMapModalView({
  isOpen,
  titleId,
  playerPos,
  playerHeading,
  waypoints,
  bounds = WORLD_MAP_BOUNDS,
  callerMode,
  highlightedZoneId,
  onHighlightZone,
  onSelectWaypoint,
  onClose,
  onDialogKeyDown,
}: WorldMapModalViewProps) {
  if (!isOpen) return null;

  const nearest = computeNearestZone(playerPos, waypoints);
  const headingDeg = computeHeadingArrowDegrees(playerHeading);
  const cardinal = computeCardinalHeading(playerHeading);
  const playerPt = projectWorldToMap(playerPos, bounds, WORLD_MAP_VIEWPORT);
  const nexusPt = projectWorldToMap({ x: 0, z: 0 }, bounds, WORLD_MAP_VIEWPORT);
  const vw = WORLD_MAP_VIEWPORT.width;
  const vh = WORLD_MAP_VIEWPORT.height;

  const isVaultUnlocked = waypoints.some((wp) => wp.id === "z6-privacy" && !wp.sealed);
  const modeLabel =
    callerMode === "owner" && isVaultUnlocked
      ? "Owner Mode · Vault Unlocked"
      : callerMode === "owner"
        ? "Owner Mode · Vault Sealed"
        : "Visitor Mode · Vault Sealed";

  const pxDisplay = Math.round(playerPos.x);
  const pzDisplay = Math.round(playerPos.z);

  return (
    <div
      className="wm-root wm-backdrop"
      data-testid="world-map-backdrop"
      onClick={(e) => {
        if (e.target === e.currentTarget) {
          onClose();
        }
      }}
    >
      <section
        className="wm-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        data-testid="world-map-modal"
        onKeyDown={onDialogKeyDown}
      >
        <header className="wm-header">
          <div className="wm-header-text">
            <div className="wm-title-row">
              <h2 id={titleId} className="wm-title">
                World Fast-Travel Map
              </h2>
              <span
                className={`wm-mode-badge${callerMode === "owner" && isVaultUnlocked ? " is-owner" : ""}`}
                data-testid="world-map-mode-badge"
              >
                {modeLabel}
              </span>
            </div>
            <p className="wm-subtitle" role="status" aria-live="polite" data-testid="world-map-status">
              Current zone: <strong>{nearest.waypoint.name}</strong> · Position ({pxDisplay}, {pzDisplay}) · Heading{" "}
              {cardinal} ({Math.round(headingDeg)}°)
            </p>
          </div>
          <button
            type="button"
            className="wm-close-btn"
            onClick={onClose}
            aria-label="Close World Fast-Travel Map"
            data-testid="world-map-close"
          >
            <span>Close</span>
            <span aria-hidden="true">✕</span>
          </button>
        </header>

        <div className="wm-body">
          <div className="wm-map-stage">
            <div className="wm-canvas-box">
              <svg
                className="wm-map-svg"
                viewBox={`0 0 ${vw} ${vh}`}
                role="img"
                aria-label={`Tactical map of ${waypoints.length} mounted 3D zones centered on Command Nexus with live player indicator at ${nearest.waypoint.name}`}
                data-testid="world-map-svg"
              >
                {/* Coordinate grid & concentric orbital guide rings */}
                <rect x={0} y={0} width={vw} height={vh} fill="#080d1a" />
                <line x1={nexusPt.x} y1={16} x2={nexusPt.x} y2={vh - 16} stroke="#1e293b" strokeWidth={1} />
                <line x1={16} y1={nexusPt.y} x2={vw - 16} y2={nexusPt.y} stroke="#1e293b" strokeWidth={1} />
                <circle
                  cx={nexusPt.x}
                  cy={nexusPt.y}
                  r={172}
                  fill="none"
                  stroke="#1e293b"
                  strokeWidth={1}
                  strokeDasharray="4 6"
                />
                <circle cx={nexusPt.x} cy={nexusPt.y} r={116} fill="none" stroke="#1e293b" strokeWidth={1} />
                <circle
                  cx={nexusPt.x}
                  cy={nexusPt.y}
                  r={54}
                  fill="rgba(103, 232, 249, 0.06)"
                  stroke="#25304a"
                  strokeWidth={1.2}
                />

                {/* Cardinal compass labels */}
                <text x={nexusPt.x} y={20} textAnchor="middle" fill="#cbd5e1" fontSize={12} fontWeight={700}>
                  N
                </text>
                <text x={nexusPt.x} y={vh - 10} textAnchor="middle" fill="#94a3b8" fontSize={12} fontWeight={700}>
                  S
                </text>
                <text x={vw - 14} y={nexusPt.y + 4} textAnchor="middle" fill="#94a3b8" fontSize={12} fontWeight={700}>
                  E
                </text>
                <text x={14} y={nexusPt.y + 4} textAnchor="middle" fill="#94a3b8" fontSize={12} fontWeight={700}>
                  W
                </text>

                {/* Transit spokes from Command Nexus to each outer zone */}
                {waypoints
                  .filter((wp) => wp.id !== "z1-nexus")
                  .map((wp) => {
                    const pt = projectWorldToMap(wp.anchor, bounds, WORLD_MAP_VIEWPORT);
                    const isHighlighted = highlightedZoneId === wp.id;
                    return (
                      <line
                        key={`spoke-${wp.id}`}
                        x1={nexusPt.x}
                        y1={nexusPt.y}
                        x2={pt.x}
                        y2={pt.y}
                        stroke={isHighlighted ? "#67e8f9" : wp.sealed ? "#fbbf24" : "#25304a"}
                        strokeWidth={isHighlighted ? 2 : 1.1}
                        strokeDasharray={wp.sealed ? "4 4" : "3 5"}
                      />
                    );
                  })}

                {/* Zone halos on SVG */}
                {waypoints.map((wp) => {
                  const pt = projectWorldToMap(wp.anchor, bounds, WORLD_MAP_VIEWPORT);
                  const isCurrent = wp.id === nearest.waypoint.id;
                  return (
                    <g key={`halo-${wp.id}`} data-svg-zone={wp.id}>
                      <circle
                        cx={pt.x}
                        cy={pt.y}
                        r={isCurrent ? 28 : 22}
                        fill="none"
                        stroke={wp.sealed ? "#fbbf24" : wp.accentColor}
                        strokeOpacity={isCurrent ? 0.65 : 0.35}
                        strokeWidth={isCurrent ? 2 : 1.2}
                        strokeDasharray={wp.sealed ? "4 3" : undefined}
                      />
                      <text
                        x={pt.x}
                        y={pt.y + 34}
                        textAnchor="middle"
                        fill={wp.sealed ? "#fbbf24" : "#cbd5e1"}
                        fontSize={11}
                        fontWeight={600}
                      >
                        {wp.sealed ? `${wp.shortName} (Sealed)` : wp.shortName}
                      </text>
                    </g>
                  );
                })}

                {/* Live player position + heading arrow */}
                <g
                  transform={`translate(${playerPt.x}, ${playerPt.y}) rotate(${headingDeg})`}
                  data-testid="world-map-player-marker"
                  data-heading-deg={headingDeg}
                >
                  <circle cx={0} cy={0} r={14} fill="rgba(94, 234, 212, 0.16)" stroke="#5eead4" strokeWidth={1.2} />
                  <polygon points="0,-16 8,7 0,2.5 -8,7" fill="#5eead4" stroke="#080d1a" strokeWidth={1.5} />
                  <circle cx={0} cy={0} r={3.5} fill="#f8fafc" />
                </g>
              </svg>

              {/* Accessible >= 44px fast-travel pin buttons positioned over each mounted zone */}
              <div className="wm-pin-layer">
                {waypoints.map((wp) => {
                  const pt = projectWorldToMap(wp.anchor, bounds, WORLD_MAP_VIEWPORT);
                  const leftPct = Number(((pt.x / vw) * 100).toFixed(2));
                  const topPct = Number(((pt.y / vh) * 100).toFixed(2));
                  const isCurrent = wp.id === nearest.waypoint.id;
                  const isHighlighted = highlightedZoneId === wp.id;
                  const statusSuffix = wp.sealed ? " — Sealed in visitor mode" : "";
                  return (
                    <button
                      key={`pin-${wp.id}`}
                      type="button"
                      className={`wm-pin-btn${isCurrent ? " is-current" : ""}${wp.sealed ? " is-sealed" : ""}${isHighlighted ? " is-highlighted" : ""}`}
                      style={{ left: `${leftPct}%`, top: `${topPct}%` }}
                      onClick={() => onSelectWaypoint(wp)}
                      onMouseEnter={() => onHighlightZone?.(wp.id)}
                      onMouseLeave={() => onHighlightZone?.(null)}
                      onFocus={() => onHighlightZone?.(wp.id)}
                      onBlur={() => onHighlightZone?.(null)}
                      aria-label={`${wp.code} ${wp.name} — Fast travel${statusSuffix}`}
                      data-testid={`map-pin-${wp.id}`}
                      data-sealed={wp.sealed ? "true" : "false"}
                    >
                      {wp.code}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="wm-legend" aria-label="Map legend">
              <span className="wm-legend-item">
                <span className="wm-swatch wm-swatch-player" aria-hidden="true" />
                <span>Sudeep ({cardinal})</span>
              </span>
              <span className="wm-legend-item">
                <span className="wm-swatch wm-swatch-open" aria-hidden="true" />
                <span>Public Zone</span>
              </span>
              <span className="wm-legend-item">
                <span className="wm-swatch wm-swatch-sealed" aria-hidden="true" />
                <span>Sealed Airlock</span>
              </span>
            </div>
          </div>

          <div className="wm-directory">
            <h3 className="wm-directory-heading">Mounted 3D Zones ({waypoints.length})</h3>
            <ul className="wm-zone-list" data-testid="world-map-zone-list">
              {waypoints.map((wp) => {
                const isCurrent = wp.id === nearest.waypoint.id;
                const isHighlighted = highlightedZoneId === wp.id;
                const distM = computeWorldDistanceMeters(playerPos, wp.anchor);
                const statusText = wp.sealed ? "Sealed" : isCurrent ? "Current" : wp.statusLabel;

                return (
                  <li key={wp.id}>
                    <button
                      type="button"
                      className={`wm-zone-card${isCurrent ? " is-current" : ""}${wp.sealed ? " is-sealed" : ""}${isHighlighted ? " is-highlighted" : ""}`}
                      onClick={() => onSelectWaypoint(wp)}
                      onMouseEnter={() => onHighlightZone?.(wp.id)}
                      onMouseLeave={() => onHighlightZone?.(null)}
                      onFocus={() => onHighlightZone?.(wp.id)}
                      onBlur={() => onHighlightZone?.(null)}
                      data-testid={`map-waypoint-${wp.id}`}
                      data-sealed={wp.sealed ? "true" : "false"}
                    >
                      <span className="wm-zone-card-main">
                        <span className="wm-zone-card-top">
                          <span className="wm-zone-code">{wp.code}</span>
                          <span className="wm-zone-name">{wp.name}</span>
                        </span>
                        <span className="wm-zone-desc">{wp.subtitle}</span>
                      </span>
                      <span className="wm-zone-card-right">
                        <span
                          className={`wm-zone-status${isCurrent && !wp.sealed ? " is-current" : ""}${wp.sealed ? " is-sealed" : ""}`}
                          data-testid={`map-status-${wp.id}`}
                        >
                          {statusText}
                        </span>
                        <span className="wm-zone-distance">
                          {wp.sector} · {distM}m
                        </span>
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
          </div>
        </div>

        <footer className="wm-footer">
          <span>Press M to toggle map · Press Esc to close · Click or tap any zone to fast-travel</span>
          <span className="wm-mono">Public Coordinates · Zero Vault Secrets</span>
        </footer>
      </section>
    </div>
  );
}

export function WorldMapModal({
  open: controlledOpen,
  defaultOpen = false,
  onOpenChange,
  onTeleport,
  playerPos: controlledPos,
  playerHeading: controlledHeading,
  callerMode = "visitor",
  vaultUnlocked = false,
  waypoints: customWaypoints,
  bounds = WORLD_MAP_BOUNDS,
  enableShortcut = true,
  returnFocusTo,
}: WorldMapModalProps) {
  const uid = useId();
  const [uncontrolledOpen, setUncontrolledOpen] = useState(defaultOpen);
  const [highlightedZoneId, setHighlightedZoneId] = useState<ZoneWaypointId | null>(null);
  const [livePose, setLivePose] = useState<{ x: number; z: number; heading: number }>(() => ({
    x: worldState.body.x,
    z: worldState.body.z,
    heading: worldState.body.heading,
  }));

  const isOpen = controlledOpen ?? uncontrolledOpen;
  const isOpenRef = useRef(isOpen);
  isOpenRef.current = isOpen;

  const setOpen = useCallback(
    (next: boolean) => {
      if (controlledOpen === undefined) {
        setUncontrolledOpen(next);
      }
      onOpenChange?.(next);
    },
    [controlledOpen, onOpenChange],
  );

  const handleClose = useCallback(() => {
    setOpen(false);
    returnFocusTo?.current?.focus();
  }, [setOpen, returnFocusTo]);

  // Global M shortcut to toggle and Escape to close (ignores text inputs/textareas).
  useEffect(() => {
    if (!enableShortcut) return;
    const handler = createWorldMapKeydownHandler({
      getIsOpen: () => isOpenRef.current,
      setOpen,
      onEscapeClose: () => {
        returnFocusTo?.current?.focus();
      },
    });
    const onWindowKeyDown = (event: globalThis.KeyboardEvent) => {
      handler({
        key: event.key,
        ctrlKey: event.ctrlKey,
        metaKey: event.metaKey,
        altKey: event.altKey,
        repeat: event.repeat,
        target: event.target as unknown as {
          tagName?: string;
          isContentEditable?: boolean;
          contentEditable?: string;
        } | null,
        preventDefault: () => event.preventDefault(),
      });
    };
    window.addEventListener("keydown", onWindowKeyDown);
    return () => window.removeEventListener("keydown", onWindowKeyDown);
  }, [enableShortcut, setOpen, returnFocusTo]);

  // Poll live worldState.body while open when explicit pose props are not provided.
  useEffect(() => {
    if (!isOpen) return;
    if (controlledPos !== undefined && controlledHeading !== undefined) return;
    const sync = () => {
      const b = worldState.body;
      setLivePose((prev) => {
        if (
          Math.abs(prev.x - b.x) < 0.05 &&
          Math.abs(prev.z - b.z) < 0.05 &&
          Math.abs(prev.heading - b.heading) < 0.02
        ) {
          return prev;
        }
        return { x: b.x, z: b.z, heading: b.heading };
      });
    };
    sync();
    const id = window.setInterval(sync, 120);
    return () => window.clearInterval(id);
  }, [isOpen, controlledPos, controlledHeading]);

  const waypoints = useMemo(
    () => customWaypoints ?? buildZoneWaypoints({ callerMode, vaultUnlocked }),
    [customWaypoints, callerMode, vaultUnlocked],
  );

  const handleSelectWaypoint = useCallback(
    (waypoint: ZoneWaypoint) => {
      activateMapWaypoint(waypoint, { onTeleport, setOpen });
    },
    [onTeleport, setOpen],
  );

  const handleDialogKeyDown = useCallback(
    (event: ReactKeyboardEvent<HTMLElement>) => {
      if (event.key === "Escape") {
        event.preventDefault();
        handleClose();
        return;
      }
      // Prevent WASD movement keys from bleeding through to the 3D scene while modal is open.
      if (event.key !== "m" && event.key !== "M") {
        event.stopPropagation();
      }
    },
    [handleClose],
  );

  const activePos = controlledPos ?? { x: livePose.x, z: livePose.z };
  const activeHeading = controlledHeading ?? livePose.heading;

  return (
    <WorldMapModalView
      isOpen={isOpen}
      titleId={`${uid}-world-map-title`}
      playerPos={activePos}
      playerHeading={activeHeading}
      waypoints={waypoints}
      bounds={bounds}
      callerMode={callerMode}
      highlightedZoneId={highlightedZoneId}
      onHighlightZone={setHighlightedZoneId}
      onSelectWaypoint={handleSelectWaypoint}
      onClose={handleClose}
      onDialogKeyDown={handleDialogKeyDown}
    />
  );
}
