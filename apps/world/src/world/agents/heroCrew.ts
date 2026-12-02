// Pure TypeScript definitions, station coordinates, R14/R15 budget verifier, and state joiner
// for the 5-Hero Robot Crew (AGENTS.md R13, R14, R15, R16; docs/plans/02 §2 & 13 §3).
import type { AgentTelemetry } from "../../../../../packages/world-data/generated/ts/agent-telemetry";
import { DESK_PADS, PLAZA_RADIUS } from "../../domain/layout";
import {
  getTelemetryVisual,
  normalizeVisibilityMode,
  resolveAgentDisplayState,
  ROBOT_ANIMATION_CLIPS,
  sanitizeTelemetryForPublic,
  type AgentWorkforce,
  type RawTelemetryEvent,
  type RobotAnimationClip,
  type TelemetryAudience,
  type TelemetryState,
  type TelemetryVisualSpec,
  type VisibilityMode,
  type VisibilityModeInput,
} from "./telemetry";

export const HERO_ROBOT_IDS = [
  "jarvis-prime",
  "opus-01",
  "gemini-scout",
  "sonnet-unit",
  "librarian-l5",
] as const;

export type HeroRobotId = (typeof HERO_ROBOT_IDS)[number];
export type RobotLocomotion = "hover" | "stride";

/** R14 budget: each hero robot renders in 1 draw call (<= 5 total across all 5 hero rigs). */
export const HERO_ROBOT_MAX_DRAW_CALLS = 1;
export const HERO_CREW_DRAW_CALL_BUDGET = 5;
export const HERO_ROBOT_MAX_TRIANGLES = 4000;

export interface HeroRobotDefinition {
  readonly id: HeroRobotId;
  readonly agentId: string;
  readonly displayName: string;
  readonly workforce: AgentWorkforce;
  readonly modelPath: `models/robots/${HeroRobotId}.glb`;
  readonly archetype: string;
  readonly zoneStation: string;
  readonly deskPadIndex: number;
  readonly stationPosition: readonly [number, number, number];
  readonly stationRotationY: number;
  readonly locomotion: RobotLocomotion;
  readonly entityClass: "stylized-ai-robot";
  /** Explicit AGENTS.md R15 guard: Sudeep is the sole human avatar; every agent is a robot. */
  readonly isHuman: false;
  readonly r15RoboticOnly: true;
  readonly drawCalls: 1;
  readonly triangles: number;
  readonly animations: readonly RobotAnimationClip[];
  readonly standingHeightM: number;
  readonly hoverClearanceM: number;
  readonly fallbackPrimaryColor: string;
  readonly fallbackAccentColor: string;
}

export interface HeroCrewBudgetReport {
  readonly ok: boolean;
  readonly robotCount: number;
  readonly totalDrawCalls: number;
  readonly maxDrawCalls: number;
  readonly totalTriangles: number;
  readonly allRoboticOnly: boolean;
  readonly violations: readonly string[];
}

export interface HeroRobotRuntimeState {
  readonly robot: HeroRobotDefinition;
  readonly state: TelemetryState;
  readonly clip: RobotAnimationClip;
  readonly visual: TelemetryVisualSpec;
  readonly badge: string;
  readonly taskLabel: string | null;
  readonly fuelUsed: number;
  readonly fuelBudget: number | null;
  readonly fuelRatio: number | null;
  readonly harnessVersion: number | null;
  readonly visibilityMode: VisibilityMode;
  readonly showTaskDetails: boolean;
}

function round2(v: number): number {
  const r = Math.round(v * 100) / 100;
  return r === 0 ? 0 : r;
}

function round3(v: number): number {
  const r = Math.round(v * 1000) / 1000;
  return r === 0 ? 0 : r;
}

/**
 * Station each hero robot behind its assigned Command Nexus desk pad (DESK_PADS radius 9m,
 * pad radius 0.9m -> robot anchored at 10.8m facing inward toward the core at origin).
 */
function stationFromDeskPad(deskPadIndex: number): {
  position: readonly [number, number, number];
  rotationY: number;
} {
  const pad = DESK_PADS[deskPadIndex] ?? { x: 0, z: -9 };
  const dist = Math.hypot(pad.x, pad.z) || 1;
  const stationRadius = Math.min(PLAZA_RADIUS - 3, dist + 1.8);
  const x = round2((pad.x / dist) * stationRadius);
  const z = round2((pad.z / dist) * stationRadius);
  const rotationY = round3(Math.atan2(-x, -z));
  return { position: [x, 0, z], rotationY };
}

