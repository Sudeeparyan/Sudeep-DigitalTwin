/**
 * Pure TypeScript domain model for the live Radar Minimap & World Fast-Travel Map (SDT-UI-004).
 *
 * Strictly zero Three.js, React, or DOM imports (AGENTS.md R13).
 * Grounded directly in the canonical anchors of all 8 mounted 3D zones (AGENTS.md R19)
 * and fail-closed visitor privacy isolation with esbuild-safe leak checks (AGENTS.md R16/R21).
 */
import { CORE, PLAZA_RADIUS, SPAWN, WORLD_BOUND } from "../../domain/layout";
import { LITE_LAB_STAGING_PAD } from "../../world/zones/archipelago/model";
import { CHRONO_ANCHOR } from "../../world/zones/chrono/model";
import { FUTURE_HORIZON_ANCHOR, SKILL_FORGE_ANCHOR } from "../../world/zones/forge/model";
import { ODYSSEY_ANCHOR } from "../../world/zones/odyssey/model";
import { OFFICE_ANCHOR } from "../../world/zones/office/model";
import { VAULT_ANCHOR, VAULT_PLATFORM_RADIUS } from "../../world/zones/vault/model";

export type MapCallerMode = "visitor" | "owner";

export type ZoneWaypointId =
  | "z1-nexus"
  | "z2-odyssey"
  | "z3-archipelago"
  | "z4-forge"
  | "z5-horizon"
  | "z6-chrono-mirror"
  | "z6-privacy"
  | "z7-agent-office";

export type ZoneCode = "Z1" | "Z2" | "Z3" | "Z4" | "Z5" | "Z6A" | "Z6B" | "Z7";

export type CardinalDirection = "N" | "NE" | "E" | "SE" | "S" | "SW" | "W" | "NW";

export interface WorldPoint2D {
  readonly x: number;
  readonly z: number;
}

export interface WorldPoint3D extends WorldPoint2D {
  readonly y: number;
}

export interface MapBounds {
  readonly minX: number;
  readonly maxX: number;
  readonly minZ: number;
  readonly maxZ: number;
}

export interface MapViewportSize {
  readonly width: number;
  readonly height: number;
  readonly padding?: number;
}

export interface ProjectedMapPoint {
  readonly x: number;
  readonly y: number;
  readonly normX: number;
  readonly normY: number;
  readonly clamped: boolean;
}

export interface ZoneWaypoint {
  readonly id: ZoneWaypointId;
  readonly code: ZoneCode;
  readonly name: string;
  readonly shortName: string;
  readonly subtitle: string;
  readonly sector: string;
  readonly anchor: WorldPoint3D;
  readonly teleportPosition: WorldPoint3D;
  readonly teleportHeading: number;
  readonly accentColor: string;
  readonly radius: number;
  readonly access: "public" | "owner-only";
  readonly sealed: boolean;
  readonly statusLabel: string;
}

export interface NearestZoneResult {
  readonly waypoint: ZoneWaypoint;
  readonly distance: number;
  readonly withinRadius: boolean;
}

export interface ZoneWaypointOptions {
  readonly callerMode?: MapCallerMode;
  readonly vaultUnlocked?: boolean;
}

export interface MapPrivacyAudit {
  readonly clean: boolean;
  readonly violations: readonly string[];
}

export interface EditableTargetLike {
  readonly tagName?: string | null;
  readonly isContentEditable?: boolean | null;
  readonly contentEditable?: string | null;
  readonly getAttribute?: ((name: string) => string | null) | undefined;
}

export interface MapShortcutEventLike {
  readonly key: string;
  readonly ctrlKey?: boolean;
  readonly metaKey?: boolean;
  readonly altKey?: boolean;
  readonly repeat?: boolean;
  readonly target?: EditableTargetLike | null;
  readonly preventDefault?: () => void;
}

export type MapShortcutAction = "toggle" | "close" | "none";

export interface TeleportableBody {
  x: number;
  y: number;
  z: number;
  vy: number;
  heading: number;
  speed: number;
}

