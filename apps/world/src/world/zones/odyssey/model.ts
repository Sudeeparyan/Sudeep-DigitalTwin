// Pure TypeScript domain model for Zone 2: Career Odyssey (SDT-WLD-003, AGENTS.md R13/R14/R19).
// Zero Three.js or DOM imports: derives the 5-era chronological skyway, deterministic 3D transforms,
// XP badges, interactive kiosk metadata, and instanced draw-call budget directly from biography.json.
import type { Biography } from "../../../../../../packages/world-data/generated/ts/biography";
import biographyJson from "../../../../../../packages/world-data/biography/biography.json";

export type OdysseyBiography = Biography;

export const defaultOdysseyBiography = biographyJson as unknown as Biography;

/** World anchor for the start of the Career Odyssey skyway in the NW (-x, +z) sector. */
export const ODYSSEY_ANCHOR = Object.freeze({ x: -24, y: 0, z: 24 });

/** Maximum allowed instanced draw calls for the entire Career Odyssey zone (AGENTS.md R14). */
export const MAX_ODYSSEY_DRAW_CALLS = 5;

/** Command Nexus clearance and outer world bounds (matching domain/layout.ts constants). */
export const ODYSSEY_MIN_RADIAL_DISTANCE = 18;
export const ODYSSEY_MAX_RADIAL_DISTANCE = 170;

export type EraSlug = "sri-chaitanya" | "amrita" | "soliton" | "nci-dublin" | "fde-labs";
export type EraKey = "school" | "btech" | "industry" | "msc" | "fde";
export type XpTier = "foundation" | "builder" | "engineer" | "researcher" | "architect";
export type MilestoneKind = "education" | "experience" | "capstone";

export interface Vec3 {
  readonly x: number;
  readonly y: number;
  readonly z: number;
}

export interface XpBadge {
  readonly code: string;
  readonly tier: XpTier;
  readonly xp: number;
  readonly cumulativeXp: number;
  readonly label: string;
  readonly colorHex: string;
}

export interface OdysseyProjectRef {
  readonly id: string;
  readonly title: string;
  readonly summary: string;
  readonly tech: readonly string[];
  readonly repo: string | null;
  readonly url: string | null;
}

export interface OdysseyDeckSlab {
  readonly id: string;
  readonly eraSlug: EraSlug;
  readonly kind: "plaza" | "step";
  readonly milestoneId: string | null;
  readonly arcDistance: number;
  readonly position: Vec3;
  readonly yaw: number;
  readonly width: number;
  readonly depth: number;
  readonly thickness: number;
  readonly colorHex: string;
}

export interface OdysseyArchTransform {
  readonly id: string;
  readonly milestoneId: string;
  readonly eraSlug: EraSlug;
  readonly position: Vec3;
  readonly yaw: number;
  readonly scale: number;
  readonly archHeight: number;
  readonly colorHex: string;
}

export interface OdysseyBeaconOrb {
  readonly id: string;
  readonly milestoneId: string;
  readonly eraSlug: EraSlug;
  readonly position: Vec3;
  readonly radius: number;
  readonly phaseOffset: number;
  readonly colorHex: string;
}

export interface OdysseyProgressionSegment {
  readonly id: string;
  readonly fromDeckId: string;
  readonly toDeckId: string;
  readonly eraSlug: EraSlug;
  readonly from: Vec3;
  readonly to: Vec3;
  readonly midpoint: Vec3;
  readonly direction: Vec3;
  readonly length: number;
  readonly colorHex: string;
}

export interface OdysseyKioskTransform {
  readonly id: string;
  readonly milestoneId: string;
  readonly eraSlug: EraSlug;
  readonly position: Vec3;
  readonly yaw: number;
  readonly colorHex: string;
}

export interface OdysseyMilestone {
  readonly id: string;
  readonly order: number;
  readonly eraSlug: EraSlug;
  readonly eraOrder: number;
  readonly kind: MilestoneKind;
  readonly isEraKeystone: boolean;
  readonly organisation: string;
  readonly title: string;
  readonly start: string;
  readonly end: string | null;
  readonly period: string;
  readonly chronoValue: number;
  readonly location: string | null;
  readonly highlights: readonly string[];
  readonly skills: readonly string[];
  readonly arcDistance: number;
  readonly position: Vec3;
  readonly yaw: number;
  readonly footprintRadius: number;
  readonly xpBadge: XpBadge;
  readonly accentColor: string;
}

export interface OdysseyEra {
  readonly id: string;
  readonly slug: EraSlug;
  readonly eraKey: EraKey;
  readonly order: number;
  readonly title: string;
  readonly subtitle: string;
  readonly period: string;
  readonly location: string | null;
  readonly summary: string;
  readonly accentColor: string;
  readonly deckColor: string;
  readonly centerPosition: Vec3;
  readonly xpBadge: XpBadge;
  readonly milestones: readonly OdysseyMilestone[];
  readonly projects: readonly OdysseyProjectRef[];
}

