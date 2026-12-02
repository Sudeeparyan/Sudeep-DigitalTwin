/**
 * Compact Live Radar Minimap HUD button (SDT-UI-004; docs/plans/03-MOBILE-CONTROLS-AND-HUD.md).
 *
 * Displays all 8 mounted 3D zones projected onto a North-up SVG radar, live player position dot,
 * directional heading arrow, and current zone pill. Tapping opens WorldMapModal.
 */
import { useEffect, useMemo, useState } from "react";
import { worldState } from "../world/worldState";
import {
  buildZoneWaypoints,
  computeCardinalHeading,
  computeHeadingArrowDegrees,
  computeNearestZone,
  MINIMAP_VIEWPORT,
  projectWorldToMap,
  WORLD_MAP_BOUNDS,
  type MapBounds,
  type MapCallerMode,
  type WorldPoint2D,
  type ZoneWaypoint,
} from "./map/model";
import "./world-map.css";

export interface MinimapViewProps {
  readonly playerPos: WorldPoint2D;
  readonly playerHeading: number;
  readonly waypoints: readonly ZoneWaypoint[];
  readonly bounds?: MapBounds;
  readonly mapOpen?: boolean;
  readonly onOpenMap?: () => void;
  readonly className?: string;
}

export interface MinimapProps {
  /** Optional explicit player pose (falls back to polling live `worldState.body`). */
  readonly playerPos?: WorldPoint2D;
  /** Optional explicit player heading in radians (falls back to live `worldState.body.heading`). */
  readonly playerHeading?: number;
  /** Whether the full WorldMapModal is currently open. */
  readonly mapOpen?: boolean;
  /** Called when the user clicks or taps the minimap button to open WorldMapModal. */
  readonly onOpenMap?: () => void;
  /** Access mode; visitor mode marks Privacy Vaults Airlock as Sealed. */
  readonly callerMode?: MapCallerMode;
  /** Owner vault unlock state (ignored in visitor mode). */
  readonly vaultUnlocked?: boolean;
  /** Optional custom waypoint list override. */
  readonly waypoints?: readonly ZoneWaypoint[];
  /** World map projection bounds override. */
  readonly bounds?: MapBounds;
  /** Polling interval in ms when reading live `worldState.body` (default 100ms). */
  readonly pollIntervalMs?: number;
  /** Optional extra CSS class on the outer shell. */
  readonly className?: string;
}