/**
 * Default North-up world coordinate bounds covering all 8 mounted 3D zones
 * with Command Nexus (0, 0) centered and generous visual margin.
 */
export const WORLD_MAP_BOUNDS: Readonly<MapBounds> = Object.freeze({
  minX: -64,
  maxX: 64,
  minZ: -64,
  maxZ: 64,
});

/** Outer world radius imported from layout.ts for reference ring rendering. */
export const MAP_WORLD_BOUND_RADIUS = WORLD_BOUND;

/** Default SVG viewBox dimensions for compact minimap radar and full fast-travel map. */
export const MINIMAP_VIEWPORT: Readonly<MapViewportSize> = Object.freeze({
  width: 120,
  height: 120,
  padding: 14,
});

export const WORLD_MAP_VIEWPORT: Readonly<MapViewportSize> = Object.freeze({
  width: 480,
  height: 480,
  padding: 48,
});

const CARDINALS: readonly CardinalDirection[] = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"];

function round2(value: number): number {
  const r = Math.round(value * 100) / 100;
  return r === 0 ? 0 : r;
}

function round3(value: number): number {
  const r = Math.round(value * 1000) / 1000;
  return r === 0 ? 0 : r;
}

function clamp(value: number, min: number, max: number): number {
  if (!Number.isFinite(value)) return min;
  if (value < min) return min;
  if (value > max) return max;
  return value;
}

// ---------------------------------------------------------------------------
// Public-only privacy guard (AGENTS.md R16/R21 — esbuild-safe array joins)
// ---------------------------------------------------------------------------

const FORBIDDEN_MAP_TOKENS: readonly string[] = [
  ["private", "vault"].join("_"),
  ["private", "inputs"].join("_"),
  ["example", "code"].join("_"),
  ["00", "inbox"].join("-"),
  ["", "daily", ""].join("/"),
  ["", "people", ""].join("/"),
  ["", "desks"].join("_") + "/",
  ["", "backup"].join("_") + "/",
  ["SDT", "CANARY"].join("-"),
];

const EMAIL_RE =
  /(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]{1,64}@(?:[A-Za-z0-9-]{1,63}\.)+[A-Za-z]{2,24}(?![A-Za-z0-9-])/;
