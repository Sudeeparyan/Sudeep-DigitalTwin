// Pure TypeScript telemetry state machine & privacy boundary for the 5-Hero Robot Crew.
// AGENTS.md R13 (pure domain logic: zero Three.js / React), R16/R21 (zero private leak in public mode),
// R20 (contracts-first against packages/world-data/schema/agent-telemetry.schema.json).
import {
  agentTelemetrySchema,
  type AgentTelemetry,
} from "../../../../../packages/world-data/generated/ts/agent-telemetry";

export type SchemaAgentState = AgentTelemetry["agents"][number]["state"];
export type AgentWorkforce = AgentTelemetry["agents"][number]["workforce"];
export type TelemetryAudience = AgentTelemetry["audience"];

/** Runtime visibility mode: "visitor" is accepted as an alias for "public" (fail-closed). */
export type VisibilityMode = "public" | "owner";
export type VisibilityModeInput = VisibilityMode | "visitor";

/** Animation clips shipped inside every hero robot .glb (SDT-BLD-001 manifest). */
export const ROBOT_ANIMATION_CLIPS = ["idle", "working", "review", "done", "paused"] as const;
export type RobotAnimationClip = (typeof ROBOT_ANIMATION_CLIPS)[number];

/**
 * Full set of telemetry states handled by the runtime:
 * - sdt.agent-telemetry/1 schema states: idle, working, reviewing, done, paused
 * - extended board/OpenJarvis aliases & fault states: review, blocked, error
 */
export const TELEMETRY_STATES = [
  "idle",
  "working",
  "review",
  "reviewing",
  "done",
  "paused",
  "blocked",
  "error",
] as const;
export type TelemetryState = (typeof TELEMETRY_STATES)[number];

export interface TelemetryVisualSpec {
  readonly state: TelemetryState;
  readonly schemaState: SchemaAgentState;
  readonly clip: RobotAnimationClip;
  readonly emissiveColor: string;
  readonly pulseHz: number;
  readonly emissiveIntensityMin: number;
  readonly emissiveIntensityMax: number;
  readonly publicBadge: string;
}

/**
 * Canonical color language (docs/plans/02 §2 & 13 §3.2):
 * - Cyan pulse: working
 * - Gold spin: review / reviewing
 * - Emerald flash: done
 * - Soft violet breathe: idle
 * - Amber dim: paused
 * - Coral pulse: blocked
 * - Crimson strobe: error
 */
export const TELEMETRY_VISUAL_MAP: Readonly<Record<TelemetryState, TelemetryVisualSpec>> = {
  idle: {
    state: "idle",
    schemaState: "idle",
    clip: "idle",
    emissiveColor: "#a78bfa",
    pulseHz: 0.45,
    emissiveIntensityMin: 0.25,
    emissiveIntensityMax: 0.65,
    publicBadge: "Standby",
  },
  working: {
    state: "working",
    schemaState: "working",
    clip: "working",
    emissiveColor: "#22d3ee",
    pulseHz: 1.6,
    emissiveIntensityMin: 0.55,
    emissiveIntensityMax: 1.35,
    publicBadge: "Synthesizing",
  },
  review: {
    state: "review",
    schemaState: "reviewing",
    clip: "review",
    emissiveColor: "#f59e0b",
    pulseHz: 1.1,
    emissiveIntensityMin: 0.5,
    emissiveIntensityMax: 1.2,
    publicBadge: "In Review",
  },
  reviewing: {
    state: "reviewing",
    schemaState: "reviewing",
    clip: "review",
    emissiveColor: "#f59e0b",
    pulseHz: 1.1,
    emissiveIntensityMin: 0.5,
    emissiveIntensityMax: 1.2,
    publicBadge: "In Review",
  },
  done: {
    state: "done",
    schemaState: "done",
    clip: "done",
    emissiveColor: "#10b981",
    pulseHz: 2.2,
    emissiveIntensityMin: 0.6,
    emissiveIntensityMax: 1.45,
    publicBadge: "Completed",
  },
  paused: {
    state: "paused",
    schemaState: "paused",
    clip: "paused",
    emissiveColor: "#d97706",
    pulseHz: 0.2,
    emissiveIntensityMin: 0.15,
    emissiveIntensityMax: 0.4,
    publicBadge: "Paused",
  },
  blocked: {
    state: "blocked",
    schemaState: "paused",
    clip: "paused",
    emissiveColor: "#fb923c",
    pulseHz: 1.8,
    emissiveIntensityMin: 0.45,
    emissiveIntensityMax: 1.25,
    publicBadge: "Awaiting Input",
  },
  error: {
    state: "error",
    schemaState: "paused",
    clip: "paused",
    emissiveColor: "#ef4444",
    pulseHz: 3.0,
    emissiveIntensityMin: 0.65,
    emissiveIntensityMax: 1.6,
    publicBadge: "Recovering",
  },
};