export interface OdysseyDrawCallLayer {
  readonly name: "decks" | "arches" | "beacons" | "progressionLine" | "kiosks";
  readonly drawCalls: number;
  readonly instances: number;
}

export interface OdysseyDrawCallBudget {
  readonly maxDrawCalls: number;
  readonly totalDrawCalls: number;
  readonly totalInstances: number;
  readonly withinBudget: boolean;
  readonly layers: readonly OdysseyDrawCallLayer[];
}

export interface OdysseySkillSummary {
  readonly group: string;
  readonly items: readonly string[];
}

export interface OdysseyCertificationSummary {
  readonly id: string;
  readonly name: string;
  readonly issuer: string;
  readonly url: string | null;
}

export interface CareerOdysseyModel {
  readonly personName: string;
  readonly headline: string;
  readonly location: string | null;
  readonly anchor: Vec3;
  readonly eras: readonly OdysseyEra[];
  readonly milestones: readonly OdysseyMilestone[];
  readonly decks: readonly OdysseyDeckSlab[];
  readonly arches: readonly OdysseyArchTransform[];
  readonly beacons: readonly OdysseyBeaconOrb[];
  readonly progressionSegments: readonly OdysseyProgressionSegment[];
  readonly kiosks: readonly OdysseyKioskTransform[];
  readonly skillGroups: readonly OdysseySkillSummary[];
  readonly certifications: readonly OdysseyCertificationSummary[];
  readonly totalXp: number;
  readonly drawCallBudget: OdysseyDrawCallBudget;
}

export interface SkywayOverlapReport {
  readonly ok: boolean;
  readonly violations: readonly string[];
  readonly minMilestoneDistance: number;
  readonly minDeckGap: number;
}

export interface OdysseySelectionState {
  readonly selectedMilestoneId: string | null;
  readonly selectedEraSlug: EraSlug | null;
  readonly hoveredMilestoneId: string | null;
}

interface EraPalette {
  readonly accent: string;
  readonly deck: string;
  readonly tier: XpTier;
}

const ERA_PALETTES: Readonly<Record<EraSlug, EraPalette>> = {
  "sri-chaitanya": { accent: "#f59e0b", deck: "#3b2f1c", tier: "foundation" },
  amrita: { accent: "#10b981", deck: "#17352b", tier: "builder" },
  soliton: { accent: "#38bdf8", deck: "#162d3f", tier: "engineer" },
  "nci-dublin": { accent: "#a78bfa", deck: "#272044", tier: "researcher" },
  "fde-labs": { accent: "#f472b6", deck: "#3b1c32", tier: "architect" },
};

const AMRITA_EXP_IDS = new Set(["dr-narla-tatarao-thermal-power-station", "edureka"]);
const AMRITA_PROJECT_IDS = new Set([
  "self-driving-rover",
  "quadcopter",
  "s-cart-e-commerce-prototype",
  "s-movies-e-commerce-prototype",
  "weather-applications",
  "planner",
]);
const AI_PROJECT_IDS = new Set([
  "ai-academy",
  "ai-knowledge-base",
  "ai-notebook",
  "ai-solution-builder",
  "ai-finance",
]);

const MILESTONE_SPACING = 11.5;
const ERA_TRANSITION_BONUS = 2.0;
const PLAZA_WIDTH = 5.2;
const PLAZA_DEPTH = 3.8;
const PLAZA_THICKNESS = 0.42;
const STEP_WIDTH = 3.2;
const STEP_DEPTH = 2.0;
const STEP_THICKNESS = 0.28;
const SWAY_AMPLITUDE = 4.2;
const SWAY_FREQUENCY = 0.065;
const CLIMB_SLOPE = 0.145;
const BASE_ELEVATION = 0.6;

// Unit vectors for the NW (-x, +z) sector skyway heading away from Command Nexus (0, 0, 0).
const FORWARD_X = -Math.SQRT1_2;
const FORWARD_Z = Math.SQRT1_2;
const LATERAL_X = Math.SQRT1_2;
const LATERAL_Z = Math.SQRT1_2;

function round3(value: number): number {
  const r = Math.round(value * 1000) / 1000;
  return r === 0 ? 0 : r;
}

/** Parses YYYY or YYYY-MM into a monotonic numeric year value for deterministic sorting. */
export function parseChronoDate(dateStr: string): number {
  const parts = dateStr.split("-");
  const year = Number(parts[0]);
  const month = parts.length > 1 ? Number(parts[1]) : 1;
  if (!Number.isFinite(year)) return 0;
  const clampedMonth = Number.isFinite(month) ? Math.min(12, Math.max(1, month)) : 1;
  return round3(year + (clampedMonth - 1) / 12);
}

export function formatPeriod(start: string, end: string | null): string {
  return `${start}–${end ?? "Present"}`;
}

