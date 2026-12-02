// Pure TypeScript domain model for Zone 7 — Agent Office Floor (SDT-WLD-007, F-05, F-32).
// Zero Three.js or React imports (AGENTS.md R13).
// Enforces R14 (<= 6 instanced/merged draw calls), R15 (non-human Robot Factory crew only),
// R16/R21 (fail-closed public telemetry sanitization — zero private leaks), and R20 contracts.
import type { AgentHub } from "../../../../../../packages/world-data/generated/ts/agent-hub";
import type { AgentTelemetry } from "../../../../../../packages/world-data/generated/ts/agent-telemetry";
import {
  catalog as defaultHubCatalog,
  wallTiles,
  type Skill,
  type WallTile,
} from "../../../hub/data";
import {
  computeSlotInstanceColor,
  resolveRobotRecipe,
  type AgentStatus as FactoryAgentStatus,
  type ResolvedRobotRecipe,
} from "../../agents/factory";
import {
  containsSensitiveData,
  normalizeTelemetryState,
  normalizeVisibilityMode,
  type RawTelemetryEvent,
  type TelemetryState,
  type VisibilityMode,
  type VisibilityModeInput,
} from "../../agents/telemetry";

export type Vec3 = readonly [number, number, number];

export const OFFICE_ZONE_ID = "Z7" as const;
export const OFFICE_ZONE_SLUG = "z7-agent-office" as const;
export const OFFICE_ZONE_NAME = "Agent Office" as const;

/** South-East world anchor aligned with Command Nexus Z7 portal trajectory. */
export const OFFICE_ANCHOR: Vec3 = [36, 0, 32] as const;

/** Strict per-zone draw-call ceiling (AGENTS.md R14) and world ceiling (< 90). */
export const OFFICE_MAX_DRAW_CALLS = 6 as const;
export const OFFICE_WORLD_DRAW_CALL_CEILING = 90 as const;

/** Two-tier office elevation constants (meters). */
export const OPERATOR_FLOOR_ELEVATION = 0 as const;
export const BUILDER_DECK_ELEVATION = 2.8 as const;

/** Local gateway anchor on the NW Command Nexus approach edge for inter-zone work packets. */
export const OFFICE_NEXUS_GATEWAY_LOCAL: Vec3 = [0, 1.35, -8.8] as const;

/** Local Approval Desk coordinates (front-center on Operator Floor). */
export const APPROVAL_DESK_LOCAL: Vec3 = [0, 0, -5.4] as const;
export const APPROVAL_BEACON_LOCAL: Vec3 = [0, 2.15, -5.4] as const;

/** 3D Skill Wall framing constants (mounted above the Builder Deck back gallery). */
export const SKILL_WALL_DEFAULT_ROWS = 6 as const;
export const SKILL_WALL_FRAME = {
  centerX: 0,
  baseY: 3.6,
  z: 8.35,
  maxWidth: 15.8,
  maxHeight: 3.6,
} as const;

/** Safe generic states allowed in public / visitor telemetry mode (AGENTS.md R16). */
export const OFFICE_PUBLIC_STATES = [
  "idle",
  "active",
  "review",
  "queued",
  "healthy",
] as const;
export type OfficePublicState = (typeof OFFICE_PUBLIC_STATES)[number];

export const OFFICE_STATE_COLORS: Readonly<Record<OfficePublicState, string>> = {
  active: "#22d3ee",
  review: "#f59e0b",
  healthy: "#10b981",
  idle: "#a78bfa",
  queued: "#fb923c",
};

export const OFFICE_PUBLIC_STATE_LABELS: Readonly<Record<OfficePublicState, string>> = {
  idle: "Idle",
  active: "Active",
  review: "In Review",
  queued: "Queued",
  healthy: "Healthy",
};

export type OfficeTier = "builder-deck" | "operator-floor";

export const BUILDER_DESK_IDS = ["claude", "gemini", "sonnet", "librarian"] as const;
export type BuilderDeskId = (typeof BUILDER_DESK_IDS)[number];

export const OPERATOR_DESK_IDS = [
  "sentinel",
  "pulse",
  "scout",
  "curator",
  "scribe",
  "steward",
] as const;
export type OperatorDeskId = (typeof OPERATOR_DESK_IDS)[number];

export const OFFICE_DESK_IDS = [...BUILDER_DESK_IDS, ...OPERATOR_DESK_IDS] as const;
export type OfficeDeskId = (typeof OFFICE_DESK_IDS)[number];

export interface OfficeDeskBlueprint {
  readonly id: OfficeDeskId;
  readonly tier: OfficeTier;
  readonly workforce: "builders" | "operators";
  readonly displayName: string;
  readonly robotLabel: string;
  readonly factoryAgentId: string;
  readonly roleSummary: string;
  readonly aliases: readonly string[];
  readonly positionLocal: Vec3;
  readonly yaw: number;
  readonly footprintRadius: number;
  readonly defaultState: OfficePublicState;
}

/**
 * Two-tier workstation blueprint:
 * - Builder Deck (elevated mezzanine, y = 2.8m): Claude/Opus, Gemini, Sonnet, Librarian
 * - Operator Floor (ground tier, y = 0m): Sentinel, Pulse, Scout, Curator, Scribe, Steward
 */