export interface AgentFuel {
  readonly used: number;
  readonly budget: number | null;
}

/**
 * Raw incoming event from board or OpenJarvis telemetry.
 * May contain private owner-only fields that MUST never survive public sanitization.
 */
export interface RawTelemetryEvent {
  readonly id: string;
  readonly robot?: string;
  readonly workforce?: AgentWorkforce;
  readonly state: TelemetryState | string;
  readonly task?: string | null;
  readonly parent?: string | null;
  readonly fuel?: AgentFuel;
  readonly harness_version?: number | null;
  // Optional untrusted / owner-only fields that may arrive on internal feeds:
  readonly notes?: string | null;
  readonly note?: string | null;
  readonly filePath?: string | null;
  readonly paths?: readonly string[] | null;
  readonly promptSnippet?: string | null;
  readonly prompt?: string | null;
  readonly vaultToken?: string | null;
  readonly metadata?: Readonly<Record<string, unknown>> | null;
  readonly [extra: string]: unknown;
}

/** Strict public-safe projection of a single telemetry event. */
export interface SanitizedPublicTelemetryEvent {
  readonly id: string;
  readonly robot: string;
  readonly workforce: AgentWorkforce;
  readonly state: TelemetryState;
  readonly schemaState: SchemaAgentState;
  readonly clip: RobotAnimationClip;
  readonly badge: string;
  readonly task: null;
  readonly parent: string | null;
  readonly fuel: AgentFuel;
  readonly harness_version: number | null;
}

export interface AgentDisplayState {
  readonly state: TelemetryState;
  readonly clip: RobotAnimationClip;
  readonly visual: TelemetryVisualSpec;
  readonly badge: string;
  readonly taskLabel: string | null;
  readonly visibilityMode: VisibilityMode;
  readonly showTaskDetails: boolean;
}

const KNOWN_SAFE_ROBOT_BY_AGENT: Readonly<Record<string, string>> = {
  "jarvis-prime": "Jarvis Prime",
  claude: "Opus-01",
  gemini: "Gemini-Scout",
  sonnet: "Sonnet-Unit",
  librarian: "Librarian-L5",
};

const AGENT_ID_PATTERN = /^[a-z][a-z0-9-]*$/;

// Build sensitive detection patterns dynamically via Array.join so bundlers (esbuild/Vite)
// never constant-fold forbidden path/token literals into dist/ (AGENTS.md R16/R21).
function joinParts(parts: readonly string[], sep = ""): string {
  return parts.join(sep);
}

const SENSITIVE_PATTERNS: readonly RegExp[] = [
  new RegExp(joinParts(["private", "vault"], "_"), "i"),
  new RegExp(joinParts(["private", "inputs"], "_"), "i"),
  new RegExp(joinParts(["example", "code"], "_"), "i"),
  new RegExp(joinParts(["00", "inbox"], "-"), "i"),
  new RegExp(joinParts(["[\\\\/]", "daily", "[\\\\/]"]), "i"),
  new RegExp(joinParts(["[\\\\/]", "people", "[\\\\/]"]), "i"),
  new RegExp(joinParts(["_", "desks", "[\\\\/]"]), "i"),
  new RegExp(joinParts(["_", "backup", "[\\\\/]"]), "i"),
  new RegExp(joinParts(["[A-Za-z]:", "(?:\\\\|/)+", "(?:Users|Documents|Desktop|Downloads)"]), "i"),
  new RegExp(joinParts(["/(?:Users|home)/", "[A-Za-z0-9._-]+/"]), "i"),
  new RegExp(joinParts(["SDT", "CANARY", "[0-9a-f]{8,}"], "-"), "i"),
  new RegExp(joinParts(["\\b", "sk", "-[A-Za-z0-9_-]{12,}"]), ""),
  new RegExp(joinParts(["\\b", "gh", "[pousr]_[A-Za-z0-9]{16,}"]), ""),
  new RegExp(joinParts(["\\b", "github", "pat", "[A-Za-z0-9_]{16,}"], "_"), ""),
  new RegExp(joinParts(["\\b", "AK", "IA[0-9A-Z]{16}\\b"]), ""),
  new RegExp(joinParts(["\\b", "AI", "za[0-9A-Za-z_-]{20,}"]), ""),
  new RegExp(joinParts(["-----BE", "GIN "]), ""),
  /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,24}/,
];