/** Deterministic skyway spine sampler anchored at ODYSSEY_ANCHOR (-24, 0, 24). */
export function sampleSkywaySpine(
  arcDistance: number,
  anchor: Vec3 = ODYSSEY_ANCHOR,
): { readonly position: Vec3; readonly yaw: number; readonly lateral: Vec3 } {
  const sway = Math.sin(arcDistance * SWAY_FREQUENCY) * SWAY_AMPLITUDE;
  const dSway = Math.cos(arcDistance * SWAY_FREQUENCY) * SWAY_AMPLITUDE * SWAY_FREQUENCY;

  const x = anchor.x + FORWARD_X * arcDistance + LATERAL_X * sway;
  const z = anchor.z + FORWARD_Z * arcDistance + LATERAL_Z * sway;
  const y = anchor.y + BASE_ELEVATION + arcDistance * CLIMB_SLOPE;

  const dx = FORWARD_X + LATERAL_X * dSway;
  const dz = FORWARD_Z + LATERAL_Z * dSway;
  const yaw = Math.atan2(dx, dz);

  // Horizontal right-hand perpendicular to the local tangent (dx, dz).
  const horizLen = Math.hypot(dx, dz) || 1;
  const latX = dz / horizLen;
  const latZ = -dx / horizLen;

  return {
    position: { x: round3(x), y: round3(y), z: round3(z) },
    yaw: round3(yaw),
    lateral: { x: round3(latX), y: 0, z: round3(latZ) },
  };
}

function tierLabel(tier: XpTier): string {
  switch (tier) {
    case "foundation":
      return "Foundation";
    case "builder":
      return "Builder";
    case "engineer":
      return "Engineer";
    case "researcher":
      return "Researcher";
    case "architect":
      return "Architect";
  }
}

interface RawMilestoneInput {
  readonly id: string;
  readonly eraSlug: EraSlug;
  readonly eraOrder: number;
  readonly kind: MilestoneKind;
  readonly organisation: string;
  readonly title: string;
  readonly start: string;
  readonly end: string | null;
  readonly location: string | null;
  readonly highlights: readonly string[];
  readonly skills: readonly string[];
  readonly fieldPresent?: boolean;
  readonly capstoneBonusXp?: number;
}

function computeMilestoneXp(input: RawMilestoneInput): number {
  if (input.kind === "education") {
    return 150 + input.highlights.length * 30 + (input.fieldPresent ? 40 : 0);
  }
  if (input.kind === "experience") {
    return 200 + input.highlights.length * 25 + input.skills.length * 15;
  }
  return 250 + (input.capstoneBonusXp ?? 0);
}

function toProjectRef(p: Biography["projects"][number]): OdysseyProjectRef {
  return {
    id: p.id,
    title: p.title,
    summary: p.summary,
    tech: [...p.tech],
    repo: p.repo,
    url: p.url,
  };
}

function derivePeriodFromMilestones(milestones: readonly { start: string; end: string | null }[]): string {
  if (milestones.length === 0) return "Present";
  const sortedStarts = [...milestones].sort(
    (a, b) => parseChronoDate(a.start) - parseChronoDate(b.start),
  );
  const firstStart = sortedStarts[0].start;
  if (milestones.some((m) => m.end === null)) {
    return `${firstStart}–Present`;
  }
  const sortedEnds = [...milestones].sort(
    (a, b) => parseChronoDate(b.end ?? b.start) - parseChronoDate(a.end ?? a.start),
  );
  return `${firstStart}–${sortedEnds[0].end ?? "Present"}`;
}

/**
 * Pure draw-call budget estimator for Career Odyssey.
 * Asserts the entire zone stays strictly <= 5 instanced draw calls (AGENTS.md R14).
 */
export function estimateOdysseyDrawCalls(counts: {
  readonly deckCount: number;
  readonly archCount: number;
  readonly beaconCount: number;
  readonly segmentCount: number;
  readonly kioskCount: number;
}): OdysseyDrawCallBudget {
  const layers: OdysseyDrawCallLayer[] = [
    { name: "decks", drawCalls: counts.deckCount > 0 ? 1 : 0, instances: counts.deckCount },
    { name: "arches", drawCalls: counts.archCount > 0 ? 1 : 0, instances: counts.archCount },
    { name: "beacons", drawCalls: counts.beaconCount > 0 ? 1 : 0, instances: counts.beaconCount },
    {
      name: "progressionLine",
      drawCalls: counts.segmentCount > 0 ? 1 : 0,
      instances: counts.segmentCount,
    },
    { name: "kiosks", drawCalls: counts.kioskCount > 0 ? 1 : 0, instances: counts.kioskCount },
  ];

  const totalDrawCalls = layers.reduce((sum, l) => sum + l.drawCalls, 0);
  const totalInstances = layers.reduce((sum, l) => sum + l.instances, 0);

  return {
    maxDrawCalls: MAX_ODYSSEY_DRAW_CALLS,
    totalDrawCalls,
    totalInstances,
    withinBudget: totalDrawCalls <= MAX_ODYSSEY_DRAW_CALLS,
    layers,
  };
}

/**
 * Pure domain builder transforming biography.json into the 5-era chronological Career Odyssey skyway.
 * Strictly factual (R19): every title, date, location, highlight, project, skill, and certification
 * originates directly from the input Biography contract.
 */
