// Pure TypeScript domain model for the upgraded Command Nexus (Z1) central hub (SDT-WLD-002).
// Zero Three.js or React imports (AGENTS.md R13); strictly public facts only (AGENTS.md R16).
import type { Biography } from "../../../../../../packages/world-data/generated/ts/biography";
import type { RepoList } from "../../../../../../packages/world-data/generated/ts/repo-list";
import biographyJson from "../../../../../../packages/world-data/biography/biography.json";
import reposJson from "../../../../../../packages/world-data/repos/repos.json";
import { CORE, DESK_PADS, PLAZA_RADIUS, SPAWN, type Circle } from "../../../domain/layout";
import { HERO_CREW, type HeroRobotId } from "../../agents/heroCrew";

export type Vec3 = readonly [number, number, number];

export const defaultNexusBiography = biographyJson as unknown as Biography;
export const defaultNexusRepoList = reposJson as unknown as RepoList;

/** Strict R14 instanced draw-call ceiling for the entire Command Nexus upgrade. */
export const NEXUS_MAX_DRAW_CALLS = 5;

/** Plaza ring layout constants (all strictly inside PLAZA_RADIUS = 18m). */
export const KPI_RING_RADIUS = 5.4;
export const KPI_PILLAR_RADIUS = 0.65;
export const KPI_PILLAR_HEIGHT = 2.65;
export const KPI_SCREEN_HEIGHT = 2.35;

export const PORTAL_RING_RADIUS = 16;
export const PORTAL_FOOTPRINT_RADIUS = 1.45;
export const PORTAL_ARCH_CENTER_Y = 2.15;

export const SPAWN_CLEARANCE_RADIUS = 2.0;

export const KPI_METRIC_IDS = [
  "public-repos",
  "flagship-labs",
  "active-agent-crew",
  "current-role-focus",
] as const;

export type KpiMetricId = (typeof KPI_METRIC_IDS)[number];

export interface NexusKpiPillar {
  readonly id: KpiMetricId;
  readonly index: number;
  readonly title: string;
  readonly value: string;
  readonly numericValue: number | null;
  readonly subtitle: string;
  readonly detail: string;
  readonly angle: number;
  readonly position: Vec3;
  readonly screenPosition: Vec3;
  readonly yaw: number;
  readonly footprintRadius: number;
  readonly accentColor: string;
}

export const NEXUS_PORTAL_IDS = [
  "z2-odyssey",
  "z3-archipelago",
  "z4-forge",
  "z5-horizon",
  "z6-chrono-mirror",
  "z7-agent-office",
] as const;

export type NexusPortalId = (typeof NEXUS_PORTAL_IDS)[number];

export interface NexusPortalBeacon {
  readonly id: NexusPortalId;
  readonly index: number;
  readonly zoneCode: "Z2" | "Z3" | "Z4" | "Z5" | "Z6" | "Z7";
  readonly label: string;
  readonly subtitle: string;
  readonly angle: number;
  readonly position: Vec3;
  readonly archCenter: Vec3;
  readonly yaw: number;
  readonly footprintRadius: number;
  readonly accentColor: string;
  readonly targetPosition: Vec3;
  readonly targetHeading: number;
  readonly fastTravelReady: true;
}

export interface OrbitalRingSpec {
  readonly id: string;
  readonly index: number;
  readonly radius: number;
  readonly tubeRadius: number;
  readonly baseY: number;
  readonly tiltX: number;
  readonly tiltZ: number;
  readonly spinSpeed: number;
  readonly wobbleAmplitude: number;
  readonly accentColor: string;
}

export interface JarvisCoreAnchor {
  readonly id: "jarvis-prime-core";
  readonly label: string;
  readonly position: Vec3;
  readonly radius: number;
  readonly topY: number;
  readonly crystalCenterY: number;
  readonly orbitalRings: readonly OrbitalRingSpec[];
}