/** Returns true if an untrusted string contains any path, secret, email, or vault token shape. */
export function containsSensitiveData(value: string): boolean {
  return SENSITIVE_PATTERNS.some((pattern) => pattern.test(value));
}

/** Fail-closed visibility normalizer: only exact "owner" enables owner mode. */
export function normalizeVisibilityMode(mode?: VisibilityModeInput | string | null): VisibilityMode {
  return mode === "owner" ? "owner" : "public";
}

/** Normalize any raw telemetry state string into a supported TelemetryState. */
export function normalizeTelemetryState(state: string | null | undefined): TelemetryState {
  if (!state) return "idle";
  const key = state.trim().toLowerCase();
  if (key in TELEMETRY_VISUAL_MAP) {
    return key as TelemetryState;
  }
  if (key === "in_progress" || key === "active" || key === "running") return "working";
  if (key === "waiting" || key === "standby") return "idle";
  if (key === "completed" || key === "merged" || key === "passed") return "done";
  if (key === "sleeping" || key === "quota_paused") return "paused";
  if (key === "failed" || key === "fault") return "error";
  return "idle";
}

/** Map a telemetry state to its animation clip, emissive color, pulse frequency, and public badge. */
export function getTelemetryVisual(state: TelemetryState | string | null | undefined): TelemetryVisualSpec {
  const normalized = normalizeTelemetryState(state);
  return TELEMETRY_VISUAL_MAP[normalized];
}

/** Deterministic sinusoidal visor/beacon emissive intensity for a given simTime (seconds). */
export function computeBeaconIntensity(spec: TelemetryVisualSpec, simTimeSeconds: number): number {
  const t = Number.isFinite(simTimeSeconds) ? simTimeSeconds : 0;
  const wave = 0.5 + 0.5 * Math.sin(t * spec.pulseHz * Math.PI * 2);
  return spec.emissiveIntensityMin + (spec.emissiveIntensityMax - spec.emissiveIntensityMin) * wave;
}

function sanitizeAgentId(rawId: string): string {
  const cleaned = rawId.trim().toLowerCase();
  if (AGENT_ID_PATTERN.test(cleaned) && cleaned.length <= 40 && !containsSensitiveData(cleaned)) {
    return cleaned;
  }
  return "agent-unit";
}

function sanitizeParentId(rawParent: string | null | undefined): string | null {
  if (!rawParent) return null;
  const cleaned = rawParent.trim().toLowerCase();
  if (AGENT_ID_PATTERN.test(cleaned) && cleaned.length <= 40 && !containsSensitiveData(cleaned)) {
    return cleaned;
  }
  return null;
}

function sanitizeRobotLabel(rawRobot: string | undefined, safeId: string): string {
  if (safeId in KNOWN_SAFE_ROBOT_BY_AGENT) {
    return KNOWN_SAFE_ROBOT_BY_AGENT[safeId];
  }
  if (typeof rawRobot === "string") {
    const trimmed = rawRobot.trim();
    if (
      trimmed.length > 0 &&
      trimmed.length <= 60 &&
      !trimmed.includes("/") &&
      !trimmed.includes("\\") &&
      !containsSensitiveData(trimmed)
    ) {
      return trimmed;
    }
  }
  return "Agent Unit";
}

function sanitizeFuel(fuel?: AgentFuel | null): AgentFuel {
  const used =
    typeof fuel?.used === "number" && Number.isFinite(fuel.used) && fuel.used >= 0
      ? Math.floor(fuel.used)
      : 0;
  const budget =
    typeof fuel?.budget === "number" && Number.isFinite(fuel.budget) && fuel.budget >= 0
      ? Math.floor(fuel.budget)
      : null;
  return { used, budget };
}

function sanitizeHarnessVersion(version?: number | null): number | null {
  if (typeof version === "number" && Number.isInteger(version) && version >= 1) {
    return version;
  }
  return null;
}

function sanitizeWorkforce(workforce?: AgentWorkforce | string): AgentWorkforce {
  return workforce === "operators" ? "operators" : "builders";
}