const PAD_0 = stationFromDeskPad(0);
const PAD_1 = stationFromDeskPad(1);
const PAD_2 = stationFromDeskPad(2);
const PAD_3 = stationFromDeskPad(3);
const PAD_4 = stationFromDeskPad(4);

/**
 * Canonical definitions for the 5 Hero Robots (matched 1:1 with apps/world/public/models/robots/manifest.json).
 */
export const HERO_CREW: readonly HeroRobotDefinition[] = [
  {
    id: "jarvis-prime",
    agentId: "jarvis-prime",
    displayName: "Jarvis Prime",
    workforce: "operators",
    modelPath: "models/robots/jarvis-prime.glb",
    archetype: "Obsidian Titanium Orbital Steward",
    zoneStation: "Command Nexus Center & Companion Orbit",
    deskPadIndex: 0,
    stationPosition: PAD_0.position,
    stationRotationY: PAD_0.rotationY,
    locomotion: "hover",
    entityClass: "stylized-ai-robot",
    isHuman: false,
    r15RoboticOnly: true,
    drawCalls: 1,
    triangles: 1434,
    animations: ROBOT_ANIMATION_CLIPS,
    standingHeightM: 1.88,
    hoverClearanceM: 0.12,
    fallbackPrimaryColor: "#1e293b",
    fallbackAccentColor: "#22d3ee",
  },
  {
    id: "opus-01",
    agentId: "claude",
    displayName: "Opus-01",
    workforce: "builders",
    modelPath: "models/robots/opus-01.glb",
    archetype: "Heavy Bipedal Architect Mech",
    zoneStation: "Command Nexus Builder Deck & Construction Pads",
    deskPadIndex: 1,
    stationPosition: PAD_1.position,
    stationRotationY: PAD_1.rotationY,
    locomotion: "stride",
    entityClass: "stylized-ai-robot",
    isHuman: false,
    r15RoboticOnly: true,
    drawCalls: 1,
    triangles: 756,
    animations: ROBOT_ANIMATION_CLIPS,
    standingHeightM: 2.15,
    hoverClearanceM: 0,
    fallbackPrimaryColor: "#292524",
    fallbackAccentColor: "#f59e0b",
  },
  {
    id: "gemini-scout",
    agentId: "gemini",
    displayName: "Gemini-Scout",
    workforce: "builders",
    modelPath: "models/robots/gemini-scout.glb",
    archetype: "Tri-Wing Aerial Research Drone",
    zoneStation: "Floating GitHub Archipelago & Research Desk",
    deskPadIndex: 2,
    stationPosition: PAD_2.position,
    stationRotationY: PAD_2.rotationY,
    locomotion: "hover",
    entityClass: "stylized-ai-robot",
    isHuman: false,
    r15RoboticOnly: true,
    drawCalls: 1,
    triangles: 938,
    animations: ROBOT_ANIMATION_CLIPS,
    standingHeightM: 1.93,
    hoverClearanceM: 0.95,
    fallbackPrimaryColor: "#e2e8f0",
    fallbackAccentColor: "#38bdf8",
  },
  {
    id: "sonnet-unit",
    agentId: "sonnet",
    displayName: "Sonnet-Unit",
    workforce: "builders",
    modelPath: "models/robots/sonnet-unit.glb",
    archetype: "Agile Wheeled-Legged Courier Bot",
    zoneStation: "Shrines, Portals & Vault Door Patrol",
    deskPadIndex: 3,
    stationPosition: PAD_3.position,
    stationRotationY: PAD_3.rotationY,
    locomotion: "stride",
    entityClass: "stylized-ai-robot",
    isHuman: false,
    r15RoboticOnly: true,
    drawCalls: 1,
    triangles: 1040,
    animations: ROBOT_ANIMATION_CLIPS,
    standingHeightM: 1.42,
    hoverClearanceM: 0,
    fallbackPrimaryColor: "#94a3b8",
    fallbackAccentColor: "#10b981",
  },
  {
    id: "librarian-l5",
    agentId: "librarian",
    displayName: "Librarian-L5",
    workforce: "operators",
    modelPath: "models/robots/librarian-l5.glb",
    archetype: "Floating Archive Obelisk-Droid",
    zoneStation: "Skill Forge, Knowledge Graph Chamber & Vault",
    deskPadIndex: 4,
    stationPosition: PAD_4.position,
    stationRotationY: PAD_4.rotationY,
    locomotion: "hover",
    entityClass: "stylized-ai-robot",
    isHuman: false,
    r15RoboticOnly: true,
    drawCalls: 1,
    triangles: 782,
    animations: ROBOT_ANIMATION_CLIPS,
    standingHeightM: 1.62,
    hoverClearanceM: 0.68,
    fallbackPrimaryColor: "#78350f",
    fallbackAccentColor: "#eab308",
  },
] as const;