export function buildCareerOdysseyModel(
  biography: Biography = defaultOdysseyBiography,
  anchor: Vec3 = ODYSSEY_ANCHOR,
): CareerOdysseyModel {
  const schoolEdu = biography.education
    .filter((e) => e.era === "school")
    .sort((a, b) => parseChronoDate(a.start) - parseChronoDate(b.start) || a.id.localeCompare(b.id));

  const btechEdu = biography.education
    .filter((e) => e.era === "btech")
    .sort((a, b) => parseChronoDate(a.start) - parseChronoDate(b.start) || a.id.localeCompare(b.id));

  const mscEdu = biography.education
    .filter((e) => e.era === "msc")
    .sort((a, b) => parseChronoDate(a.start) - parseChronoDate(b.start) || a.id.localeCompare(b.id));

  const amritaExps = biography.experience
    .filter((e) => AMRITA_EXP_IDS.has(e.id))
    .sort((a, b) => parseChronoDate(a.start) - parseChronoDate(b.start) || a.id.localeCompare(b.id));

  const solitonExps = biography.experience
    .filter((e) => !AMRITA_EXP_IDS.has(e.id))
    .sort((a, b) => parseChronoDate(a.start) - parseChronoDate(b.start) || a.id.localeCompare(b.id));

  const totalSkillCount = biography.skill_groups.reduce((sum, g) => sum + g.items.length, 0);
  const aiProjects = biography.projects.filter((p) => AI_PROJECT_IDS.has(p.id)).map(toProjectRef);
  const amritaProjects = biography.projects
    .filter((p) => AMRITA_PROJECT_IDS.has(p.id))
    .map(toProjectRef);

  const fdeStart = mscEdu[0]?.start ?? solitonExps[0]?.start ?? "2025";
  const fdeSkills = biography.skill_groups.find((g) => g.group === "Artificial Intelligence")?.items ?? [];

  const rawByEra: Record<EraSlug, RawMilestoneInput[]> = {
    "sri-chaitanya": schoolEdu.map((e) => ({
      id: e.id,
      eraSlug: "sri-chaitanya",
      eraOrder: 1,
      kind: "education",
      organisation: e.institution,
      title: e.field ? `${e.degree} in ${e.field}` : e.degree,
      start: e.start,
      end: e.end,
      location: e.location,
      highlights: [...e.highlights],
      skills: [],
      fieldPresent: e.field !== null,
    })),
    amrita: [
      ...btechEdu.map<RawMilestoneInput>((e) => ({
        id: e.id,
        eraSlug: "amrita",
        eraOrder: 2,
        kind: "education",
        organisation: e.institution,
        title: e.field ? `${e.degree} in ${e.field}` : e.degree,
        start: e.start,
        end: e.end,
        location: e.location,
        highlights: [...e.highlights],
        skills: [],
        fieldPresent: e.field !== null,
      })),
      ...amritaExps.map<RawMilestoneInput>((e) => ({
        id: e.id,
        eraSlug: "amrita",
        eraOrder: 2,
        kind: "experience",
        organisation: e.organisation,
        title: e.role,
        start: e.start,
        end: e.end,
        location: e.location,
        highlights: [...e.highlights],
        skills: [...e.skills],
      })),
    ].sort((a, b) => parseChronoDate(a.start) - parseChronoDate(b.start) || a.id.localeCompare(b.id)),
    soliton: solitonExps.map((e) => ({
      id: e.id,
      eraSlug: "soliton",
      eraOrder: 3,
      kind: "experience",
      organisation: e.organisation,
      title: e.role,
      start: e.start,
      end: e.end,
      location: e.location,
      highlights: [...e.highlights],
      skills: [...e.skills],
    })),
    "nci-dublin": mscEdu.map((e) => ({
      id: e.id,
      eraSlug: "nci-dublin",
      eraOrder: 4,
      kind: "education",
      organisation: e.institution,
      title: e.field ? `${e.degree} in ${e.field}` : e.degree,
      start: e.start,
      end: e.end,
      location:
        e.location && biography.person.location && biography.person.location.includes(e.location)
          ? biography.person.location
          : e.location,
      highlights: [...e.highlights],
      skills: [],
      fieldPresent: e.field !== null,
    })),
    "fde-labs": [
      {
        id: "fde-builder-labs",
        eraSlug: "fde-labs",
        eraOrder: 5,
        kind: "capstone",
        organisation: biography.person.name,
        title: biography.person.headline,
        start: fdeStart,
        end: null,
        location: biography.person.location,
        highlights: [
          biography.person.summary,
          `${biography.projects.length} showcased projects · ${biography.certifications.length} certifications · ${totalSkillCount} skills across ${biography.skill_groups.length} domains`,
        ],
        skills: [...fdeSkills],
        capstoneBonusXp:
          aiProjects.length * 20 + biography.certifications.length * 10 + totalSkillCount * 5,
      },
    ],
  };

  const eraOrderSlugs: readonly EraSlug[] = [
    "sri-chaitanya",
    "amrita",
    "soliton",
    "nci-dublin",
    "fde-labs",
  ];

  // Flatten in strict chronological era order and assign skyway arc distances + transforms.
  const orderedRaw: RawMilestoneInput[] = eraOrderSlugs.flatMap((slug) => rawByEra[slug]);

  const milestones: OdysseyMilestone[] = [];
  const decks: OdysseyDeckSlab[] = [];
  const arches: OdysseyArchTransform[] = [];
  const beacons: OdysseyBeaconOrb[] = [];
  const kiosks: OdysseyKioskTransform[] = [];

  let cursorArc = 0;
  let cumulativeXp = 0;
  const seenEras = new Set<EraSlug>();

  orderedRaw.forEach((raw, idx) => {
    const isEraKeystone = !seenEras.has(raw.eraSlug);
    if (idx > 0) {
      cursorArc += MILESTONE_SPACING + (isEraKeystone ? ERA_TRANSITION_BONUS : 0);
    }
    seenEras.add(raw.eraSlug);

    const palette = ERA_PALETTES[raw.eraSlug];
    const sampled = sampleSkywaySpine(cursorArc, anchor);
    const xp = computeMilestoneXp(raw);
    cumulativeXp += xp;

    const xpBadge: XpBadge = {
      code: `XP-${String(idx + 1).padStart(2, "0")}`,
      tier: palette.tier,
      xp,
      cumulativeXp,
      label: `+${xp} XP · ${tierLabel(palette.tier)}`,
      colorHex: palette.accent,
    };

    const milestone: OdysseyMilestone = {
      id: raw.id,
      order: idx + 1,
      eraSlug: raw.eraSlug,
      eraOrder: raw.eraOrder,
      kind: raw.kind,
      isEraKeystone,
      organisation: raw.organisation,
      title: raw.title,
      start: raw.start,
      end: raw.end,
      period: formatPeriod(raw.start, raw.end),
      chronoValue: parseChronoDate(raw.start),
      location: raw.location,
      highlights: raw.highlights,
      skills: raw.skills,
      arcDistance: round3(cursorArc),
      position: sampled.position,
      yaw: sampled.yaw,
      footprintRadius: round3(Math.hypot(PLAZA_WIDTH / 2, PLAZA_DEPTH / 2)),
      xpBadge,
      accentColor: palette.accent,
    };
    milestones.push(milestone);

    // Bridge stepping decks connecting previous milestone to this milestone.
    if (idx > 0) {
      const prev = milestones[idx - 1];
      const span = milestone.arcDistance - prev.arcDistance;
      const stepCount = span >= MILESTONE_SPACING + ERA_TRANSITION_BONUS - 0.1 ? 3 : 2;
      for (let stepIdx = 1; stepIdx <= stepCount; stepIdx++) {
        const t = stepIdx / (stepCount + 1);
        const stepArc = prev.arcDistance + span * t;
        const stepSample = sampleSkywaySpine(stepArc, anchor);
        const stepEraSlug = t >= 0.5 ? milestone.eraSlug : prev.eraSlug;
        const stepPalette = ERA_PALETTES[stepEraSlug];
        decks.push({
          id: `step-${prev.id}-to-${milestone.id}-${stepIdx}`,
          eraSlug: stepEraSlug,
          kind: "step",
          milestoneId: null,
          arcDistance: round3(stepArc),
          position: {
            x: stepSample.position.x,
            y: round3(stepSample.position.y - STEP_THICKNESS / 2),
            z: stepSample.position.z,
          },
          yaw: stepSample.yaw,
          width: STEP_WIDTH,
          depth: STEP_DEPTH,
          thickness: STEP_THICKNESS,
          colorHex: stepPalette.deck,
        });
      }
    }

    // Milestone landing plaza deck.
    decks.push({
      id: `plaza-${milestone.id}`,
      eraSlug: milestone.eraSlug,
      kind: "plaza",
      milestoneId: milestone.id,
      arcDistance: milestone.arcDistance,
      position: {
        x: sampled.position.x,
        y: round3(sampled.position.y - PLAZA_THICKNESS / 2),
        z: sampled.position.z,
      },
      yaw: sampled.yaw,
      width: PLAZA_WIDTH,
      depth: PLAZA_DEPTH,
      thickness: PLAZA_THICKNESS,
      colorHex: palette.deck,
    });

    // Milestone portal arch transform.
    const archScale = isEraKeystone || milestone.kind === "capstone" ? 1.12 : 1.0;
    const archHeight = round3(4.2 * archScale);
    arches.push({
      id: `arch-${milestone.id}`,
      milestoneId: milestone.id,
      eraSlug: milestone.eraSlug,
      position: sampled.position,
      yaw: sampled.yaw,
      scale: archScale,
      archHeight,
      colorHex: palette.accent,
    });

    // Floating beacon orb above the arch crown.
    beacons.push({
      id: `beacon-${milestone.id}`,
      milestoneId: milestone.id,
      eraSlug: milestone.eraSlug,
      position: {
        x: sampled.position.x,
        y: round3(sampled.position.y + archHeight + 0.9),
        z: sampled.position.z,
      },
      radius: isEraKeystone || milestone.kind === "capstone" ? 0.48 : 0.38,
      phaseOffset: round3(idx * 0.85),
      colorHex: palette.accent,
    });

    // Interactive touch/keyboard kiosk plinth offset neatly onto the right edge of the plaza.
    const kioskOffset = 2.05;
    kiosks.push({
      id: `kiosk-${milestone.id}`,
      milestoneId: milestone.id,
      eraSlug: milestone.eraSlug,
      position: {
        x: round3(sampled.position.x + sampled.lateral.x * kioskOffset),
        y: round3(sampled.position.y + 0.65),
        z: round3(sampled.position.z + sampled.lateral.z * kioskOffset),
      },
      yaw: round3(sampled.yaw - Math.PI / 5),
      colorHex: palette.accent,
    });
  });

  // Sort decks along arc distance so the progression line threads consecutively from Era 1 -> Era 5.
  decks.sort((a, b) => a.arcDistance - b.arcDistance);

  const progressionSegments: OdysseyProgressionSegment[] = [];
  for (let i = 0; i < decks.length - 1; i++) {
    const a = decks[i];
    const b = decks[i + 1];
    const from: Vec3 = {
      x: a.position.x,
      y: round3(a.position.y + a.thickness / 2 + 0.08),
      z: a.position.z,
    };
    const to: Vec3 = {
      x: b.position.x,
      y: round3(b.position.y + b.thickness / 2 + 0.08),
      z: b.position.z,
    };
    const dx = to.x - from.x;
    const dy = to.y - from.y;
    const dz = to.z - from.z;
    const length = Math.hypot(dx, dy, dz) || 0.001;

    progressionSegments.push({
      id: `seg-${i + 1}`,
      fromDeckId: a.id,
      toDeckId: b.id,
      eraSlug: b.eraSlug,
      from,
      to,
      midpoint: {
        x: round3((from.x + to.x) / 2),
        y: round3((from.y + to.y) / 2),
        z: round3((from.z + to.z) / 2),
      },
      direction: {
        x: round3(dx / length),
        y: round3(dy / length),
        z: round3(dz / length),
      },
      length: round3(length),
      colorHex: ERA_PALETTES[b.eraSlug].accent,
    });
  }

  // Assemble the 5 chronological eras with strictly factual summaries.
  const milestonesForEra = (slug: EraSlug) => milestones.filter((m) => m.eraSlug === slug);

  const averageCenter = (list: readonly OdysseyMilestone[]): Vec3 => {
    if (list.length === 0) return anchor;
    const sum = list.reduce(
      (acc, m) => ({ x: acc.x + m.position.x, y: acc.y + m.position.y, z: acc.z + m.position.z }),
      { x: 0, y: 0, z: 0 },
    );
    return {
      x: round3(sum.x / list.length),
      y: round3(sum.y / list.length),
      z: round3(sum.z / list.length),
    };
  };

  const makeEraXp = (order: number, slug: EraSlug, list: readonly OdysseyMilestone[]): XpBadge => {
    const xp = list.reduce((sum, m) => sum + m.xpBadge.xp, 0);
    const cum = list.length > 0 ? list[list.length - 1].xpBadge.cumulativeXp : 0;
    const palette = ERA_PALETTES[slug];
    return {
      code: `ERA-${order}`,
      tier: palette.tier,
      xp,
      cumulativeXp: cum,
      label: `${xp} XP · ${tierLabel(palette.tier)}`,
      colorHex: palette.accent,
    };
  };

  const era1Ms = milestonesForEra("sri-chaitanya");
  const era2Ms = milestonesForEra("amrita");
  const era3Ms = milestonesForEra("soliton");
  const era4Ms = milestonesForEra("nci-dublin");
  const era5Ms = milestonesForEra("fde-labs");

  const sriHighlights = era1Ms.flatMap((m) => m.highlights).join(", ");
  const amritaPrimary = btechEdu[0];
  const solitonPrimary = solitonExps[0];
  const nciPrimary = mscEdu[0];

  const eras: OdysseyEra[] = [
    {
      id: "era-1-sri-chaitanya",
      slug: "sri-chaitanya",
      eraKey: "school",
      order: 1,
      title: "Sri Chaitanya",
      subtitle: "Foundations",
      period: derivePeriodFromMilestones(era1Ms),
      location: era1Ms[0]?.location ?? null,
      summary: `${era1Ms.map((m) => m.title).join(" & ")} at Sri Chaitanya${era1Ms[0]?.location ? ` (${era1Ms[0].location})` : ""}${sriHighlights ? ` — ${sriHighlights}` : ""}.`,
      accentColor: ERA_PALETTES["sri-chaitanya"].accent,
      deckColor: ERA_PALETTES["sri-chaitanya"].deck,
      centerPosition: averageCenter(era1Ms),
      xpBadge: makeEraXp(1, "sri-chaitanya", era1Ms),
      milestones: era1Ms,
      projects: [],
    },
    {
      id: "era-2-amrita",
      slug: "amrita",
      eraKey: "btech",
      order: 2,
      title: amritaPrimary?.institution ?? "Amrita Vishwa Vidyapeetham",
      subtitle: amritaPrimary
        ? `${amritaPrimary.degree}${amritaPrimary.field ? ` (${amritaPrimary.field})` : ""}`
        : "Bachelor of Technology",
      period: derivePeriodFromMilestones(era2Ms),
      location: amritaPrimary?.location ?? null,
      summary: [
        amritaPrimary
          ? `${amritaPrimary.degree} at ${amritaPrimary.institution}${amritaPrimary.location ? `, ${amritaPrimary.location}` : ""}${amritaPrimary.highlights[0] ? ` (${amritaPrimary.highlights[0]})` : ""}.`
          : "",
        amritaExps.length > 0
          ? `Includes ${amritaExps.map((e) => `${e.role} at ${e.organisation}`).join(" and ")}.`
          : "",
      ]
        .filter(Boolean)
        .join(" "),
      accentColor: ERA_PALETTES.amrita.accent,
      deckColor: ERA_PALETTES.amrita.deck,
      centerPosition: averageCenter(era2Ms),
      xpBadge: makeEraXp(2, "amrita", era2Ms),
      milestones: era2Ms,
      projects: amritaProjects,
    },
    {
      id: "era-3-soliton",
      slug: "soliton",
      eraKey: "industry",
      order: 3,
      title: solitonPrimary?.organisation ?? "Soliton Technologies",
      subtitle: solitonPrimary?.role ?? "Senior Project Engineer (R&D Department)",
      period: derivePeriodFromMilestones(era3Ms),
      location: solitonPrimary?.location ?? null,
      summary: solitonPrimary
        ? `${solitonPrimary.role} at ${solitonPrimary.organisation}: ${solitonPrimary.highlights.slice(0, 3).join("; ")}.`
        : "Industry AI R&D engineering.",
      accentColor: ERA_PALETTES.soliton.accent,
      deckColor: ERA_PALETTES.soliton.deck,
      centerPosition: averageCenter(era3Ms),
      xpBadge: makeEraXp(3, "soliton", era3Ms),
      milestones: era3Ms,
      projects: aiProjects,
    },
    {
      id: "era-4-nci-dublin",
      slug: "nci-dublin",
      eraKey: "msc",
      order: 4,
      title: nciPrimary
        ? `${nciPrimary.institution}${biography.person.location?.includes("Dublin") ? ", Dublin" : ""}`
        : "National College of Ireland, Dublin",
      subtitle: nciPrimary
        ? `${nciPrimary.degree}${nciPrimary.field ? ` in ${nciPrimary.field}` : ""}`
        : "Master of Science in Artificial Intelligence",
      period: derivePeriodFromMilestones(era4Ms),
      location: era4Ms[0]?.location ?? biography.person.location,
      summary: nciPrimary
        ? `${nciPrimary.degree}${nciPrimary.field ? ` in ${nciPrimary.field}` : ""} at ${nciPrimary.institution} (${derivePeriodFromMilestones(era4Ms)}).`
        : "Graduate studies in Artificial Intelligence.",
      accentColor: ERA_PALETTES["nci-dublin"].accent,
      deckColor: ERA_PALETTES["nci-dublin"].deck,
      centerPosition: averageCenter(era4Ms),
      xpBadge: makeEraXp(4, "nci-dublin", era4Ms),
      milestones: era4Ms,
      projects: [],
    },
    {
      id: "era-5-fde-labs",
      slug: "fde-labs",
      eraKey: "fde",
      order: 5,
      title: "Forward-Deployed AI Systems & Builder Labs",
      subtitle: biography.person.headline,
      period: derivePeriodFromMilestones(era5Ms),
      location: biography.person.location,
      summary: biography.person.summary,
      accentColor: ERA_PALETTES["fde-labs"].accent,
      deckColor: ERA_PALETTES["fde-labs"].deck,
      centerPosition: averageCenter(era5Ms),
      xpBadge: makeEraXp(5, "fde-labs", era5Ms),
      milestones: era5Ms,
      projects: aiProjects,
    },
  ];

  const drawCallBudget = estimateOdysseyDrawCalls({
    deckCount: decks.length,
    archCount: arches.length,
    beaconCount: beacons.length,
    segmentCount: progressionSegments.length,
    kioskCount: kiosks.length,
  });

  return {
    personName: biography.person.name,
    headline: biography.person.headline,
    location: biography.person.location,
    anchor,
    eras,
    milestones,
    decks,
    arches,
    beacons,
    progressionSegments,
    kiosks,
    skillGroups: biography.skill_groups.map((g) => ({ group: g.group, items: [...g.items] })),
    certifications: biography.certifications.map((c) => ({
      id: c.id,
      name: c.name,
      issuer: c.issuer,
      url: c.url,
    })),
    totalXp: cumulativeXp,
    drawCallBudget,
  };
}