const PHONE_RE =
  /(?<![\w+/=.-])(?:\+[1-9]\d{0,2}[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?![\d-])/;
const LOCAL_PATH_RE = new RegExp(
  "(?<![A-Za-z0-9])[A-Za-z]:(?:\\\\|/)(?:" +
    ["Users", "Documents and Settings", "Desktop", "Documents", "Downloads"].join("|") +
    ")(?:\\\\|/)",
  "i",
);

const REDACT_EMAIL_RE = new RegExp(EMAIL_RE.source, "g");
const REDACT_PHONE_RE = new RegExp(PHONE_RE.source, "g");
const REDACT_LOCAL_PATH_RE = new RegExp(LOCAL_PATH_RE.source + "[^\\s\"'<>]*", "gi");

/** Returns true if text contains any private vault path, canary, local path, email, or phone pattern. */
export function containsMapPrivateLeak(text: string): boolean {
  if (!text) return false;
  const lower = text.toLowerCase();
  for (const token of FORBIDDEN_MAP_TOKENS) {
    if (lower.includes(token.toLowerCase())) return true;
  }
  if (LOCAL_PATH_RE.test(text)) return true;
  if (EMAIL_RE.test(text)) return true;
  if (PHONE_RE.test(text)) return true;
  return false;
}

/** Redacts any accidental private path, canary, email, or phone token from map strings. */
export function redactMapSensitiveText(text: string): string {
  let cleaned = text;
  for (const token of FORBIDDEN_MAP_TOKENS) {
    const escaped = token.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    cleaned = cleaned.replace(new RegExp(escaped, "gi"), "[redacted]");
  }
  cleaned = cleaned
    .replace(REDACT_LOCAL_PATH_RE, "[redacted]")
    .replace(REDACT_EMAIL_RE, "[redacted]")
    .replace(REDACT_PHONE_RE, "[redacted]");
  return cleaned;
}

/** Audits an entire waypoint catalog for R16/R21 zero-leak compliance. */
export function auditWorldMapWaypoints(waypoints: readonly ZoneWaypoint[]): MapPrivacyAudit {
  const violations: string[] = [];
  for (const wp of waypoints) {
    const serialized = JSON.stringify(wp);
    if (containsMapPrivateLeak(serialized)) {
      violations.push(`waypoint:${wp.id} contains forbidden private token or PII`);
    }
  }
  return {
    clean: violations.length === 0,
    violations,
  };
}

// ---------------------------------------------------------------------------
// Canonical 8-Zone Waypoint Catalog (1:1 with mounted 3D zones in World.tsx)
// ---------------------------------------------------------------------------

/**
 * Builds the canonical 8-zone fast-travel waypoint catalog matching every mounted 3D zone.
 * Fail-closed: Privacy Vaults Airlock is ALWAYS marked `sealed: true` in visitor mode
 * (and remains sealed in owner mode until `vaultUnlocked` is explicitly true).
 */
export function buildZoneWaypoints(options: ZoneWaypointOptions = {}): readonly ZoneWaypoint[] {
  const callerMode: MapCallerMode = options.callerMode === "owner" ? "owner" : "visitor";
  const isVaultOpen = callerMode === "owner" && options.vaultUnlocked === true;

  return Object.freeze<ZoneWaypoint[]>([
    {
      id: "z1-nexus",
      code: "Z1",
      name: "Command Nexus",
      shortName: "Nexus",
      subtitle: "Central hub plaza, KPI pillars, Jarvis core & hero robot stations",
      sector: "Center",
      anchor: { x: CORE.x, y: 0, z: CORE.z },
      teleportPosition: { x: SPAWN.x, y: 0, z: SPAWN.z },
      teleportHeading: round3(SPAWN.heading),
      accentColor: "#67e8f9",
      radius: PLAZA_RADIUS,
      access: "public",
      sealed: false,
      statusLabel: "Open",
    },
    {
      id: "z2-odyssey",
      code: "Z2",
      name: "Career Odyssey",
      shortName: "Odyssey",
      subtitle: "5-era timeline skyway: Sri Chaitanya, Amrita, Soliton, NCI & FDE Labs",
      sector: "South-West",
      anchor: { x: ODYSSEY_ANCHOR.x, y: ODYSSEY_ANCHOR.y, z: ODYSSEY_ANCHOR.z },
      teleportPosition: { x: ODYSSEY_ANCHOR.x, y: 0.6, z: ODYSSEY_ANCHOR.z },
      teleportHeading: round3(-Math.PI / 4),
      accentColor: "#fbbf24",
      radius: 14,
      access: "public",
      sealed: false,
      statusLabel: "Open",
    },
    {
      id: "z3-archipelago",
      code: "Z3",
      name: "Repo Archipelago / Lite Lab",
      shortName: "Archipelago",
      subtitle: "Orbital GitHub rings, 12 flagship portals & walkable Lite Lab pad",
      sector: "North-East",
      anchor: {
        x: LITE_LAB_STAGING_PAD.x,
        y: LITE_LAB_STAGING_PAD.y,
        z: LITE_LAB_STAGING_PAD.z,
      },
      teleportPosition: {
        x: LITE_LAB_STAGING_PAD.x,
        y: LITE_LAB_STAGING_PAD.height,
        z: LITE_LAB_STAGING_PAD.z,
      },
      teleportHeading: round3((3 * Math.PI) / 4),
      accentColor: "#60a5fa",
      radius: LITE_LAB_STAGING_PAD.radius + 4,
      access: "public",
      sealed: false,
      statusLabel: "Open",
    },
    {
      id: "z4-forge",
      code: "Z4",
      name: "Skill Forge",
      shortName: "Skill Forge",
      subtitle: "Deterministic XP skill monolith constellation & orbital mastery rings",
      sector: "East",
      anchor: {
        x: SKILL_FORGE_ANCHOR[0],
        y: SKILL_FORGE_ANCHOR[1],
        z: SKILL_FORGE_ANCHOR[2],
      },
      teleportPosition: {
        x: SKILL_FORGE_ANCHOR[0] - 5,
        y: SKILL_FORGE_ANCHOR[1],
        z: SKILL_FORGE_ANCHOR[2],
      },
      teleportHeading: round3(Math.PI / 2),
      accentColor: "#34d399",
      radius: 13,
      access: "public",
      sealed: false,
      statusLabel: "Open",
    },
    {
      id: "z5-horizon",
      code: "Z5",
      name: "Future Horizon",
      shortName: "Horizon",
      subtitle: "Public 6-month, 1-year & 3-year North-Star architecture beacons",
      sector: "North",
      anchor: {
        x: FUTURE_HORIZON_ANCHOR[0],
        y: FUTURE_HORIZON_ANCHOR[1],
        z: FUTURE_HORIZON_ANCHOR[2],
      },
      teleportPosition: {
        x: FUTURE_HORIZON_ANCHOR[0],
        y: FUTURE_HORIZON_ANCHOR[1],
        z: FUTURE_HORIZON_ANCHOR[2] + 5,
      },
      teleportHeading: round3(Math.PI),
      accentColor: "#5eead4",
      radius: 13,
      access: "public",
      sealed: false,
      statusLabel: "Open",
    },
    {
      id: "z6-chrono-mirror",
      code: "Z6A",
      name: "Chrono Mirror Chamber",
      shortName: "Chrono Mirror",
      subtitle: "3-branch scenario simulator & public Pre-Mortem Mistake Shield sandbox",
      sector: "North-West",
      anchor: {
        x: CHRONO_ANCHOR[0],
        y: CHRONO_ANCHOR[1],
        z: CHRONO_ANCHOR[2],
      },
      teleportPosition: {
        x: CHRONO_ANCHOR[0] + 4,
        y: CHRONO_ANCHOR[1],
        z: CHRONO_ANCHOR[2] + 4,
      },
      teleportHeading: round3((-3 * Math.PI) / 4),
      accentColor: "#67e8f9",
      radius: 11,
      access: "public",
      sealed: false,
      statusLabel: "Open",
    },
    {
      id: "z6-privacy",
      code: "Z6B",
      name: "Privacy Vaults Airlock",
      shortName: "Vault Airlock",
      subtitle: isVaultOpen
        ? "Owner passkey session active at Sentinel Biometric Airlock"
        : "Sealed in visitor mode — exterior Sentinel Biometric Airlock view only",
      sector: "West",
      anchor: {
        x: VAULT_ANCHOR[0],
        y: VAULT_ANCHOR[1],
        z: VAULT_ANCHOR[2],
      },
      // Lands 6m east of the airlock anchor, safely outside the 3.2m sealed collision barrier.
      teleportPosition: {
        x: VAULT_ANCHOR[0] + 6,
        y: VAULT_ANCHOR[1],
        z: VAULT_ANCHOR[2],
      },
      teleportHeading: round3(-Math.PI / 2),
      accentColor: isVaultOpen ? "#34d399" : "#fbbf24",
      radius: VAULT_PLATFORM_RADIUS + 4,
      access: "owner-only",
      sealed: !isVaultOpen,
      statusLabel: isVaultOpen ? "Unlocked" : "Sealed",
    },
    {
      id: "z7-agent-office",
      code: "Z7",
      name: "Agent Office",
      shortName: "Agent Office",
      subtitle: "Builder Deck, Operator Floor, Approval Desk & live robot workstations",
      sector: "South-East",
      anchor: {
        x: OFFICE_ANCHOR[0],
        y: OFFICE_ANCHOR[1],
        z: OFFICE_ANCHOR[2],
      },
      teleportPosition: {
        x: OFFICE_ANCHOR[0],
        y: OFFICE_ANCHOR[1],
        z: OFFICE_ANCHOR[2] - 8,
      },
      teleportHeading: 0,
      accentColor: "#f87171",
      radius: 14,
      access: "public",
      sealed: false,
      statusLabel: "Open",
    },
  ]);
}

/** Default public visitor-mode canonical waypoint catalog (Privacy Vaults marked Sealed). */
export const CANONICAL_ZONE_WAYPOINTS: readonly ZoneWaypoint[] = buildZoneWaypoints({
  callerMode: "visitor",
  vaultUnlocked: false,
});

// ---------------------------------------------------------------------------
// Pure Coordinate Projection, Nearest-Zone Lookup & Heading Arrow Math (R13)
// ---------------------------------------------------------------------------

/**
 * Projects a 3D world `(x, z)` coordinate onto a North-up 2D map viewport (`-Z` = up, `+X` = right).
 * Out-of-bounds world points clamp safely inside the padded viewport with `clamped: true`.
 */
export function projectWorldToMap(
  worldPos: WorldPoint2D,
  bounds: MapBounds = WORLD_MAP_BOUNDS,
  viewportSize: MapViewportSize = WORLD_MAP_VIEWPORT,
): ProjectedMapPoint {
  const safeX = Number.isFinite(worldPos.x) ? worldPos.x : 0;
  const safeZ = Number.isFinite(worldPos.z) ? worldPos.z : 0;

  const spanX = Math.max(1e-6, bounds.maxX - bounds.minX);
  const spanZ = Math.max(1e-6, bounds.maxZ - bounds.minZ);

  const rawNormX = (safeX - bounds.minX) / spanX;
  const rawNormY = (safeZ - bounds.minZ) / spanZ;
  const clamped = rawNormX < 0 || rawNormX > 1 || rawNormY < 0 || rawNormY > 1;

  const normX = clamp(rawNormX, 0, 1);
  const normY = clamp(rawNormY, 0, 1);

  const width = Math.max(1, Number.isFinite(viewportSize.width) ? viewportSize.width : 120);
  const height = Math.max(1, Number.isFinite(viewportSize.height) ? viewportSize.height : 120);
  const maxPad = Math.max(0, Math.min(width, height) / 2 - 1);
  const pad = clamp(viewportSize.padding ?? 0, 0, maxPad);

  const usableW = Math.max(1, width - pad * 2);
  const usableH = Math.max(1, height - pad * 2);

  return {
    x: round2(pad + normX * usableW),
    y: round2(pad + normY * usableH),
    normX: round3(normX),
    normY: round3(normY),
    clamped,
  };
}

/**
 * Finds the nearest canonical mounted zone to `worldPos` in horizontal `(x, z)` world coordinates.
 */
export function computeNearestZone(
  worldPos: WorldPoint2D,
  waypoints: readonly ZoneWaypoint[] = CANONICAL_ZONE_WAYPOINTS,
): NearestZoneResult {
  const list = waypoints.length > 0 ? waypoints : CANONICAL_ZONE_WAYPOINTS;
  const px = Number.isFinite(worldPos.x) ? worldPos.x : 0;
  const pz = Number.isFinite(worldPos.z) ? worldPos.z : 0;

  let best = list[0];
  let bestDist = Math.hypot(px - best.anchor.x, pz - best.anchor.z);

  for (let i = 1; i < list.length; i += 1) {
    const candidate = list[i];
    const dist = Math.hypot(px - candidate.anchor.x, pz - candidate.anchor.z);
    if (dist < bestDist) {
      best = candidate;
      bestDist = dist;
    }
  }

  return {
    waypoint: best,
    distance: round2(bestDist),
    withinRadius: bestDist <= best.radius,
  };
}

/**
 * Converts `physics.ts` body heading (radians where `0` faces `+Z` South and `Math.PI` faces `-Z` North)
 * into clockwise SVG degrees (`0°` = North/Up, `90°` = East/Right, `180°` = South/Down, `270°` = West/Left).
 */
export function computeHeadingArrowDegrees(headingRad: number): number {
  if (!Number.isFinite(headingRad)) return 0;
  const raw = 180 - (headingRad * 180) / Math.PI;
  const normalized = ((raw % 360) + 360) % 360;
  const rounded = round2(normalized);
  return rounded >= 360 ? 0 : rounded;
}

/** Maps a `physics.ts` heading in radians to an 8-point compass direction (`N`..`NW`). */
export function computeCardinalHeading(headingRad: number): CardinalDirection {
  const deg = computeHeadingArrowDegrees(headingRad);
  const idx = Math.round(deg / 45) % 8;
  return CARDINALS[idx];
}

/** Computes horizontal distance in metres between two world points. */
export function computeWorldDistanceMeters(a: WorldPoint2D, b: WorldPoint2D): number {
  const ax = Number.isFinite(a.x) ? a.x : 0;
  const az = Number.isFinite(a.z) ? a.z : 0;
  const bx = Number.isFinite(b.x) ? b.x : 0;
  const bz = Number.isFinite(b.z) ? b.z : 0;
  return Math.round(Math.hypot(ax - bx, az - bz));
}

/** Applies a waypoint fast-travel target cleanly to a `worldState.body`-compatible pose. */
export function applyWaypointTeleport(body: TeleportableBody, waypoint: ZoneWaypoint): void {
  body.x = waypoint.teleportPosition.x;
  body.y = waypoint.teleportPosition.y;
  body.z = waypoint.teleportPosition.z;
  body.vy = 0;
  body.speed = 0;
  body.heading = waypoint.teleportHeading;
}

// ---------------------------------------------------------------------------
// Pure Keyboard Shortcut & Interaction Logic (R13)
// ---------------------------------------------------------------------------

const EDITABLE_TAGS = new Set(["INPUT", "TEXTAREA", "SELECT"]);

/** Returns true when a keyboard event originates from a text input, textarea, select, or contentEditable element. */
export function isEditableKeyboardTarget(target: EditableTargetLike | null | undefined): boolean {
  if (!target) return false;
  const tag = typeof target.tagName === "string" ? target.tagName.toUpperCase() : "";
  if (EDITABLE_TAGS.has(tag)) return true;
  if (target.isContentEditable === true) return true;
  const ce =
    typeof target.contentEditable === "string"
      ? target.contentEditable
      : (target.getAttribute?.("contenteditable") ?? null);
  if (ce !== null && ce.toLowerCase() !== "false" && ce.toLowerCase() !== "inherit") {
    return true;
  }
  return false;
}

/**
 * Resolves global keyboard shortcuts for the World Map modal:
 * - `M` / `m` (without modifiers and outside editable inputs) -> `"toggle"`
 * - `Escape` (when modal is open) -> `"close"`
 * - Everything else -> `"none"`
 */
export function resolveWorldMapShortcut(
  event: MapShortcutEventLike,
  isOpen: boolean,
): MapShortcutAction {
  if (event.key === "Escape" && isOpen) {
    return "close";
  }
  if (
    (event.key === "m" || event.key === "M") &&
    !event.ctrlKey &&
    !event.metaKey &&
    !event.altKey &&
    !event.repeat &&
    !isEditableKeyboardTarget(event.target)
  ) {
    return "toggle";
  }
  return "none";
}

/**
 * Pure keydown dispatcher factory used by `WorldMapModal` and unit tests alike.
 * Returns the action executed (`"toggle" | "close" | "none"`).
 */
export function createWorldMapKeydownHandler(deps: {
  readonly getIsOpen: () => boolean;
  readonly setOpen: (next: boolean) => void;
  readonly onEscapeClose?: () => void;
}): (event: MapShortcutEventLike) => MapShortcutAction {
  return (event: MapShortcutEventLike): MapShortcutAction => {
    const isOpen = deps.getIsOpen();
    const action = resolveWorldMapShortcut(event, isOpen);
    if (action === "toggle") {
      event.preventDefault?.();
      deps.setOpen(!isOpen);
    } else if (action === "close") {
      event.preventDefault?.();
      deps.setOpen(false);
      deps.onEscapeClose?.();
    }
    return action;
  };
}

/**
 * Shared waypoint click/activation handler: invokes `onTeleport(waypoint)` and closes the modal cleanly.
 */
export function activateMapWaypoint(
  waypoint: ZoneWaypoint,
  deps: {
    readonly onTeleport?: (waypoint: ZoneWaypoint) => void;
    readonly setOpen: (next: boolean) => void;
  },
): void {
  deps.onTeleport?.(waypoint);
  deps.setOpen(false);
}