export const OFFICE_DESK_BLUEPRINTS: readonly OfficeDeskBlueprint[] = [
  // --- Builder Deck (4 desks at y = 2.8m overlooking Operator Floor) ---
  {
    id: "claude",
    tier: "builder-deck",
    workforce: "builders",
    displayName: "Claude / Opus",
    robotLabel: "Opus-01",
    factoryAgentId: "opus-01",
    roleSummary: "Lead Architect, 3D Engine & Merges",
    aliases: ["claude", "opus", "opus-01"],
    positionLocal: [-5.4, BUILDER_DECK_ELEVATION, 6.2],
    yaw: Math.PI,
    footprintRadius: 1.05,
    defaultState: "active",
  },
  {
    id: "gemini",
    tier: "builder-deck",
    workforce: "builders",
    displayName: "Gemini",
    robotLabel: "Gemini-Scout",
    factoryAgentId: "gemini-scout",
    roleSummary: "Research, 3D Assets & Eval Datasets",
    aliases: ["gemini", "gemini-scout"],
    positionLocal: [-1.8, BUILDER_DECK_ELEVATION, 6.2],
    yaw: Math.PI,
    footprintRadius: 1.05,
    defaultState: "active",
  },
  {
    id: "sonnet",
    tier: "builder-deck",
    workforce: "builders",
    displayName: "Sonnet",
    robotLabel: "Sonnet-Unit",
    factoryAgentId: "sonnet-unit",
    roleSummary: "Parallel QA, HUD Panels & Validators",
    aliases: ["sonnet", "sonnet-unit", "sonnet1", "sonnet2", "sonnet3"],
    positionLocal: [1.8, BUILDER_DECK_ELEVATION, 6.2],
    yaw: Math.PI,
    footprintRadius: 1.05,
    defaultState: "review",
  },
  {
    id: "librarian",
    tier: "builder-deck",
    workforce: "builders",
    displayName: "Librarian",
    robotLabel: "Librarian-L5",
    factoryAgentId: "librarian-l5",
    roleSummary: "Knowledge Graph, Indexing & Memory Hygiene",
    aliases: ["librarian", "librarian-l5"],
    positionLocal: [5.4, BUILDER_DECK_ELEVATION, 6.2],
    yaw: Math.PI,
    footprintRadius: 1.05,
    defaultState: "healthy",
  },
  // --- Operator Floor (6 desks at y = 0m flanking the central approval aisle) ---
  {
    id: "sentinel",
    tier: "operator-floor",
    workforce: "operators",
    displayName: "Sentinel",
    robotLabel: "Sentinel",
    factoryAgentId: "sentinel",
    roleSummary: "Privacy Gate & Security Watch",
    aliases: ["sentinel"],
    positionLocal: [-5.2, OPERATOR_FLOOR_ELEVATION, -2.6],
    yaw: 0.65,
    footprintRadius: 1.0,
    defaultState: "healthy",
  },
  {
    id: "pulse",
    tier: "operator-floor",
    workforce: "operators",
    displayName: "Pulse",
    robotLabel: "Pulse",
    factoryAgentId: "pulse",
    roleSummary: "System Telemetry & Repo Pulse Monitor",
    aliases: ["pulse", "repo-gardener"],
    positionLocal: [-5.8, OPERATOR_FLOOR_ELEVATION, 0.2],
    yaw: Math.PI / 2,
    footprintRadius: 1.0,
    defaultState: "active",
  },
  {
    id: "scout",
    tier: "operator-floor",
    workforce: "operators",
    displayName: "Scout",
    robotLabel: "Scout",
    factoryAgentId: "scout",
    roleSummary: "Research Radar & Opportunity Discovery",
    aliases: ["scout", "career-scout", "radar-owl", "reel-scout"],
    positionLocal: [-5.2, OPERATOR_FLOOR_ELEVATION, 2.8],
    yaw: 2.45,
    footprintRadius: 1.0,
    defaultState: "queued",
  },
  {
    id: "curator",
    tier: "operator-floor",
    workforce: "operators",
    displayName: "Curator",
    robotLabel: "Curator",
    factoryAgentId: "curator",
    roleSummary: "Knowledge & Skill Pack Curation",
    aliases: ["curator", "founder-board"],
    positionLocal: [5.2, OPERATOR_FLOOR_ELEVATION, -2.6],
    yaw: -0.65,
    footprintRadius: 1.0,
    defaultState: "healthy",
  },
  {
    id: "scribe",
    tier: "operator-floor",
    workforce: "operators",
    displayName: "Scribe",
    robotLabel: "Scribe",
    factoryAgentId: "scribe",
    roleSummary: "Devlog, Showcase & Brief Synthesis",
    aliases: ["scribe", "studio-cam"],
    positionLocal: [5.8, OPERATOR_FLOOR_ELEVATION, 0.2],
    yaw: -Math.PI / 2,
    footprintRadius: 1.0,
    defaultState: "review",
  },
  {
    id: "steward",
    tier: "operator-floor",
    workforce: "operators",
    displayName: "Steward",
    robotLabel: "Steward",
    factoryAgentId: "steward",
    roleSummary: "Budget Guardrails & Harness Stewardship",
    aliases: ["steward", "jarvis-prime", "chrono"],
    positionLocal: [5.2, OPERATOR_FLOOR_ELEVATION, 2.8],
    yaw: -2.45,
    footprintRadius: 1.0,
    defaultState: "idle",
  },
] as const;

const DESK_ALIAS_MAP: ReadonlyMap<string, OfficeDeskId> = (() => {
  const map = new Map<string, OfficeDeskId>();
  for (const bp of OFFICE_DESK_BLUEPRINTS) {
    map.set(bp.id, bp.id);
    map.set(bp.factoryAgentId, bp.id);
    for (const alias of bp.aliases) {
      map.set(alias.toLowerCase(), bp.id);
    }
  }
  return map;
})();

const SKILL_PACK_COLORS: Readonly<Record<string, string>> = {
  "agent-hub": "#38bdf8",
  "blender-3d": "#f59e0b",
  "engineering-core": "#22d3ee",
  "gamedev-threejs": "#a78bfa",
  operators: "#fb7185",
  secondbrain: "#eab308",
  "security-and-qa": "#ef4444",
  "ui-quality": "#34d399",
  video: "#f472b6",
  "youtube-showcase": "#fb923c",
};

const FALLBACK_PACK_PALETTE = [
  "#22d3ee",
  "#34d399",
  "#f59e0b",
  "#a78bfa",
  "#fb7185",
  "#38bdf8",
] as const;

export interface BoardTaskFixture {
  readonly id: string;
  readonly agent: string;
  readonly status: string;
  readonly title?: string | null;
  readonly intention?: string | null;
  readonly targetAgent?: string | null;
  readonly awaitingApproval?: boolean;
  readonly notes?: string | null;
  readonly filePath?: string | null;
  readonly email?: string | null;
  readonly [extra: string]: unknown;
}

export interface ApprovalItemFixture {
  readonly id: string;
  readonly agent: string;
  readonly kind: string;
  readonly title?: string | null;
  readonly summary?: string | null;
  readonly priority?: "normal" | "high" | "urgent";
  readonly filePath?: string | null;
  readonly email?: string | null;
  readonly [extra: string]: unknown;
}

export interface OfficeIntentionCard {
  readonly deskId: OfficeDeskId;
  readonly publicState: OfficePublicState;
  readonly headline: string;
  readonly detail: string;
  readonly taskId: string | null;
  readonly taskTitle: string | null;
  readonly redacted: boolean;
  readonly accentColor: string;
  readonly positionLocal: Vec3;
  readonly positionWorld: Vec3;
}

export interface OfficeDeskModel {
  readonly index: number;
  readonly id: OfficeDeskId;
  readonly tier: OfficeTier;
  readonly workforce: "builders" | "operators";
  readonly displayName: string;
  readonly robotLabel: string;
  readonly roleSummary: string;
  /** AGENTS.md R15 invariants: every workstation hosts a stylized non-human robot. */
  readonly r15RoboticOnly: true;
  readonly isHuman: false;
  readonly robotRecipe: ResolvedRobotRecipe;
  readonly robotColorHex: string;
  readonly state: OfficePublicState;
  readonly statusColorHex: string;
  readonly harnessVersion: number | null;
  readonly fuelRatio: number;
  readonly positionLocal: Vec3;
  readonly positionWorld: Vec3;
  readonly robotPositionLocal: Vec3;
  readonly robotPositionWorld: Vec3;
  readonly monitorPositionLocal: Vec3;
  readonly monitorPositionWorld: Vec3;
  readonly yaw: number;
  readonly footprintRadius: number;
  readonly intentionCard: OfficeIntentionCard;
  readonly skillCount: number;
}

export type ApprovalDeskStatus = "clear" | "pending" | "urgent";
export type SafeApprovalCategory =
  | "publish"
  | "send"
  | "tool"
  | "persona"
  | "harness"
  | "deploy"
  | "review";

export interface SanitizedApprovalItem {
  readonly id: string;
  readonly deskId: OfficeDeskId | null;
  readonly category: SafeApprovalCategory;
  readonly priority: "normal" | "high" | "urgent";
  readonly title: string | null;
  readonly summary: string | null;
  readonly redacted: boolean;
}

export interface ApprovalDeskModel {
  readonly id: "approval-desk";
  readonly label: "Approval Desk";
  readonly positionLocal: Vec3;
  readonly positionWorld: Vec3;
  readonly beaconPositionLocal: Vec3;
  readonly beaconPositionWorld: Vec3;
  readonly yaw: number;
  readonly footprintRadius: number;
  readonly pendingCount: number;
  readonly hasPending: boolean;
  readonly status: ApprovalDeskStatus;
  readonly beaconColorHex: string;
  readonly pulseHz: number;
  readonly ownerApprovalRequired: boolean;
  readonly ownerIndicatorLabel: string;
  readonly items: readonly SanitizedApprovalItem[];
}