export function MinimapView({
  playerPos,
  playerHeading,
  waypoints,
  bounds = WORLD_MAP_BOUNDS,
  mapOpen = false,
  onOpenMap,
  className,
}: MinimapViewProps) {
  const nearest = computeNearestZone(playerPos, waypoints);
  const headingDeg = computeHeadingArrowDegrees(playerHeading);
  const cardinal = computeCardinalHeading(playerHeading);
  const playerPt = projectWorldToMap(playerPos, bounds, MINIMAP_VIEWPORT);
  const center = MINIMAP_VIEWPORT.width / 2;

  // WCAG 2.5.3: aria-label includes the exact visible text (`{zoneName} World Map`).
  const visibleZoneName = nearest.waypoint.name;
  const ariaLabel = `${visibleZoneName} World Map — Facing ${cardinal}, press M or tap to open fast-travel map`;

  return (
    <div className={`wm-root wm-minimap-shell${className ? ` ${className}` : ""}`}>
      <button
        type="button"
        className="wm-minimap-btn"
        onClick={() => onOpenMap?.()}
        aria-label={ariaLabel}
        aria-expanded={mapOpen}
        aria-haspopup="dialog"
        data-testid="minimap-button"
        data-current-zone={nearest.waypoint.id}
      >
        <span className="wm-minimap-radar-wrap" aria-hidden="true">
          <svg
            className="wm-minimap-svg"
            viewBox={`0 0 ${MINIMAP_VIEWPORT.width} ${MINIMAP_VIEWPORT.height}`}
            focusable="false"
            aria-hidden="true"
            data-testid="minimap-radar-svg"
          >
            {/* Radar ground & concentric distance rings */}
            <circle cx={center} cy={center} r={58} fill="#080d1a" />
            <circle cx={center} cy={center} r={42} fill="none" stroke="#1e293b" strokeWidth={1} />
            <circle cx={center} cy={center} r={24} fill="none" stroke="#1e293b" strokeWidth={1} />
            <circle
              cx={center}
              cy={center}
              r={13}
              fill="rgba(103, 232, 249, 0.08)"
              stroke="#25304a"
              strokeWidth={1}
            />
            <line x1={center} y1={8} x2={center} y2={112} stroke="#1e293b" strokeWidth={0.75} />
            <line x1={8} y1={center} x2={112} y2={center} stroke="#1e293b" strokeWidth={0.75} />

            {/* North cardinal cue */}
            <text
              x={center}
              y={11}
              textAnchor="middle"
              fill="#94a3b8"
              fontSize={8}
              fontWeight={700}
            >
              N
            </text>

            {/* All mounted 3D zone markers */}
            {waypoints.map((wp) => {
              const pt = projectWorldToMap(wp.anchor, bounds, MINIMAP_VIEWPORT);
              const isCurrent = wp.id === nearest.waypoint.id;
              return (
                <g key={wp.id} data-minimap-zone={wp.id}>
                  {wp.sealed ? (
                    <circle
                      cx={pt.x}
                      cy={pt.y}
                      r={4.2}
                      fill="#0b1120"
                      stroke="#fbbf24"
                      strokeWidth={1.4}
                      strokeDasharray="2 1.5"
                    />
                  ) : (
                    <circle
                      cx={pt.x}
                      cy={pt.y}
                      r={isCurrent ? 4.2 : 3.2}
                      fill={wp.accentColor}
                      stroke={isCurrent ? "#f8fafc" : "#080d1a"}
                      strokeWidth={isCurrent ? 1.4 : 0.8}
                    />
                  )}
                </g>
              );
            })}

            {/* Live player dot + directional heading arrow */}
            <g
              transform={`translate(${playerPt.x}, ${playerPt.y}) rotate(${headingDeg})`}
              data-testid="minimap-player-marker"
              data-heading-deg={headingDeg}
            >
              <polygon points="0,-9 4.5,3.5 0,1.2 -4.5,3.5" fill="#5eead4" stroke="#080d1a" strokeWidth={0.9} />
              <circle cx={0} cy={0} r={2.3} fill="#f8fafc" />
            </g>
          </svg>
        </span>

        <span className="wm-minimap-pill">
          <span className="wm-minimap-zone" data-testid="minimap-zone-name">
            {visibleZoneName}
          </span>
          <span className="wm-minimap-meta">
            <span>World Map</span>
            <kbd className="wm-keycap" aria-hidden="true">
              M
            </kbd>
          </span>
        </span>
      </button>
    </div>
  );
}

export function Minimap({
  playerPos: controlledPos,
  playerHeading: controlledHeading,
  mapOpen = false,
  onOpenMap,
  callerMode = "visitor",
  vaultUnlocked = false,
  waypoints: customWaypoints,
  bounds = WORLD_MAP_BOUNDS,
  pollIntervalMs = 100,
  className,
}: MinimapProps) {
  const [livePose, setLivePose] = useState<{ x: number; z: number; heading: number }>(() => ({
    x: worldState.body.x,
    z: worldState.body.z,
    heading: worldState.body.heading,
  }));

  useEffect(() => {
    if (controlledPos !== undefined && controlledHeading !== undefined) return;
    const ms = Math.max(50, pollIntervalMs);
    const id = window.setInterval(() => {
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
    }, ms);
    return () => window.clearInterval(id);
  }, [controlledPos, controlledHeading, pollIntervalMs]);

  const waypoints = useMemo(
    () => customWaypoints ?? buildZoneWaypoints({ callerMode, vaultUnlocked }),
    [customWaypoints, callerMode, vaultUnlocked],
  );

  const activePos = controlledPos ?? { x: livePose.x, z: livePose.z };
  const activeHeading = controlledHeading ?? livePose.heading;

  return (
    <MinimapView
      playerPos={activePos}
      playerHeading={activeHeading}
      waypoints={waypoints}
      bounds={bounds}
      mapOpen={mapOpen}
      onOpenMap={onOpenMap}
      className={className}
    />
  );
}