export interface HeroDeskPadAnchor {
  readonly padIndex: number;
  readonly robotId: HeroRobotId;
  readonly agentId: string;
  readonly displayName: string;
  readonly archetype: string;
  readonly r15RoboticOnly: true;
  readonly isHuman: false;
  readonly pad: Circle;
  readonly position: Vec3;
  readonly consolePosition: Vec3;
  readonly robotStationPosition: Vec3;
  readonly yaw: number;
  readonly accentColor: string;
}

export interface NexusDrawCallItem {
  readonly id: string;
  readonly kind: "instanced-mesh";
  readonly instanceCount: number;
  readonly drawCalls: 1;
  readonly notes: string;
}

export interface NexusDrawCallBudgetReport {
  readonly ok: boolean;
  readonly totalDrawCalls: number;
  readonly maxDrawCalls: number;
  readonly allInstanced: boolean;
  readonly totalInstances: number;
  readonly items: readonly NexusDrawCallItem[];
  readonly violations: readonly string[];
}

export interface NexusLayoutValidationResult {
  readonly ok: boolean;
  readonly violations: readonly string[];
}

export interface NexusPrivacyCheckResult {
  readonly ok: boolean;
  readonly violations: readonly string[];
}

export interface CommandNexusInput {
  readonly biography?: Biography;
  readonly repoList?: RepoList;
  readonly activeAgentCount?: number;
}

export interface CommandNexusModel {
  readonly zoneId: "z1-nexus";
  readonly zoneName: "Command Nexus";
  readonly plazaRadius: number;
  readonly spawn: Readonly<{ x: number; z: number; heading: number }>;
  readonly kpiPillars: readonly NexusKpiPillar[];
  readonly portals: readonly NexusPortalBeacon[];
  readonly jarvisCore: JarvisCoreAnchor;
  readonly deskAnchors: readonly HeroDeskPadAnchor[];
  readonly drawCallBudget: NexusDrawCallBudgetReport;
}

export interface OrbitalRingTransform {
  readonly y: number;
  readonly rotX: number;
  readonly rotY: number;
  readonly rotZ: number;
  readonly scale: number;
}

export interface KpiScreenPulse {
  readonly offsetY: number;
  readonly scalePulse: number;
}

export interface PortalBeaconPulse {
  readonly scale: number;
  readonly hoverLiftY: number;
}

const PEER_REPO_RE = /^peer-collab-\d+$/;

const FORBIDDEN_FIELD_NAMES = new Set([
  "email",
  "emails",
  "phone",
  "phonenumber",
  "mobile",
  "address",
  "street",
  "ssn",
  "passport",
  "secret",
  "secrets",
  "apikey",
  "token",
  "password",
  "credential",
  "credentials",
  "vault",
  "privatenotes",
  "personalnotes",
  "privatetask",
]);

const EMAIL_RE =
  /(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]{1,64}@(?:[A-Za-z0-9-]{1,63}\.)+[A-Za-z]{2,24}(?![A-Za-z0-9-])/;