export const HERO_CREW_BY_ID: Readonly<Record<HeroRobotId, HeroRobotDefinition>> = {
  "jarvis-prime": HERO_CREW[0],
  "opus-01": HERO_CREW[1],
  "gemini-scout": HERO_CREW[2],
  "sonnet-unit": HERO_CREW[3],
  "librarian-l5": HERO_CREW[4],
};

/** Resolve a repo/public-relative GLB path against Vite BASE_URL (defaults to "/"). */
export function resolveHeroRobotUrl(modelPath: string, baseUrl = "/"): string {
  const cleanBase = baseUrl.endsWith("/") ? baseUrl : `${baseUrl}/`;
  const cleanPath = modelPath.replace(/^\/+/, "");
  return `${cleanBase}${cleanPath}`;
}

/** Find the hero robot matching a telemetry agent entry (ignores sub-agents with non-null parent). */
export function findHeroRobotForEvent(
  event: Pick<RawTelemetryEvent, "id" | "robot" | "parent">,
  crew: readonly HeroRobotDefinition[] = HERO_CREW,
): HeroRobotDefinition | null {
  if (event.parent != null) {
    return null;
  }
  const normalizedId = event.id.trim().toLowerCase();
  const normalizedRobot = typeof event.robot === "string" ? event.robot.trim().toLowerCase() : "";

  for (const hero of crew) {
    if (hero.agentId === normalizedId || hero.id === normalizedId) {
      return hero;
    }
  }
  if (normalizedRobot.length > 0) {
    for (const hero of crew) {
      if (hero.displayName.toLowerCase() === normalizedRobot) {
        return hero;
      }
    }
  }
  return null;
}

/**
 * Verify AGENTS.md R14 (<= 5 total draw calls, <= 1 per hero robot) and R15 (non-human robots only).
 */
export function verifyHeroCrewBudget(
  crew: readonly HeroRobotDefinition[] = HERO_CREW,
): HeroCrewBudgetReport {
  const violations: string[] = [];
  let totalDrawCalls = 0;
  let totalTriangles = 0;
  let allRoboticOnly = true;

  for (const robot of crew) {
    totalDrawCalls += robot.drawCalls;
    totalTriangles += robot.triangles;

    if (robot.isHuman !== false || robot.r15RoboticOnly !== true || robot.entityClass !== "stylized-ai-robot") {
      allRoboticOnly = false;
      violations.push(`${robot.id}: violates AGENTS.md R15 non-human robotic-only requirement`);
    }
    if (robot.drawCalls > HERO_ROBOT_MAX_DRAW_CALLS) {
      violations.push(
        `${robot.id}: drawCalls=${robot.drawCalls} exceeds per-robot cap ${HERO_ROBOT_MAX_DRAW_CALLS}`,
      );
    }
    if (robot.triangles > HERO_ROBOT_MAX_TRIANGLES) {
      violations.push(
        `${robot.id}: triangles=${robot.triangles} exceeds per-robot cap ${HERO_ROBOT_MAX_TRIANGLES}`,
      );
    }
    if (!robot.modelPath.startsWith("models/robots/") || !robot.modelPath.endsWith(".glb")) {
      violations.push(`${robot.id}: modelPath must point to models/robots/<id>.glb`);
    }
  }

  if (totalDrawCalls > HERO_CREW_DRAW_CALL_BUDGET) {
    violations.push(
      `totalDrawCalls=${totalDrawCalls} exceeds hero crew budget ${HERO_CREW_DRAW_CALL_BUDGET} (AGENTS.md R14)`,
    );
  }

  return {
    ok: violations.length === 0,
    robotCount: crew.length,
    totalDrawCalls,
    maxDrawCalls: HERO_CREW_DRAW_CALL_BUDGET,
    totalTriangles,
    allRoboticOnly,
    violations,
  };
}

/**
 * Join incoming board + OpenJarvis telemetry onto the 5 Hero Robots while strictly honoring
 * the visibility boundary (`public` strips all private task titles/notes/paths; `owner` preserves tasks).
 */