/**
 * Pure geometric validator ensuring zero overlapping milestones or deck slabs,
 * Nexus clearance (> 18 m), and world-bound containment (< 170 m).
 */
export function verifySkywayGeometry(model: CareerOdysseyModel): SkywayOverlapReport {
  const violations: string[] = [];
  let minMilestoneDistance = Number.POSITIVE_INFINITY;
  let minDeckGap = Number.POSITIVE_INFINITY;

  // 1. Check pairwise milestone spacing.
  for (let i = 0; i < model.milestones.length; i++) {
    const a = model.milestones[i];
    const radial = Math.hypot(a.position.x, a.position.z);
    if (radial <= ODYSSEY_MIN_RADIAL_DISTANCE) {
      violations.push(`milestone ${a.id} intrudes into Nexus plaza (r=${radial.toFixed(2)})`);
    }
    if (radial >= ODYSSEY_MAX_RADIAL_DISTANCE) {
      violations.push(`milestone ${a.id} exceeds world bound (r=${radial.toFixed(2)})`);
    }
    for (let j = i + 1; j < model.milestones.length; j++) {
      const b = model.milestones[j];
      const dist = Math.hypot(
        a.position.x - b.position.x,
        a.position.y - b.position.y,
        a.position.z - b.position.z,
      );
      if (dist < minMilestoneDistance) minMilestoneDistance = dist;
      const minAllowed = a.footprintRadius + b.footprintRadius;
      if (dist <= minAllowed) {
        violations.push(
          `milestones ${a.id} and ${b.id} overlap (dist=${dist.toFixed(2)} <= ${minAllowed.toFixed(2)})`,
        );
      }
    }
  }

  // 2. Check consecutive and pairwise deck slab clearance along the skyway.
  for (let i = 0; i < model.decks.length; i++) {
    const a = model.decks[i];
    for (let j = i + 1; j < model.decks.length; j++) {
      const b = model.decks[j];
      const dist = Math.hypot(
        a.position.x - b.position.x,
        a.position.y - b.position.y,
        a.position.z - b.position.z,
      );
      const requiredClearance = (a.depth + b.depth) / 2;
      const gap = dist - requiredClearance;
      if (gap < minDeckGap) minDeckGap = gap;
      if (gap <= 0) {
        violations.push(
          `decks ${a.id} and ${b.id} overlap (dist=${dist.toFixed(2)} <= ${requiredClearance.toFixed(2)})`,
        );
      }
    }
  }

  return {
    ok: violations.length === 0,
    violations,
    minMilestoneDistance: Number.isFinite(minMilestoneDistance) ? round3(minMilestoneDistance) : 0,
    minDeckGap: Number.isFinite(minDeckGap) ? round3(minDeckGap) : 0,
  };
}