const PHONE_RE = /(?<![\w+/=.-])(?:\+[1-9]\d{0,2}[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?![\d-])/;
const LOCAL_PATH_RE =
  /(?<![A-Za-z0-9])[A-Za-z]:(?:\\|\/)(?:Users|Documents and Settings|Desktop|Documents|Downloads)(?:\\|\/)/i;
const PRIVATE_PATH_RE = new RegExp(
  [
    ["private", "vault"].join("_"),
    ["private", "inputs"].join("_"),
    ["example", "code"].join("_"),
    ["00", "inbox"].join("-"),
    `[\\\\/]${"daily"}[\\\\/]`,
    `[\\\\/]${"people"}[\\\\/]`,
  ].join("|"),
  "i",
);

function round2(v: number): number {
  const r = Math.round(v * 100) / 100;
  return r === 0 ? 0 : r;
}

function round3(v: number): number {
  const r = Math.round(v * 1000) / 1000;
  return r === 0 ? 0 : r;
}

function polarOnPlaza(radius: number, angle: number): { x: number; z: number } {
  return {
    x: round2(Math.cos(angle) * radius),
    z: round2(Math.sin(angle) * radius),
  };
}

function deriveCurrentFocus(biography: Biography): {
  shortValue: string;
  subtitle: string;
  detail: string;
} {
  const headline = biography.person.headline.trim() || "AI & Forward-Deployed Engineer";
  const location = biography.person.location?.trim() ?? null;
  const activeRole = biography.experience.find((entry) => entry.end === null) ?? biography.experience[0];
  const mscEntry = biography.education.find((entry) => entry.era === "msc");

  const shortValue = headline.includes("Forward-Deployed") ? "AI & FDE" : headline.slice(0, 18);
  const subtitle = location ? `${headline} · ${location}` : headline;

  const detailParts: string[] = [];
  if (activeRole) {
    detailParts.push(`${activeRole.role} · ${activeRole.organisation}`);
  }
  if (mscEntry) {
    const degreeLabel = mscEntry.field ? `${mscEntry.degree} (${mscEntry.field})` : mscEntry.degree;
    detailParts.push(`${degreeLabel} · ${mscEntry.institution}`);
  }

  return {
    shortValue,
    subtitle,
    detail: detailParts.length > 0 ? detailParts.join(" | ") : subtitle,
  };
}

/**
 * Compute the 4 deterministic holographic KPI dashboard pillars around the inner plaza ring (r = 5.4m).
 * Symmetrically frames the central Jarvis Prime energy core with > 3.7m clearance from DESK_PADS and > 9m from SPAWN.
 */
export function buildNexusKpiPillars(
  biography: Biography = defaultNexusBiography,
  repoList: RepoList = defaultNexusRepoList,
  activeAgentCount: number = HERO_CREW.length,
): readonly NexusKpiPillar[] {
  const publicRepos = repoList.repos.filter((repo) => repo.visibility === "public");
  const originalCount = publicRepos.filter((repo) => repo.kind === "original").length;
  const forkCount = publicRepos.length - originalCount;

  const flagshipRepos = publicRepos.filter(
    (repo) => repo.flagship && !PEER_REPO_RE.test(repo.name),
  );

  const safeCrewCount =
    Number.isFinite(activeAgentCount) && activeAgentCount >= 0
      ? Math.floor(activeAgentCount)
      : HERO_CREW.length;

  const focus = deriveCurrentFocus(biography);

  const specs: readonly {
    readonly id: KpiMetricId;
    readonly title: string;
    readonly value: string;
    readonly numericValue: number | null;
    readonly subtitle: string;
    readonly detail: string;
    readonly angle: number;
    readonly accentColor: string;
  }[] = [
    {
      id: "public-repos",
      title: "Public Repos",
      value: String(publicRepos.length),
      numericValue: publicRepos.length,
      subtitle: `${originalCount} Original · ${forkCount} Forks`,
      detail: `Synced public GitHub catalog (${publicRepos.length} repositories in orbital archipelago)`,
      angle: (3 * Math.PI) / 4, // Front-left framing spawn sightline
      accentColor: "#22d3ee",
    },
    {
      id: "flagship-labs",
      title: "Flagship Labs",
      value: String(flagshipRepos.length),
      numericValue: flagshipRepos.length,
      subtitle: "Interactive 3D Machine Rooms",
      detail: `${flagshipRepos.length} curated flagship architectures plus walkable Lite Labs`,
      angle: Math.PI / 4, // Front-right framing spawn sightline
      accentColor: "#f59e0b",
    },
    {
      id: "active-agent-crew",
      title: "Active Agent Crew",
      value: String(safeCrewCount),
      numericValue: safeCrewCount,
      subtitle: "Hero Robot Stations (R15)",
      detail: HERO_CREW.map((robot) => robot.displayName).join(" · "),
      angle: -Math.PI / 4, // Rear-right behind core
      accentColor: "#10b981",
    },
    {
      id: "current-role-focus",
      title: "Current Focus",
      value: focus.shortValue,
      numericValue: null,
      subtitle: focus.subtitle,
      detail: focus.detail,
      angle: (-3 * Math.PI) / 4, // Rear-left behind core
      accentColor: "#a78bfa",
    },
  ];

  return specs.map((spec, index) => {
    const { x, z } = polarOnPlaza(KPI_RING_RADIUS, spec.angle);
    // Face outward toward approaching visitors on the plaza walkway.
    const yaw = round3(Math.atan2(x, z));
    return {
      id: spec.id,
      index,
      title: spec.title,
      value: spec.value,
      numericValue: spec.numericValue,
      subtitle: spec.subtitle,
      detail: spec.detail,
      angle: round3(spec.angle),
      position: [x, 0, z],
      screenPosition: [x, KPI_SCREEN_HEIGHT, z],
      yaw,
      footprintRadius: KPI_PILLAR_RADIUS,
      accentColor: spec.accentColor,
    };
  });
}

/**
 * 6 Zone Portal beacons around the plaza rim (r = 16m).
 * Preserves exact coordinates of the 4 base PORTALS in domain/layout.ts and frames the south SPAWN arrival walkway.
 */
export function buildNexusPortalBeacons(): readonly NexusPortalBeacon[] {
  const portalSpecs: readonly {
    readonly id: NexusPortalId;
    readonly zoneCode: NexusPortalBeacon["zoneCode"];
    readonly label: string;
    readonly subtitle: string;
    readonly angle: number;
    readonly accentColor: string;
    readonly targetPosition: Vec3;
    readonly targetHeading: number;
  }[] = [
    {
      id: "z2-odyssey",
      zoneCode: "Z2",
      label: "Career Odyssey",
      subtitle: "Vijayawada -> Amrita -> NCI Dublin -> Industry & FDE Towers",
      angle: (3 * Math.PI) / 4, // Matches layout.ts PORTALS[0]
      accentColor: "#f59e0b",
      targetPosition: [-36, 0, 36],
      targetHeading: round3((3 * Math.PI) / 4),
    },
    {
      id: "z3-archipelago",
      zoneCode: "Z3",
      label: "GitHub Archipelago",
      subtitle: "Orbital Repository Rings & Walk-Inside 3D Codebase Labs",
      angle: -Math.PI / 4, // Matches layout.ts PORTALS[1]
      accentColor: "#22d3ee",
      targetPosition: [30, 8, -30],
      targetHeading: round3(-Math.PI / 4),
    },
    {
      id: "z4-forge",
      zoneCode: "Z4",
      label: "Skill Forge",
      subtitle: "4-Pillar AI/FDE Constellation, Code Realm & XP Monuments",
      angle: 0, // Matches layout.ts PORTALS[2]
      accentColor: "#10b981",
      targetPosition: [44, 0, 0],
      targetHeading: round3(Math.PI / 2),
    },
    {
      id: "z5-horizon",
      zoneCode: "Z5",
      label: "Future Horizon",
      subtitle: "6-Month, 1-Year & 3-Year Goal Spires and Sky Checkpoints",
      angle: -Math.PI / 2, // Matches layout.ts PORTALS[3]
      accentColor: "#a78bfa",
      targetPosition: [0, 4, -52],
      targetHeading: round3(Math.PI),
    },
    {
      id: "z6-chrono-mirror",
      zoneCode: "Z6",
      label: "Chrono Mirror",
      subtitle: "3-Branch Self-Simulation Chamber & Public Scenario Sandbox",
      angle: Math.PI, // West rim, symmetric with Skill Forge
      accentColor: "#38bdf8",
      targetPosition: [-44, 0, 0],
      targetHeading: round3(-Math.PI / 2),
    },
    {
      id: "z7-agent-office",
      zoneCode: "Z7",
      label: "Agent Office",
      subtitle: "Builder Deck, Operator Floor & Live Robot Workforce Desks",
      angle: Math.PI / 4, // South-East rim, framing Spawn with Career Odyssey
      accentColor: "#fb7185",
      targetPosition: [36, 0, 36],
      targetHeading: round3(Math.PI / 4),
    },
  ];

  return portalSpecs.map((spec, index) => {
    const { x, z } = polarOnPlaza(PORTAL_RING_RADIUS, spec.angle);
    const yaw = round3(Math.atan2(x, z));
    return {
      id: spec.id,
      index,
      zoneCode: spec.zoneCode,
      label: spec.label,
      subtitle: spec.subtitle,
      angle: round3(spec.angle),
      position: [x, 0, z],
      archCenter: [x, PORTAL_ARCH_CENTER_Y, z],
      yaw,
      footprintRadius: PORTAL_FOOTPRINT_RADIUS,
      accentColor: spec.accentColor,
      targetPosition: spec.targetPosition,
      targetHeading: spec.targetHeading,
      fastTravelReady: true,
    };
  });
}

/**
 * Central Jarvis Prime energy core anchor matching layout.ts CORE with 3 instanced orbital rings.
 */
export function buildJarvisCoreAnchor(): JarvisCoreAnchor {
  return {
    id: "jarvis-prime-core",
    label: "Jarvis Prime Energy Core",
    position: [CORE.x, 0, CORE.z],
    radius: CORE.r,
    topY: CORE.top,
    crystalCenterY: 3.4,
    orbitalRings: [
      {
        id: "core-inner-halo",
        index: 0,
        radius: 1.55,
        tubeRadius: 0.055,
        baseY: 3.4,
        tiltX: round3(Math.PI / 2),
        tiltZ: 0.28,
        spinSpeed: 0.72,
        wobbleAmplitude: 0.14,
        accentColor: "#67e8f9",
      },
      {
        id: "core-equatorial-ring",
        index: 1,
        radius: 2.25,
        tubeRadius: 0.065,
        baseY: 3.4,
        tiltX: round3(Math.PI / 2 + 0.34),
        tiltZ: -0.22,
        spinSpeed: -0.48,
        wobbleAmplitude: 0.22,
        accentColor: "#38bdf8",
      },
      {
        id: "core-crown-orbital",
        index: 2,
        radius: 2.95,
        tubeRadius: 0.045,
        baseY: 4.15,
        tiltX: round3(Math.PI / 2 - 0.18),
        tiltZ: 0.12,
        spinSpeed: 0.31,
        wobbleAmplitude: 0.1,
        accentColor: "#a5f3fc",
      },
    ],
  };
}

/**
 * Five hero robot desk pad anchors matched 1:1 with domain/layout.ts DESK_PADS and agents/heroCrew.ts HERO_CREW.
 */
export function buildHeroDeskPadAnchors(): readonly HeroDeskPadAnchor[] {
  return DESK_PADS.map((pad, padIndex) => {
    const hero = HERO_CREW[padIndex] ?? HERO_CREW[0];
    const yaw = round3(Math.atan2(-pad.x, -pad.z));
    return {
      padIndex,
      robotId: hero.id,
      agentId: hero.agentId,
      displayName: hero.displayName,
      archetype: hero.archetype,
      r15RoboticOnly: true,
      isHuman: false,
      pad,
      position: [pad.x, 0, pad.z],
      consolePosition: [pad.x, pad.top, pad.z],
      robotStationPosition: hero.stationPosition,
      yaw,
      accentColor: hero.fallbackAccentColor,
    };
  });
}

export interface NexusDrawCallOptions {
  readonly kpiCount?: number;
  readonly portalCount?: number;
  readonly deskPadCount?: number;
  readonly orbitalRingCount?: number;
  readonly includeKpiColumns?: boolean;
  readonly includeKpiScreens?: boolean;
  readonly includePortalArches?: boolean;
  readonly includeDeskAnchors?: boolean;
  readonly includeOrbitalCore?: boolean;
}

/**
 * Pure R14 draw-call budget estimator asserting strictly <= 5 instanced draw calls for the upgraded Command Nexus.
 */
export function estimateNexusDrawCalls(
  options: NexusDrawCallOptions = {},
): NexusDrawCallBudgetReport {
  const kpiCount = options.kpiCount ?? KPI_METRIC_IDS.length;
  const portalCount = options.portalCount ?? NEXUS_PORTAL_IDS.length;
  const deskPadCount = options.deskPadCount ?? DESK_PADS.length;
  const orbitalRingCount = options.orbitalRingCount ?? 3;

  const items: NexusDrawCallItem[] = [];

  if (options.includeKpiColumns !== false && kpiCount > 0) {
    items.push({
      id: "nexus-kpi-columns",
      kind: "instanced-mesh",
      instanceCount: kpiCount,
      drawCalls: 1,
      notes: "Instanced holographic KPI terminal pedestals and vertical emitter columns",
    });
  }
  if (options.includeKpiScreens !== false && kpiCount > 0) {
    items.push({
      id: "nexus-kpi-screens",
      kind: "instanced-mesh",
      instanceCount: kpiCount,
      drawCalls: 1,
      notes: "Instanced translucent holographic KPI readout panels",
    });
  }
  if (options.includePortalArches !== false && portalCount > 0) {
    items.push({
      id: "nexus-portal-arches",
      kind: "instanced-mesh",
      instanceCount: portalCount,
      drawCalls: 1,
      notes: "Instanced glowing Zone Portal arches with pylons and base plinths",
    });
  }
  if (options.includeDeskAnchors !== false && deskPadCount > 0) {
    items.push({
      id: "nexus-desk-anchors",
      kind: "instanced-mesh",
      instanceCount: deskPadCount,
      drawCalls: 1,
      notes: "Instanced hero robot desk pad halo collars and holo-consoles",
    });
  }
  if (options.includeOrbitalCore !== false && orbitalRingCount > 0) {
    items.push({
      id: "nexus-orbital-core",
      kind: "instanced-mesh",
      instanceCount: orbitalRingCount,
      drawCalls: 1,
      notes: "Instanced central Jarvis Prime orbital energy rings",
    });
  }

  const totalDrawCalls = items.reduce((sum, item) => sum + item.drawCalls, 0);
  const totalInstances = items.reduce((sum, item) => sum + item.instanceCount, 0);
  const allInstanced = items.every((item) => item.kind === "instanced-mesh");
  const violations: string[] = [];

  if (totalDrawCalls > NEXUS_MAX_DRAW_CALLS) {
    violations.push(
      `Command Nexus draw calls (${totalDrawCalls}) exceed strict budget <= ${NEXUS_MAX_DRAW_CALLS} (AGENTS.md R14)`,
    );
  }
  if (!allInstanced) {
    violations.push("All Command Nexus upgrade geometry batches must use InstancedMesh");
  }

  return {
    ok: violations.length === 0,
    totalDrawCalls,
    maxDrawCalls: NEXUS_MAX_DRAW_CALLS,
    allInstanced,
    totalInstances,
    items,
    violations,
  };
}

/**
 * Build the complete deterministic Command Nexus (Z1) domain model from public world-data bundles.
 */
export function buildCommandNexusModel(input: CommandNexusInput = {}): CommandNexusModel {
  const biography = input.biography ?? defaultNexusBiography;
  const repoList = input.repoList ?? defaultNexusRepoList;
  const activeAgentCount = input.activeAgentCount ?? HERO_CREW.length;

  const kpiPillars = buildNexusKpiPillars(biography, repoList, activeAgentCount);
  const portals = buildNexusPortalBeacons();
  const jarvisCore = buildJarvisCoreAnchor();
  const deskAnchors = buildHeroDeskPadAnchors();
  const drawCallBudget = estimateNexusDrawCalls({
    kpiCount: kpiPillars.length,
    portalCount: portals.length,
    deskPadCount: deskAnchors.length,
    orbitalRingCount: jarvisCore.orbitalRings.length,
  });

  return {
    zoneId: "z1-nexus",
    zoneName: "Command Nexus",
    plazaRadius: PLAZA_RADIUS,
    spawn: SPAWN,
    kpiPillars,
    portals,
    jarvisCore,
    deskAnchors,
    drawCallBudget,
  };
}

/**
 * Spatial integrity validator verifying zero overlaps with SPAWN, CORE, DESK_PADS, or peer landmarks,
 * and verifying every Nexus element sits inside PLAZA_RADIUS.
 */
export function validateNexusLayout(model: CommandNexusModel): NexusLayoutValidationResult {
  const violations: string[] = [];

  const checkInsidePlaza = (label: string, pos: Vec3, r: number) => {
    const radial = Math.hypot(pos[0], pos[2]);
    if (radial + r > model.plazaRadius) {
      violations.push(`${label} exceeds plaza radius (${round2(radial + r)}m > ${model.plazaRadius}m)`);
    }
  };

  const checkClearOfSpawn = (label: string, pos: Vec3, r: number) => {
    const dist = Math.hypot(pos[0] - model.spawn.x, pos[2] - model.spawn.z);
    const minDist = SPAWN_CLEARANCE_RADIUS + r;
    if (dist <= minDist) {
      violations.push(`${label} overlaps SPAWN (dist=${round2(dist)}m <= ${round2(minDist)}m)`);
    }
  };

  const checkClearOfCore = (label: string, pos: Vec3, r: number) => {
    const dist = Math.hypot(pos[0] - CORE.x, pos[2] - CORE.z);
    const minDist = CORE.r + r + 0.5;
    if (dist <= minDist) {
      violations.push(`${label} overlaps CORE (dist=${round2(dist)}m <= ${round2(minDist)}m)`);
    }
  };

  const checkClearOfDesks = (label: string, pos: Vec3, r: number) => {
    for (let i = 0; i < DESK_PADS.length; i++) {
      const pad = DESK_PADS[i];
      const dist = Math.hypot(pos[0] - pad.x, pos[2] - pad.z);
      const minDist = pad.r + r + 0.5;
      if (dist <= minDist) {
        violations.push(`${label} overlaps DESK_PADS[${i}] (dist=${round2(dist)}m <= ${round2(minDist)}m)`);
      }
    }
  };

  for (const pillar of model.kpiPillars) {
    checkInsidePlaza(`kpi:${pillar.id}`, pillar.position, pillar.footprintRadius);
    checkClearOfSpawn(`kpi:${pillar.id}`, pillar.position, pillar.footprintRadius);
    checkClearOfCore(`kpi:${pillar.id}`, pillar.position, pillar.footprintRadius);
    checkClearOfDesks(`kpi:${pillar.id}`, pillar.position, pillar.footprintRadius);
  }

  for (const portal of model.portals) {
    checkInsidePlaza(`portal:${portal.id}`, portal.position, portal.footprintRadius);
    checkClearOfSpawn(`portal:${portal.id}`, portal.position, portal.footprintRadius);
    checkClearOfCore(`portal:${portal.id}`, portal.position, portal.footprintRadius);
    checkClearOfDesks(`portal:${portal.id}`, portal.position, portal.footprintRadius);

    const targetDist = Math.hypot(portal.targetPosition[0], portal.targetPosition[2]);
    if (targetDist <= model.plazaRadius) {
      violations.push(`portal:${portal.id} fast-travel target lies inside Nexus plaza (${round2(targetDist)}m)`);
    }
  }

  for (let i = 0; i < model.kpiPillars.length; i++) {
    for (let j = i + 1; j < model.kpiPillars.length; j++) {
      const a = model.kpiPillars[i];
      const b = model.kpiPillars[j];
      const dist = Math.hypot(a.position[0] - b.position[0], a.position[2] - b.position[2]);
      const minDist = a.footprintRadius + b.footprintRadius + 0.5;
      if (dist <= minDist) {
        violations.push(`kpi:${a.id} overlaps kpi:${b.id} (${round2(dist)}m)`);
      }
    }
    for (const portal of model.portals) {
      const a = model.kpiPillars[i];
      const dist = Math.hypot(a.position[0] - portal.position[0], a.position[2] - portal.position[2]);
      const minDist = a.footprintRadius + portal.footprintRadius + 0.5;
      if (dist <= minDist) {
        violations.push(`kpi:${a.id} overlaps portal:${portal.id} (${round2(dist)}m)`);
      }
    }
  }

  for (let i = 0; i < model.portals.length; i++) {
    for (let j = i + 1; j < model.portals.length; j++) {
      const a = model.portals[i];
      const b = model.portals[j];
      const dist = Math.hypot(a.position[0] - b.position[0], a.position[2] - b.position[2]);
      const minDist = a.footprintRadius + b.footprintRadius + 0.5;
      if (dist <= minDist) {
        violations.push(`portal:${a.id} overlaps portal:${b.id} (${round2(dist)}m)`);
      }
    }
  }

  if (model.deskAnchors.length !== DESK_PADS.length) {
    violations.push(`deskAnchors length (${model.deskAnchors.length}) !== DESK_PADS.length (${DESK_PADS.length})`);
  } else {
    for (let i = 0; i < DESK_PADS.length; i++) {
      const anchor = model.deskAnchors[i];
      const pad = DESK_PADS[i];
      if (anchor.position[0] !== pad.x || anchor.position[2] !== pad.z) {
        violations.push(`deskAnchors[${i}] does not match DESK_PADS[${i}] coordinates`);
      }
      if (!anchor.r15RoboticOnly || anchor.isHuman !== false) {
        violations.push(`deskAnchors[${i}] violates AGENTS.md R15 robotic-only rule`);
      }
    }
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
 * Pure deterministic animation solver for each central Jarvis Prime orbital energy ring (R13).
 */
export function computeOrbitalRingTransform(
  ring: OrbitalRingSpec,
  simTime: number,
): OrbitalRingTransform {
  const t = Number.isFinite(simTime) ? simTime : 0;
  const phase = t * ring.spinSpeed + ring.index * 1.15;
  return {
    y: ring.baseY + Math.sin(t * 1.15 + ring.index * 1.4) * 0.14,
    rotX: ring.tiltX + Math.sin(t * 0.55 + ring.index) * ring.wobbleAmplitude,
    rotY: phase * 0.65,
    rotZ: ring.tiltZ + phase,
    scale: 1 + Math.sin(t * 1.6 + ring.index * 0.9) * 0.02,
  };
}

/**
 * Pure deterministic hover/pulse solver for holographic KPI readout panels (R13).
 */
export function computeKpiScreenPulse(index: number, simTime: number): KpiScreenPulse {
  const t = Number.isFinite(simTime) ? simTime : 0;
  return {
    offsetY: Math.sin(t * 1.5 + index * 1.35) * 0.08,
    scalePulse: 1 + Math.sin(t * 2.1 + index * 0.95) * 0.025,
  };
}

/**
 * Pure deterministic pulse solver for interactive Zone Portal arches (R13).
 */
export function computePortalBeaconPulse(
  index: number,
  simTime: number,
  isHighlighted: boolean,
): PortalBeaconPulse {
  const t = Number.isFinite(simTime) ? simTime : 0;
  const basePulse = Math.sin(t * 1.8 + index * 1.05) * 0.025;
  return {
    scale: (isHighlighted ? 1.07 : 1.0) + basePulse,
    hoverLiftY: isHighlighted ? 0.12 : 0,
  };
}

/**
 * Recursively verify that the Command Nexus model contains zero private fields, emails,
 * phone numbers, local filesystem paths, or private vault strings (AGENTS.md R16/R21).
 */
export function verifyNexusPublicOnly(value: unknown): NexusPrivacyCheckResult {
  const violations: string[] = [];

  function walk(node: unknown, path: string): void {
    if (node === null || node === undefined) return;
    if (typeof node === "string") {
      if (EMAIL_RE.test(node)) violations.push(`email-like value at ${path}`);
      if (PHONE_RE.test(node)) violations.push(`phone-like value at ${path}`);
      if (LOCAL_PATH_RE.test(node)) violations.push(`local-path value at ${path}`);
      if (PRIVATE_PATH_RE.test(node)) violations.push(`private-path value at ${path}`);
      return;
    }
    if (Array.isArray(node)) {
      for (let i = 0; i < node.length; i++) {
        walk(node[i], `${path}[${i}]`);
      }
      return;
    }
    if (typeof node === "object") {
      for (const [key, val] of Object.entries(node as Record<string, unknown>)) {
        const normalizedKey = key.toLowerCase().replace(/[^a-z0-9]/g, "");
        if (FORBIDDEN_FIELD_NAMES.has(normalizedKey)) {
          violations.push(`forbidden field "${key}" at ${path}`);
        }
        walk(val, path ? `${path}.${key}` : key);
      }
    }
  }

  walk(value, "");
  return { ok: violations.length === 0, violations };
}