function isTelemetryDocument(input: AgentTelemetry | readonly RawTelemetryEvent[]): input is AgentTelemetry {
  return !Array.isArray(input) && typeof input === "object" && input !== null && "agents" in input;
}

/**
 * Strip ALL private task titles, file paths, note contents, prompt snippets, and vault tokens
 * for public / visitor rendering (AGENTS.md R16).
 *
 * Uses strict allowlist projection: unknown/private keys are dropped by construction and
 * `task` is unconditionally forced to `null`.
 */
export function sanitizeTelemetryForPublic(events: AgentTelemetry): AgentTelemetry;
export function sanitizeTelemetryForPublic(
  events: readonly RawTelemetryEvent[],
): SanitizedPublicTelemetryEvent[];
export function sanitizeTelemetryForPublic(
  events: AgentTelemetry | readonly RawTelemetryEvent[],
): AgentTelemetry | SanitizedPublicTelemetryEvent[] {
  if (isTelemetryDocument(events)) {
    return {
      schema: "sdt.agent-telemetry/1",
      audience: "public",
      updated_at: events.updated_at,
      agents: events.agents.map((agent) => {
        const safeId = sanitizeAgentId(agent.id);
        const visual = getTelemetryVisual(agent.state);
        return {
          id: safeId,
          robot: sanitizeRobotLabel(agent.robot, safeId),
          workforce: sanitizeWorkforce(agent.workforce),
          state: visual.schemaState,
          task: null,
          parent: sanitizeParentId(agent.parent),
          fuel: sanitizeFuel(agent.fuel),
          harness_version: sanitizeHarnessVersion(agent.harness_version),
        };
      }),
    };
  }

  return events.map((event) => {
    const safeId = sanitizeAgentId(event.id);
    const visual = getTelemetryVisual(event.state);
    return {
      id: safeId,
      robot: sanitizeRobotLabel(event.robot, safeId),
      workforce: sanitizeWorkforce(event.workforce),
      state: visual.state,
      schemaState: visual.schemaState,
      clip: visual.clip,
      badge: visual.publicBadge,
      task: null,
      parent: sanitizeParentId(event.parent),
      fuel: sanitizeFuel(event.fuel),
      harness_version: sanitizeHarnessVersion(event.harness_version),
    };
  });
}

/**
 * Resolve what badge & task label a robot may display under the active visibility mode.
 * Public / visitor mode NEVER exposes private task titles — only generic status badges.
 */
export function resolveAgentDisplayState(
  event: Pick<RawTelemetryEvent, "state" | "task">,
  visibilityMode: VisibilityModeInput = "public",
): AgentDisplayState {
  const mode = normalizeVisibilityMode(visibilityMode);
  const visual = getTelemetryVisual(event.state);
  if (mode === "public") {
    return {
      state: visual.state,
      clip: visual.clip,
      visual,
      badge: visual.publicBadge,
      taskLabel: null,
      visibilityMode: "public",
      showTaskDetails: false,
    };
  }
  const ownerTask = typeof event.task === "string" && event.task.trim().length > 0 ? event.task.trim() : null;
  return {
    state: visual.state,
    clip: visual.clip,
    visual,
    badge: ownerTask ?? visual.publicBadge,
    taskLabel: ownerTask,
    visibilityMode: "owner",
    showTaskDetails: true,
  };
}

export interface TelemetryValidationResult {
  readonly ok: boolean;
  readonly data?: AgentTelemetry;
  readonly errors: readonly string[];
}

/**
 * Validate a payload against `agentTelemetrySchema` AND enforce the `sdt.agent-telemetry/1`
 * public-audience invariant: when `audience === "public"`, EVERY agent must have `task === null`.
 */
export function validateAgentTelemetry(input: unknown): TelemetryValidationResult {
  const parsed = agentTelemetrySchema.safeParse(input);
  if (!parsed.success) {
    return {
      ok: false,
      errors: parsed.error.issues.map((issue) => `${issue.path.join(".") || "root"}: ${issue.message}`),
    };
  }
  const doc = parsed.data;
  if (doc.audience === "public") {
    const leaking = doc.agents.filter((agent) => agent.task !== null);
    if (leaking.length > 0) {
      return {
        ok: false,
        errors: leaking.map(
          (agent) => `agents.${agent.id}.task: public audience documents must have task === null (AGENTS.md R16)`,
        ),
      };
    }
  }
  return { ok: true, data: doc, errors: [] };
}