export interface OfficeSkillWallTile {
  readonly index: number;
  readonly skill: string;
  readonly pack: string;
  readonly col: number;
  readonly row: number;
  readonly robots: readonly string[];
  readonly deskIds: readonly OfficeDeskId[];
  readonly colorHex: string;
  readonly positionLocal: Vec3;
  readonly positionWorld: Vec3;
  readonly size: readonly [number, number];
}

export interface OfficeSkillWallModel {
  readonly rows: number;
  readonly totalColumns: number;
  readonly packCount: number;
  readonly tiles: readonly OfficeSkillWallTile[];
  readonly frameCenterLocal: Vec3;
  readonly frameWidth: number;
  readonly frameHeight: number;
}

export type WorkPacketKind = "handoff" | "approval" | "nexus-sync" | "telemetry";

export interface OfficeWorkPacket {
  readonly id: string;
  readonly index: number;
  readonly kind: WorkPacketKind;
  readonly sourceId: OfficeDeskId | "approval-desk" | "command-nexus";
  readonly targetId: OfficeDeskId | "approval-desk" | "command-nexus";
  readonly label: string;
  readonly taskId: string | null;
  readonly colorHex: string;
  readonly speed: number;
  readonly phaseOffset: number;
  readonly controlPointsLocal: readonly [Vec3, Vec3, Vec3, Vec3];
  readonly boundsLocal: Readonly<{ min: Vec3; max: Vec3 }>;
}

export interface EvaluatedWorkPacketPose {
  readonly progress: number;
  readonly positionLocal: Vec3;
  readonly positionWorld: Vec3;
  readonly tangent: Vec3;
  readonly scale: number;
}

export interface OfficeDrawCallItem {
  readonly id: string;
  readonly kind: "merged-static-mesh" | "instanced-mesh";
  readonly instanceCount: number;
  readonly drawCalls: 1;
  readonly description: string;
}

export interface OfficeDrawCallBudgetReport {
  readonly ok: boolean;
  readonly totalDrawCalls: number;
  readonly maxDrawCalls: number;
  readonly worldBudgetCeiling: number;
  readonly withinWorldBudget: boolean;
  readonly instancedDrawCalls: number;
  readonly staticMergedDrawCalls: number;
  readonly totalInstances: number;
  readonly items: readonly OfficeDrawCallItem[];
  readonly violations: readonly string[];
}

export interface OfficeLayoutValidationResult {
  readonly ok: boolean;
  readonly violations: readonly string[];
}

export interface OfficePrivacyAuditResult {
  readonly clean: boolean;
  readonly violations: readonly string[];
}

export interface OfficeBuildInput {
  readonly visibilityMode?: VisibilityModeInput;
  readonly anchor?: Vec3;
  readonly telemetry?: AgentTelemetry | readonly RawTelemetryEvent[] | null;
  readonly boardTasks?: readonly BoardTaskFixture[] | null;
  readonly approvalItems?: readonly ApprovalItemFixture[] | null;
  readonly catalog?: AgentHub | null;
  readonly skills?: readonly Skill[] | null;
  readonly skillWallRows?: number;
}

export interface AgentOfficeModel {
  readonly zoneId: typeof OFFICE_ZONE_ID;
  readonly zoneSlug: typeof OFFICE_ZONE_SLUG;
  readonly zoneName: typeof OFFICE_ZONE_NAME;
  readonly anchor: Vec3;
  readonly visibilityMode: VisibilityMode;
  readonly builderDesks: readonly OfficeDeskModel[];
  readonly operatorDesks: readonly OfficeDeskModel[];
  readonly desks: readonly OfficeDeskModel[];
  readonly approvalDesk: ApprovalDeskModel;
  readonly skillWall: OfficeSkillWallModel;
  readonly packets: readonly OfficeWorkPacket[];
  readonly drawCallBudget: OfficeDrawCallBudgetReport;
}

// ---------------------------------------------------------------------------
// Privacy & Sanitization Helpers (AGENTS.md R16/R21 — esbuild-safe array joins)
// ---------------------------------------------------------------------------

const FORBIDDEN_PUBLIC_FIELD_NAMES = new Set([
  "email",
  "emails",
  "phone",
  "phonenumber",
  "mobile",
  "filepath",
  "paths",
  "prompt",
  "promptsnippet",
  "notes",
  "note",
  "secret",
  "secrets",
  "apikey",
  "token",
  "vaulttoken",
  "password",
  "credential",
  "credentials",
]);

function joinParts(parts: readonly string[], sep = ""): string {
  return parts.join(sep);
}