export function resolveHeroCrewRuntimeStates(
  telemetry?: AgentTelemetry | readonly RawTelemetryEvent[] | null,
  visibilityMode: VisibilityModeInput = "public",
  crew: readonly HeroRobotDefinition[] = HERO_CREW,
): HeroRobotRuntimeState[] {
  const mode: VisibilityMode = normalizeVisibilityMode(visibilityMode);

  let rawEvents: readonly RawTelemetryEvent[];
  if (!telemetry) {
    rawEvents = [];
  } else if (Array.isArray(telemetry)) {
    rawEvents = mode === "public" ? sanitizeTelemetryForPublic(telemetry) : telemetry;
  } else {
    const doc = telemetry as AgentTelemetry;
    const effectiveDoc = mode === "public" ? sanitizeTelemetryForPublic(doc) : doc;
    rawEvents = effectiveDoc.agents;
  }

  const matchedByHeroId = new Map<HeroRobotId, RawTelemetryEvent>();
  for (const event of rawEvents) {
    const hero = findHeroRobotForEvent(event, crew);
    if (hero && !matchedByHeroId.has(hero.id)) {
      matchedByHeroId.set(hero.id, event);
    }
  }

  return crew.map((robot) => {
    const matched = matchedByHeroId.get(robot.id);
    if (!matched) {
      const idleVisual = getTelemetryVisual("idle");
      return {
        robot,
        state: "idle",
        clip: idleVisual.clip,
        visual: idleVisual,
        badge: idleVisual.publicBadge,
        taskLabel: null,
        fuelUsed: 0,
        fuelBudget: null,
        fuelRatio: null,
        harnessVersion: null,
        visibilityMode: mode,
        showTaskDetails: mode === "owner",
      };
    }

    const display = resolveAgentDisplayState(matched, mode);
    const fuelUsed =
      typeof matched.fuel?.used === "number" && Number.isFinite(matched.fuel.used) && matched.fuel.used >= 0
        ? Math.floor(matched.fuel.used)
        : 0;
    const fuelBudget =
      typeof matched.fuel?.budget === "number" &&
      Number.isFinite(matched.fuel.budget) &&
      matched.fuel.budget >= 0
        ? Math.floor(matched.fuel.budget)
        : null;
    const fuelRatio =
      fuelBudget !== null && fuelBudget > 0 ? Math.min(1, Math.max(0, fuelUsed / fuelBudget)) : null;
    const harnessVersion =
      typeof matched.harness_version === "number" &&
      Number.isInteger(matched.harness_version) &&
      matched.harness_version >= 1
        ? matched.harness_version
        : null;

    return {
      robot,
      state: display.state,
      clip: display.clip,
      visual: display.visual,
      badge: display.badge,
      taskLabel: display.taskLabel,
      fuelUsed,
      fuelBudget,
      fuelRatio,
      harnessVersion,
      visibilityMode: mode,
      showTaskDetails: display.showTaskDetails,
    };
  });
}

/** Build a schema-valid sdt.agent-telemetry/1 fixture covering all 5 Hero Robots. */
export function createDefaultHeroTelemetry(
  audience: TelemetryAudience = "public",
  updatedAt = "2026-12-01T12:00:00Z",
): AgentTelemetry {
  const defaultStates: Readonly<Record<HeroRobotId, AgentTelemetry["agents"][number]["state"]>> = {
    "jarvis-prime": "working",
    "opus-01": "reviewing",
    "gemini-scout": "done",
    "sonnet-unit": "idle",
    "librarian-l5": "paused",
  };

  const ownerTasks: Readonly<Record<HeroRobotId, string | null>> = {
    "jarvis-prime": "Morning briefing synthesis",
    "opus-01": "SDT-AVT-002: Robot crew runtime review",
    "gemini-scout": "SDT-BLD-001: Hero robot GLB verification",
    "sonnet-unit": null,
    "librarian-l5": "Vault graph nightly indexing",
  };

  return {
    schema: "sdt.agent-telemetry/1",
    audience,
    updated_at: updatedAt,
    agents: HERO_CREW.map((hero) => ({
      id: hero.agentId,
      robot: hero.displayName,
      workforce: hero.workforce,
      state: defaultStates[hero.id],
      task: audience === "owner" ? ownerTasks[hero.id] : null,
      parent: null,
      fuel: {
        used: hero.workforce === "builders" ? 1850 : 920,
        budget: 50000,
      },
      harness_version: 1,
    })),
  };
}