/** Pure helper locating the closest skyway milestone to a world XZ position (for proximity kiosks). */
export function findNearestMilestone(
  model: CareerOdysseyModel,
  x: number,
  z: number,
  maxDistance = 12,
): OdysseyMilestone | null {
  let best: OdysseyMilestone | null = null;
  let bestDist = maxDistance;
  for (const m of model.milestones) {
    const d = Math.hypot(m.position.x - x, m.position.z - z);
    if (d <= bestDist) {
      bestDist = d;
      best = m;
    }
  }
  return best;
}

/** Pure keyboard interaction reducer supporting ArrowLeft/ArrowRight, 1-5 era jumps, and Escape. */
export function handleOdysseyKey(
  model: CareerOdysseyModel,
  currentMilestoneId: string | null,
  key: string,
): { readonly milestoneId: string | null; readonly eraSlug: EraSlug | null; readonly handled: boolean } {
  const list = model.milestones;
  if (list.length === 0) {
    return { milestoneId: null, eraSlug: null, handled: false };
  }

  if (key === "Escape") {
    return { milestoneId: null, eraSlug: null, handled: true };
  }

  // Number keys 1..5 jump directly to the keystone milestone of Era 1..5.
  if (key >= "1" && key <= "5") {
    const eraIdx = Number(key) - 1;
    const era = model.eras[eraIdx];
    const target = era?.milestones[0] ?? null;
    if (target) {
      return { milestoneId: target.id, eraSlug: target.eraSlug, handled: true };
    }
  }

  if (key === "ArrowRight" || key === "]") {
    const idx = currentMilestoneId ? list.findIndex((m) => m.id === currentMilestoneId) : -1;
    const next = list[(idx + 1) % list.length];
    return { milestoneId: next.id, eraSlug: next.eraSlug, handled: true };
  }

  if (key === "ArrowLeft" || key === "[") {
    const idx = currentMilestoneId ? list.findIndex((m) => m.id === currentMilestoneId) : 0;
    const prev = list[(idx - 1 + list.length) % list.length];
    return { milestoneId: prev.id, eraSlug: prev.eraSlug, handled: true };
  }

  return {
    milestoneId: currentMilestoneId,
    eraSlug: list.find((m) => m.id === currentMilestoneId)?.eraSlug ?? null,
    handled: false,
  };
}

export const defaultCareerOdysseyModel: CareerOdysseyModel = buildCareerOdysseyModel(
  defaultOdysseyBiography,
);