const EXTRA_SENSITIVE_PATTERNS: readonly RegExp[] = [
  new RegExp(joinParts(["private", "vault"], "_"), "i"),
  new RegExp(joinParts(["private", "inputs"], "_"), "i"),
  new RegExp(joinParts(["example", "code"], "_"), "i"),
  new RegExp(joinParts(["00", "inbox"], "-"), "i"),
  new RegExp(joinParts(["[\\\\/]", "daily", "[\\\\/]"]), "i"),
  new RegExp(joinParts(["[\\\\/]", "people", "[\\\\/]"]), "i"),
  new RegExp(joinParts(["\\b", "xox", "[abeoprs]-[A-Za-z0-9-]{10,}"]), ""),
  new RegExp(joinParts(["\\b", "hf", "_[A-Za-z0-9]{20,}"]), ""),
  /(?<![\w+/=.-])(?:\+[1-9]\d{0,2}[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?![\d-])/,
];

function isSensitiveText(value: string): boolean {
  return (
    containsSensitiveData(value) ||
    EXTRA_SENSITIVE_PATTERNS.some((pattern) => pattern.test(value))
  );
}

function round3(v: number): number {
  const r = Math.round(v * 1000) / 1000;
  return r === 0 ? 0 : r;
}

function addVec3(a: Vec3, b: Vec3): Vec3 {
  return [round3(a[0] + b[0]), round3(a[1] + b[1]), round3(a[2] + b[2])];
}

function hashString(input: string): number {
  let h = 2166136261;
  for (let i = 0; i < input.length; i += 1) {
    h ^= input.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}

function colorForPack(pack: string): string {
  if (pack in SKILL_PACK_COLORS) {
    return SKILL_PACK_COLORS[pack];
  }
  return FALLBACK_PACK_PALETTE[hashString(pack) % FALLBACK_PACK_PALETTE.length];
}

/** Resolve any raw agent / robot identifier or hub alias onto one of the 10 Office desks. */
export function resolveOfficeDeskId(rawAgentId: string | null | undefined): OfficeDeskId | null {
  if (!rawAgentId) return null;
  const cleaned = rawAgentId.trim().toLowerCase();
  return DESK_ALIAS_MAP.get(cleaned) ?? null;
}

/**
 * Map any raw telemetry or board status string into one of the 5 safe generic public states:
 * `idle`, `active`, `review`, `queued`, `healthy`.
 */
export function mapToOfficePublicState(rawState: string | null | undefined): OfficePublicState {
  if (!rawState) return "idle";
  const key = rawState.trim().toLowerCase();
  if (key === "active" || key === "working" || key === "in_progress" || key === "running") {
    return "active";
  }
  if (key === "review" || key === "reviewing" || key === "in_review") {
    return "review";
  }
  if (key === "queued" || key === "todo" || key === "ready" || key === "paused" || key === "blocked" || key === "waiting" || key === "pending") {
    return "queued";
  }
  if (key === "healthy" || key === "done" || key === "completed" || key === "merged" || key === "passed" || key === "ok") {
    return "healthy";
  }
  if (key === "idle" || key === "standby") {
    return "idle";
  }
  const normalized: TelemetryState = normalizeTelemetryState(key);
  if (normalized === "working") return "active";
  if (normalized === "review" || normalized === "reviewing") return "review";
  if (normalized === "done") return "healthy";
  if (normalized === "paused" || normalized === "blocked" || normalized === "error") {
    return "queued";
  }
  return "idle";
}

function toFactoryAgentStatus(state: OfficePublicState): FactoryAgentStatus {
  switch (state) {
    case "active":
      return "working";
    case "review":
      return "reviewing";
    case "healthy":
      return "done";
    case "queued":
      return "paused";
    case "idle":
    default:
      return "idle";
  }
}

function sanitizeOwnerString(value: string | null | undefined, maxLen = 140): string | null {
  if (typeof value !== "string") return null;
  const trimmed = value.trim().replace(/\s+/g, " ");
  if (!trimmed) return null;
  return trimmed.slice(0, maxLen);
}

function normalizeApprovalCategory(kind: string | null | undefined): SafeApprovalCategory {
  const key = (kind ?? "").trim().toLowerCase();
  if (key === "publish" || key === "send" || key === "tool" || key === "persona" || key === "harness" || key === "deploy") {
    return key;
  }
  return "review";
}

function normalizeApprovalPriority(priority: string | null | undefined): "normal" | "high" | "urgent" {
  const key = (priority ?? "").trim().toLowerCase();
  if (key === "urgent") return "urgent";
  if (key === "high") return "high";
  return "normal";
}

function extractTelemetryEvents(
  telemetry: AgentTelemetry | readonly RawTelemetryEvent[] | null | undefined,
): readonly RawTelemetryEvent[] {
  if (!telemetry) return [];
  if (Array.isArray(telemetry)) {
    return telemetry;
  }
  if (typeof telemetry === "object" && "agents" in telemetry && Array.isArray(telemetry.agents)) {
    return telemetry.agents as readonly RawTelemetryEvent[];
  }
  return [];
}

// ---------------------------------------------------------------------------
// 3D Skill Wall Projection (driven directly by wallTiles() from apps/world/src/hub/data.ts)
// ---------------------------------------------------------------------------

export function buildOfficeSkillWall(
  skills: readonly Skill[],
  anchor: Vec3 = OFFICE_ANCHOR,
  rows: number = SKILL_WALL_DEFAULT_ROWS,
): OfficeSkillWallModel {
  const safeRows = Math.max(1, Math.min(12, Math.floor(rows) || SKILL_WALL_DEFAULT_ROWS));
  const rawTiles: WallTile[] = wallTiles(skills, safeRows);

  const maxCol = rawTiles.reduce((max, tile) => Math.max(max, tile.col), -1);
  const totalColumns = maxCol + 1;
  const packSet = new Set(rawTiles.map((tile) => tile.pack));

  const pitchX =
    totalColumns > 0
      ? Math.min(0.56, SKILL_WALL_FRAME.maxWidth / totalColumns)
      : 0.56;
  const pitchY = Math.min(0.56, SKILL_WALL_FRAME.maxHeight / safeRows);
  const tileW = round3(Math.max(0.22, pitchX * 0.82));
  const tileH = round3(Math.max(0.22, pitchY * 0.82));

  const usedWidth = totalColumns > 0 ? (totalColumns - 1) * pitchX : 0;
  const startX = SKILL_WALL_FRAME.centerX - usedWidth / 2;

  const tiles: OfficeSkillWallTile[] = rawTiles.map((tile, index) => {
    const x = round3(startX + tile.col * pitchX);
    // Row 0 sits at the top of the gallery wall for natural top-to-bottom reading.
    const y = round3(SKILL_WALL_FRAME.baseY + (safeRows - 1 - tile.row) * pitchY + tileH * 0.5);
    const z = SKILL_WALL_FRAME.z;
    const positionLocal: Vec3 = [x, y, z];

    const mappedDesks = new Set<OfficeDeskId>();
    for (const robotId of tile.robots) {
      const deskId = resolveOfficeDeskId(robotId);
      if (deskId) mappedDesks.add(deskId);
    }

    return {
      index,
      skill: tile.skill,
      pack: tile.pack,
      col: tile.col,
      row: tile.row,
      robots: [...tile.robots],
      deskIds: [...mappedDesks],
      colorHex: colorForPack(tile.pack),
      positionLocal,
      positionWorld: addVec3(anchor, positionLocal),
      size: [tileW, tileH],
    };
  });

  const frameWidth = round3(Math.max(6.0, Math.min(16.6, totalColumns * pitchX + 0.8)));
  const frameHeight = round3(safeRows * pitchY + 0.7);

  return {
    rows: safeRows,
    totalColumns,
    packCount: packSet.size,
    tiles,
    frameCenterLocal: [
      SKILL_WALL_FRAME.centerX,
      round3(SKILL_WALL_FRAME.baseY + (safeRows * pitchY) / 2),
      round3(SKILL_WALL_FRAME.z + 0.14),
    ],
    frameWidth,
    frameHeight,
  };
}

// ---------------------------------------------------------------------------
// Cubic Bezier Spline Builder & Deterministic Work Packet Evaluator
// ---------------------------------------------------------------------------

function buildArcControlPoints(start: Vec3, end: Vec3, arcLift: number): readonly [Vec3, Vec3, Vec3, Vec3] {
  const dx = end[0] - start[0];
  const dy = end[1] - start[1];
  const dz = end[2] - start[2];
  const peakY = Math.max(start[1], end[1]) + arcLift;

  const p0: Vec3 = [round3(start[0]), round3(start[1]), round3(start[2])];
  const p1: Vec3 = [round3(start[0] + dx * 0.33), round3(peakY + dy * 0.08), round3(start[2] + dz * 0.33)];
  const p2: Vec3 = [round3(start[0] + dx * 0.67), round3(peakY - dy * 0.08), round3(start[2] + dz * 0.67)];
  const p3: Vec3 = [round3(end[0]), round3(end[1]), round3(end[2])];
  return [p0, p1, p2, p3];
}

function computeControlBounds(points: readonly [Vec3, Vec3, Vec3, Vec3]): Readonly<{ min: Vec3; max: Vec3 }> {
  let minX = Number.POSITIVE_INFINITY;
  let minY = Number.POSITIVE_INFINITY;
  let minZ = Number.POSITIVE_INFINITY;
  let maxX = Number.NEGATIVE_INFINITY;
  let maxY = Number.NEGATIVE_INFINITY;
  let maxZ = Number.NEGATIVE_INFINITY;

  for (const [x, y, z] of points) {
    if (x < minX) minX = x;
    if (y < minY) minY = y;
    if (z < minZ) minZ = z;
    if (x > maxX) maxX = x;
    if (y > maxY) maxY = y;
    if (z > maxZ) maxZ = z;
  }

  return {
    min: [round3(minX), round3(minY), round3(minZ)],
    max: [round3(maxX), round3(maxY), round3(maxZ)],
  };
}

/**
 * Pure deterministic cubic Bezier evaluator for a gliding work packet (AGENTS.md R13).
 * Because a cubic Bezier curve lies inside the convex hull of its control points,
 * `positionLocal` is mathematically guaranteed to remain inside `packet.boundsLocal`.
 */
export function evaluateWorkPacketPosition(
  packet: OfficeWorkPacket,
  simTime: number,
  anchor: Vec3 = OFFICE_ANCHOR,
): EvaluatedWorkPacketPose {
  const safeTime = Number.isFinite(simTime) ? simTime : 0;
  const rawPhase = safeTime * packet.speed + packet.phaseOffset;
  const u = ((rawPhase % 1) + 1) % 1;
  const omt = 1 - u;

  const [p0, p1, p2, p3] = packet.controlPointsLocal;
  const b0 = omt * omt * omt;
  const b1 = 3 * omt * omt * u;
  const b2 = 3 * omt * u * u;
  const b3 = u * u * u;

  const x = b0 * p0[0] + b1 * p1[0] + b2 * p2[0] + b3 * p3[0];
  const y = b0 * p0[1] + b1 * p1[1] + b2 * p2[1] + b3 * p3[1];
  const z = b0 * p0[2] + b1 * p1[2] + b2 * p2[2] + b3 * p3[2];

  // Derivative B'(u) for orientation tangent.
  const d0 = 3 * omt * omt;
  const d1 = 6 * omt * u;
  const d2 = 3 * u * u;
  const tx = d0 * (p1[0] - p0[0]) + d1 * (p2[0] - p1[0]) + d2 * (p3[0] - p2[0]);
  const ty = d0 * (p1[1] - p0[1]) + d1 * (p2[1] - p1[1]) + d2 * (p3[1] - p2[1]);
  const tz = d0 * (p1[2] - p0[2]) + d1 * (p2[2] - p1[2]) + d2 * (p3[2] - p2[2]);
  const mag = Math.hypot(tx, ty, tz) || 1;

  const positionLocal: Vec3 = [round3(x), round3(y), round3(z)];
  const pulse = 0.88 + 0.24 * Math.sin(u * Math.PI);

  return {
    progress: round3(u),
    positionLocal,
    positionWorld: addVec3(anchor, positionLocal),
    tangent: [round3(tx / mag), round3(ty / mag), round3(tz / mag)],
    scale: round3(pulse),
  };
}

// ---------------------------------------------------------------------------
// Draw-Call Budget Estimator (AGENTS.md R14 — strictly <= 6 draw calls)
// ---------------------------------------------------------------------------

export interface OfficeDrawCallOptions {
  readonly deskCount?: number;
  readonly robotCount?: number;
  readonly skillTileCount?: number;
  readonly packetCount?: number;
  readonly includeArchitecture?: boolean;
  readonly includeApprovalDesk?: boolean;
}

/**
 * Deterministic R14 draw-call estimator proving the Agent Office zone stays strictly <= 6 draw calls
 * (and well under the 90 draw-call full-world ceiling).
 */
export function estimateOfficeDrawCalls(
  options: OfficeDrawCallOptions = {},
): OfficeDrawCallBudgetReport {
  const deskCount = Math.max(0, options.deskCount ?? OFFICE_DESK_BLUEPRINTS.length);
  const robotCount = Math.max(0, options.robotCount ?? OFFICE_DESK_BLUEPRINTS.length);
  const includeApproval = options.includeApprovalDesk !== false;
  const skillTileCount = Math.max(0, options.skillTileCount ?? 0);
  const packetCount = Math.max(0, options.packetCount ?? 0);

  const items: OfficeDrawCallItem[] = [];

  if (options.includeArchitecture !== false) {
    items.push({
      id: "office-architecture",
      kind: "merged-static-mesh",
      instanceCount: 1,
      drawCalls: 1,
      description: "Merged static Operator Floor, Builder Deck mezzanine, staircases, railings, Skill Wall frame & Approval plinth",
    });
  }

  const totalDeskConsoles = deskCount + (includeApproval ? 1 : 0);
  if (totalDeskConsoles > 0) {
    items.push({
      id: "office-desks",
      kind: "instanced-mesh",
      instanceCount: totalDeskConsoles,
      drawCalls: 1,
      description: "Instanced Builder Deck, Operator Floor & Approval Desk workstations",
    });
  }

  if (robotCount > 0) {
    items.push({
      id: "office-robots",
      kind: "instanced-mesh",
      instanceCount: robotCount,
      drawCalls: 1,
      description: "Instanced stylized non-human robot markers driven by Robot Factory recipes (R15)",
    });
  }

  const monitorCardBeaconCount = deskCount * 2 + (includeApproval ? 1 : 0);
  if (monitorCardBeaconCount > 0) {
    items.push({
      id: "office-monitors-and-cards",
      kind: "instanced-mesh",
      instanceCount: monitorCardBeaconCount,
      drawCalls: 1,
      description: "Instanced workstation monitors, floating Intention Cards & Approval Desk beacon crown",
    });
  }

  if (skillTileCount > 0) {
    items.push({
      id: "office-skill-wall-tiles",
      kind: "instanced-mesh",
      instanceCount: skillTileCount,
      drawCalls: 1,
      description: "Instanced 3D Skill Wall tiles projected from wallTiles()",
    });
  }

  if (packetCount > 0) {
    items.push({
      id: "office-work-packets",
      kind: "instanced-mesh",
      instanceCount: packetCount,
      drawCalls: 1,
      description: "Instanced gliding spline work packets linking desks, Approval Desk & Command Nexus",
    });
  }

  const totalDrawCalls = items.reduce((sum, item) => sum + item.drawCalls, 0);
  const instancedDrawCalls = items.filter((item) => item.kind === "instanced-mesh").length;
  const staticMergedDrawCalls = items.filter((item) => item.kind === "merged-static-mesh").length;
  const totalInstances = items.reduce((sum, item) => sum + item.instanceCount, 0);
  const violations: string[] = [];

  if (totalDrawCalls > OFFICE_MAX_DRAW_CALLS) {
    violations.push(
      `Agent Office draw calls (${totalDrawCalls}) exceed strict ceiling <= ${OFFICE_MAX_DRAW_CALLS} (AGENTS.md R14)`,
    );
  }
  if (totalDrawCalls >= OFFICE_WORLD_DRAW_CALL_CEILING) {
    violations.push(
      `Agent Office draw calls (${totalDrawCalls}) exceed world ceiling < ${OFFICE_WORLD_DRAW_CALL_CEILING}`,
    );
  }

  return {
    ok: violations.length === 0,
    totalDrawCalls,
    maxDrawCalls: OFFICE_MAX_DRAW_CALLS,
    worldBudgetCeiling: OFFICE_WORLD_DRAW_CALL_CEILING,
    withinWorldBudget: totalDrawCalls < OFFICE_WORLD_DRAW_CALL_CEILING,
    instancedDrawCalls,
    staticMergedDrawCalls,
    totalInstances,
    items,
    violations,
  };
}

// ---------------------------------------------------------------------------
// Complete Agent Office Model Builder
// ---------------------------------------------------------------------------

/**
 * Build the complete deterministic Agent Office (Z7) domain model from optional
 * board tasks, agent telemetry, approval queue items, and Agent Hub skill catalog.
 *
 * Defaults to fail-closed `"public"` visibility mode (AGENTS.md R16): visitors only
 * see generic states (`idle`, `active`, `review`, `queued`, `healthy`) and never raw
 * private task titles, emails, file paths, or secret identifiers.
 */
export function buildAgentOfficeModel(input: OfficeBuildInput = {}): AgentOfficeModel {
  const visibilityMode = normalizeVisibilityMode(input.visibilityMode);
  const isOwner = visibilityMode === "owner";
  const anchor = input.anchor ?? OFFICE_ANCHOR;

  // 1. Build 3D Skill Wall from Agent Hub catalog via wallTiles().
  const skills = input.skills ?? input.catalog?.skills ?? defaultHubCatalog.skills;
  const skillWall = buildOfficeSkillWall(skills, anchor, input.skillWallRows ?? SKILL_WALL_DEFAULT_ROWS);

  // Count skills assigned to each office desk for HUD / badge stats.
  const skillCountByDesk = new Map<OfficeDeskId, number>();
  for (const tile of skillWall.tiles) {
    for (const deskId of tile.deskIds) {
      skillCountByDesk.set(deskId, (skillCountByDesk.get(deskId) ?? 0) + 1);
    }
  }

  // 2. Index incoming telemetry & board task fixtures by resolved OfficeDeskId.
  const telemetryByDesk = new Map<OfficeDeskId, RawTelemetryEvent>();
  for (const event of extractTelemetryEvents(input.telemetry)) {
    const deskId = resolveOfficeDeskId(event.id);
    if (deskId) {
      telemetryByDesk.set(deskId, event);
    }
  }

  const boardTasks = input.boardTasks ?? [];
  const taskByDesk = new Map<OfficeDeskId, BoardTaskFixture>();
  for (const task of boardTasks) {
    const deskId = resolveOfficeDeskId(task.agent);
    if (deskId && !taskByDesk.has(deskId)) {
      taskByDesk.set(deskId, task);
    }
  }

  // 3. Build all 10 two-tier desks (4 Builder Deck + 6 Operator Floor).
  const desks: OfficeDeskModel[] = OFFICE_DESK_BLUEPRINTS.map((bp, index) => {
    const tel = telemetryByDesk.get(bp.id);
    const boardTask = taskByDesk.get(bp.id);

    const rawState = tel?.state ?? boardTask?.status ?? bp.defaultState;
    const publicState = mapToOfficePublicState(rawState);
    const statusColorHex = OFFICE_STATE_COLORS[publicState];

    const harnessVersion =
      typeof tel?.harness_version === "number" && Number.isInteger(tel.harness_version) && tel.harness_version >= 1
        ? tel.harness_version
        : null;

    const robotRecipe = resolveRobotRecipe(bp.factoryAgentId, harnessVersion ?? undefined);
    const robotColorHex = computeSlotInstanceColor(
      robotRecipe,
      "chassis",
      toFactoryAgentStatus(publicState),
    );

    const fuelUsed =
      typeof tel?.fuel?.used === "number" && Number.isFinite(tel.fuel.used) && tel.fuel.used >= 0
        ? tel.fuel.used
        : 0;
    const fuelBudget =
      typeof tel?.fuel?.budget === "number" && Number.isFinite(tel.fuel.budget) && tel.fuel.budget > 0
        ? tel.fuel.budget
        : null;
    const fuelRatio = fuelBudget !== null ? round3(Math.min(1, fuelUsed / fuelBudget)) : 0;

    // Local coordinates for robot marker, workstation monitor, and floating intention card.
    const backOffsetX = round3(-Math.sin(bp.yaw) * 0.65);
    const backOffsetZ = round3(-Math.cos(bp.yaw) * 0.65);
    const robotPositionLocal: Vec3 = [
      round3(bp.positionLocal[0] + backOffsetX),
      round3(bp.positionLocal[1] + 0.55 + robotRecipe.hoverClearanceM),
      round3(bp.positionLocal[2] + backOffsetZ),
    ];
    const monitorPositionLocal: Vec3 = [
      bp.positionLocal[0],
      round3(bp.positionLocal[1] + 1.18),
      bp.positionLocal[2],
    ];
    const intentionPositionLocal: Vec3 = [
      bp.positionLocal[0],
      round3(bp.positionLocal[1] + 2.15),
      bp.positionLocal[2],
    ];

    const tierLabel = bp.tier === "builder-deck" ? "Builder Deck" : "Operator Floor";
    const genericLabel = OFFICE_PUBLIC_STATE_LABELS[publicState];

    // Fail-closed intention card projection (AGENTS.md R16).
    let intentionCard: OfficeIntentionCard;
    if (!isOwner) {
      intentionCard = {
        deskId: bp.id,
        publicState,
        headline: genericLabel,
        detail: `${tierLabel} · ${genericLabel}`,
        taskId: null,
        taskTitle: null,
        redacted: true,
        accentColor: statusColorHex,
        positionLocal: intentionPositionLocal,
        positionWorld: addVec3(anchor, intentionPositionLocal),
      };
    } else {
      const ownerTaskId = sanitizeOwnerString(boardTask?.id, 40);
      const ownerTaskTitle = sanitizeOwnerString(boardTask?.title ?? tel?.task, 140);
      const ownerIntention = sanitizeOwnerString(boardTask?.intention, 140);
      intentionCard = {
        deskId: bp.id,
        publicState,
        headline: ownerIntention ?? ownerTaskTitle ?? genericLabel,
        detail: ownerTaskId ? `${ownerTaskId} · ${tierLabel}` : `${tierLabel} · ${genericLabel}`,
        taskId: ownerTaskId,
        taskTitle: ownerTaskTitle,
        redacted: false,
        accentColor: statusColorHex,
        positionLocal: intentionPositionLocal,
        positionWorld: addVec3(anchor, intentionPositionLocal),
      };
    }

    return {
      index,
      id: bp.id,
      tier: bp.tier,
      workforce: bp.workforce,
      displayName: bp.displayName,
      robotLabel: bp.robotLabel,
      roleSummary: bp.roleSummary,
      r15RoboticOnly: true,
      isHuman: false,
      robotRecipe,
      robotColorHex,
      state: publicState,
      statusColorHex,
      harnessVersion,
      fuelRatio,
      positionLocal: bp.positionLocal,
      positionWorld: addVec3(anchor, bp.positionLocal),
      robotPositionLocal,
      robotPositionWorld: addVec3(anchor, robotPositionLocal),
      monitorPositionLocal,
      monitorPositionWorld: addVec3(anchor, monitorPositionLocal),
      yaw: bp.yaw,
      footprintRadius: bp.footprintRadius,
      intentionCard,
      skillCount: skillCountByDesk.get(bp.id) ?? 0,
    };
  });

  const builderDesks = desks.filter((d) => d.tier === "builder-deck");
  const operatorDesks = desks.filter((d) => d.tier === "operator-floor");
  const deskById = new Map<OfficeDeskId, OfficeDeskModel>(desks.map((d) => [d.id, d]));

  // 4. Build Approval Desk (pending tray beacon + owner approval indicator).
  const rawApprovals: ApprovalItemFixture[] = [...(input.approvalItems ?? [])];
  // Board tasks marked awaitingApproval also appear in the pending approval tray.
  for (const task of boardTasks) {
    if (task.awaitingApproval) {
      rawApprovals.push({
        id: task.id,
        agent: task.agent,
        kind: "review",
        title: task.title ?? null,
        summary: task.intention ?? null,
        priority: "high",
      });
    }
  }

  const sanitizedApprovals: SanitizedApprovalItem[] = rawApprovals.map((item, idx) => {
    const deskId = resolveOfficeDeskId(item.agent);
    const category = normalizeApprovalCategory(item.kind);
    const priority = normalizeApprovalPriority(item.priority);

    if (!isOwner) {
      return {
        id: `pending-${idx + 1}`,
        deskId,
        category,
        priority,
        title: null,
        summary: null,
        redacted: true,
      };
    }

    return {
      id: sanitizeOwnerString(item.id, 48) ?? `pending-${idx + 1}`,
      deskId,
      category,
      priority,
      title: sanitizeOwnerString(item.title, 140),
      summary: sanitizeOwnerString(item.summary, 180),
      redacted: false,
    };
  });

  const pendingCount = sanitizedApprovals.length;
  const hasUrgent = sanitizedApprovals.some((item) => item.priority === "urgent");
  const approvalStatus: ApprovalDeskStatus =
    pendingCount === 0 ? "clear" : hasUrgent || pendingCount >= 3 ? "urgent" : "pending";

  const approvalBeaconColor =
    approvalStatus === "urgent"
      ? "#ef4444"
      : approvalStatus === "pending"
        ? "#f59e0b"
        : "#10b981";
  const approvalPulseHz =
    approvalStatus === "urgent" ? 2.4 : approvalStatus === "pending" ? 1.3 : 0.45;

  const ownerIndicatorLabel =
    pendingCount === 0
      ? "Owner Approval Tray Clear"
      : isOwner
        ? `${pendingCount} Pending Owner Approval${pendingCount === 1 ? "" : "s"}`
        : "Owner Approval Queue Active";

  const approvalDesk: ApprovalDeskModel = {
    id: "approval-desk",
    label: "Approval Desk",
    positionLocal: APPROVAL_DESK_LOCAL,
    positionWorld: addVec3(anchor, APPROVAL_DESK_LOCAL),
    beaconPositionLocal: APPROVAL_BEACON_LOCAL,
    beaconPositionWorld: addVec3(anchor, APPROVAL_BEACON_LOCAL),
    yaw: Math.PI,
    footprintRadius: 1.35,
    pendingCount,
    hasPending: pendingCount > 0,
    status: approvalStatus,
    beaconColorHex: approvalBeaconColor,
    pulseHz: approvalPulseHz,
    ownerApprovalRequired: pendingCount > 0,
    ownerIndicatorLabel,
    items: sanitizedApprovals,
  };

  // 5. Build deterministic Gliding Work Packets along spline paths between desks, Approval Desk & Command Nexus.
  const packets: OfficeWorkPacket[] = [];
  const pushPacket = (spec: {
    id: string;
    kind: WorkPacketKind;
    sourceId: OfficeWorkPacket["sourceId"];
    targetId: OfficeWorkPacket["targetId"];
    start: Vec3;
    end: Vec3;
    arcLift: number;
    colorHex: string;
    speed: number;
    ownerLabel?: string | null;
    ownerTaskId?: string | null;
  }) => {
    const index = packets.length;
    const controlPointsLocal = buildArcControlPoints(spec.start, spec.end, spec.arcLift);
    const boundsLocal = computeControlBounds(controlPointsLocal);
    const publicLabel =
      spec.kind === "approval"
        ? "Approval Packet"
        : spec.kind === "nexus-sync"
          ? "Nexus Telemetry Sync"
          : spec.kind === "handoff"
            ? "Work Handoff"
            : "Agent Pulse";

    packets.push({
      id: spec.id,
      index,
      kind: spec.kind,
      sourceId: spec.sourceId,
      targetId: spec.targetId,
      label: isOwner && spec.ownerLabel ? spec.ownerLabel : publicLabel,
      taskId: isOwner && spec.ownerTaskId ? spec.ownerTaskId : null,
      colorHex: spec.colorHex,
      speed: spec.speed,
      phaseOffset: round3((index * 0.193) % 1),
      controlPointsLocal,
      boundsLocal,
    });
  };

  // 5a. Packets driven by explicit board task handoffs and approval routes.
  for (const task of boardTasks) {
    const sourceId = resolveOfficeDeskId(task.agent);
    if (!sourceId) continue;
    const sourceDesk = deskById.get(sourceId);
    if (!sourceDesk) continue;

    if (task.awaitingApproval) {
      pushPacket({
        id: `pkt-approval-${packets.length + 1}`,
        kind: "approval",
        sourceId,
        targetId: "approval-desk",
        start: sourceDesk.monitorPositionLocal,
        end: approvalDesk.beaconPositionLocal,
        arcLift: 1.65,
        colorHex: "#f59e0b",
        speed: 0.24,
        ownerLabel: sanitizeOwnerString(task.title, 80),
        ownerTaskId: sanitizeOwnerString(task.id, 40),
      });
    }

    const targetId = resolveOfficeDeskId(task.targetAgent);
    if (targetId && targetId !== sourceId) {
      const targetDesk = deskById.get(targetId);
      if (targetDesk) {
        pushPacket({
          id: `pkt-handoff-${packets.length + 1}`,
          kind: "handoff",
          sourceId,
          targetId,
          start: sourceDesk.monitorPositionLocal,
          end: targetDesk.monitorPositionLocal,
          arcLift: 1.4,
          colorHex: sourceDesk.statusColorHex,
          speed: 0.21,
          ownerLabel: sanitizeOwnerString(task.title, 80),
          ownerTaskId: sanitizeOwnerString(task.id, 40),
        });
      }
    }
  }

  // 5b. Packets driven by pending approval queue items.
  for (const item of sanitizedApprovals) {
    if (!item.deskId) continue;
    const sourceDesk = deskById.get(item.deskId);
    if (!sourceDesk) continue;
    const duplicate = packets.some(
      (p) => p.kind === "approval" && p.sourceId === item.deskId && p.targetId === "approval-desk",
    );
    if (duplicate) continue;

    pushPacket({
      id: `pkt-tray-${packets.length + 1}`,
      kind: "approval",
      sourceId: item.deskId,
      targetId: "approval-desk",
      start: sourceDesk.monitorPositionLocal,
      end: approvalDesk.beaconPositionLocal,
      arcLift: 1.7,
      colorHex: approvalDesk.beaconColorHex,
      speed: 0.25,
      ownerLabel: item.title,
      ownerTaskId: item.id,
    });
  }

  // 5c. Core office spline circulation connecting Builder Deck <-> Operator Floor <-> Approval Desk <-> Command Nexus.
  const coreRoutes: readonly {
    sourceId: OfficeWorkPacket["sourceId"];
    targetId: OfficeWorkPacket["targetId"];
    kind: WorkPacketKind;
    speed: number;
    arcLift: number;
  }[] = [
    { sourceId: "claude", targetId: "sonnet", kind: "handoff", speed: 0.19, arcLift: 1.15 },
    { sourceId: "gemini", targetId: "curator", kind: "handoff", speed: 0.17, arcLift: 1.45 },
    { sourceId: "librarian", targetId: "pulse", kind: "telemetry", speed: 0.18, arcLift: 1.55 },
    { sourceId: "sentinel", targetId: "approval-desk", kind: "approval", speed: 0.22, arcLift: 1.25 },
    { sourceId: "scribe", targetId: "approval-desk", kind: "approval", speed: 0.2, arcLift: 1.35 },
    { sourceId: "approval-desk", targetId: "command-nexus", kind: "nexus-sync", speed: 0.23, arcLift: 1.1 },
    { sourceId: "command-nexus", targetId: "steward", kind: "nexus-sync", speed: 0.16, arcLift: 1.5 },
  ];

  const resolveEndpoint = (id: OfficeWorkPacket["sourceId"]): Vec3 => {
    if (id === "approval-desk") return approvalDesk.beaconPositionLocal;
    if (id === "command-nexus") return OFFICE_NEXUS_GATEWAY_LOCAL;
    return deskById.get(id)?.monitorPositionLocal ?? APPROVAL_BEACON_LOCAL;
  };

  for (const route of coreRoutes) {
    const exists = packets.some(
      (p) => p.sourceId === route.sourceId && p.targetId === route.targetId,
    );
    if (exists) continue;
    const sourceDesk = route.sourceId !== "approval-desk" && route.sourceId !== "command-nexus"
      ? deskById.get(route.sourceId)
      : undefined;
    const colorHex =
      route.kind === "nexus-sync"
        ? "#22d3ee"
        : route.kind === "approval"
          ? approvalDesk.beaconColorHex
          : sourceDesk?.statusColorHex ?? "#38bdf8";

    pushPacket({
      id: `pkt-core-${packets.length + 1}`,
      kind: route.kind,
      sourceId: route.sourceId,
      targetId: route.targetId,
      start: resolveEndpoint(route.sourceId),
      end: resolveEndpoint(route.targetId),
      arcLift: route.arcLift,
      colorHex,
      speed: route.speed,
    });
  }

  // 6. Compute strict R14 draw-call budget report (<= 6 draw calls).
  const drawCallBudget = estimateOfficeDrawCalls({
    deskCount: desks.length,
    robotCount: desks.length,
    skillTileCount: skillWall.tiles.length,
    packetCount: packets.length,
    includeArchitecture: true,
    includeApprovalDesk: true,
  });

  return {
    zoneId: OFFICE_ZONE_ID,
    zoneSlug: OFFICE_ZONE_SLUG,
    zoneName: OFFICE_ZONE_NAME,
    anchor,
    visibilityMode,
    builderDesks,
    operatorDesks,
    desks,
    approvalDesk,
    skillWall,
    packets,
    drawCallBudget,
  };
}

// ---------------------------------------------------------------------------
// Spatial Integrity & Privacy Validators (used in unit tests & CI checks)
// ---------------------------------------------------------------------------

/** Verify two-tier desk geometry, R15 non-human invariants, skill wall grid, and R14 draw calls. */
export function validateOfficeLayout(model: AgentOfficeModel): OfficeLayoutValidationResult {
  const violations: string[] = [];

  if (model.builderDesks.length !== BUILDER_DESK_IDS.length) {
    violations.push(`Expected ${BUILDER_DESK_IDS.length} Builder Deck desks, got ${model.builderDesks.length}`);
  }
  if (model.operatorDesks.length !== OPERATOR_DESK_IDS.length) {
    violations.push(`Expected ${OPERATOR_DESK_IDS.length} Operator Floor desks, got ${model.operatorDesks.length}`);
  }

  for (const desk of model.desks) {
    if (!desk.r15RoboticOnly || desk.isHuman !== false || desk.robotRecipe.isHuman !== false) {
      violations.push(`desk:${desk.id} violates AGENTS.md R15 non-human robot invariant`);
    }
    const expectedY = desk.tier === "builder-deck" ? BUILDER_DECK_ELEVATION : OPERATOR_FLOOR_ELEVATION;
    if (desk.positionLocal[1] !== expectedY) {
      violations.push(`desk:${desk.id} elevation ${desk.positionLocal[1]} !== ${expectedY}`);
    }
  }

  // Same-tier desk clearance checks.
  for (let i = 0; i < model.desks.length; i += 1) {
    for (let j = i + 1; j < model.desks.length; j += 1) {
      const a = model.desks[i];
      const b = model.desks[j];
      if (a.tier !== b.tier) continue;
      const dist = Math.hypot(
        a.positionLocal[0] - b.positionLocal[0],
        a.positionLocal[2] - b.positionLocal[2],
      );
      const minDist = a.footprintRadius + b.footprintRadius + 0.4;
      if (dist <= minDist) {
        violations.push(`desk:${a.id} overlaps desk:${b.id} (${round3(dist)}m <= ${round3(minDist)}m)`);
      }
    }
  }

  // Operator Floor desks vs Approval Desk clearance.
  for (const desk of model.operatorDesks) {
    const dist = Math.hypot(
      desk.positionLocal[0] - model.approvalDesk.positionLocal[0],
      desk.positionLocal[2] - model.approvalDesk.positionLocal[2],
    );
    const minDist = desk.footprintRadius + model.approvalDesk.footprintRadius + 0.5;
    if (dist <= minDist) {
      violations.push(`desk:${desk.id} overlaps approval-desk (${round3(dist)}m <= ${round3(minDist)}m)`);
    }
  }

  // Skill Wall unique (col, row) check.
  const tileSlots = new Set<string>();
  for (const tile of model.skillWall.tiles) {
    const key = `${tile.col}:${tile.row}`;
    if (tileSlots.has(key)) {
      violations.push(`skillWall duplicate grid slot ${key} for ${tile.skill}`);
    }
    tileSlots.add(key);
  }

  if (!model.drawCallBudget.ok) {
    violations.push(...model.drawCallBudget.violations);
  }

  return {
    ok: violations.length === 0,
    violations,
  };
}

/**
 * Recursively audit an AgentOfficeModel built in public/visitor mode for zero private leaks
 * (AGENTS.md R16/R21).
 */
export function auditOfficePublicPrivacy(model: AgentOfficeModel): OfficePrivacyAuditResult {
  const violations: string[] = [];
  const allowedStates = new Set<string>(OFFICE_PUBLIC_STATES);

  if (model.visibilityMode !== "public") {
    violations.push(`Model visibilityMode is "${model.visibilityMode}", expected "public"`);
  }

  for (const desk of model.desks) {
    if (!allowedStates.has(desk.state)) {
      violations.push(`desk:${desk.id} state "${desk.state}" is not a safe public state`);
    }
    if (desk.intentionCard.taskId !== null || desk.intentionCard.taskTitle !== null) {
      violations.push(`desk:${desk.id} intentionCard exposes taskId/taskTitle in public mode`);
    }
    if (!desk.intentionCard.redacted) {
      violations.push(`desk:${desk.id} intentionCard.redacted must be true in public mode`);
    }
  }

  for (const item of model.approvalDesk.items) {
    if (item.title !== null || item.summary !== null || !item.redacted) {
      violations.push(`approvalDesk.item:${item.id} exposes raw title/summary in public mode`);
    }
  }

  for (const packet of model.packets) {
    if (packet.taskId !== null) {
      violations.push(`packet:${packet.id} exposes taskId in public mode`);
    }
  }

  const walk = (value: unknown, path: string) => {
    if (typeof value === "string") {
      if (isSensitiveText(value)) {
        violations.push(`Sensitive content detected at ${path}`);
      }
      return;
    }
    if (Array.isArray(value)) {
      value.forEach((entry, idx) => walk(entry, `${path}[${idx}]`));
      return;
    }
    if (value && typeof value === "object") {
      for (const [k, v] of Object.entries(value)) {
        if (FORBIDDEN_PUBLIC_FIELD_NAMES.has(k.toLowerCase())) {
          violations.push(`Forbidden field "${k}" present at ${path}.${k}`);
        }
        walk(v, `${path}.${k}`);
      }
    }
  };

  walk(model, "office");

  return {
    clean: violations.length === 0,
    violations,
  };
}
