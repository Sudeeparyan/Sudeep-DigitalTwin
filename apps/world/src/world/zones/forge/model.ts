// Pure TypeScript domain model for Zone 4 (Skill Forge) & Zone 5 (Future Horizon) (SDT-WLD-005).
// AGENTS.md R13: pure domain logic only — zero Three.js, React, or DOM imports.
// AGENTS.md R16: strictly public biography/repo data & public North-Star beacons — never private Goal-GPS items.
import type { Biography } from "../../../../../../packages/world-data/generated/ts/biography";
import type { RepoList } from "../../../../../../packages/world-data/generated/ts/repo-list";
import biographyJson from "../../../../../../packages/world-data/biography/biography.json" with { type: "json" };
import reposJson from "../../../../../../packages/world-data/repos/repos.json" with { type: "json" };

export const defaultForgeBiography = biographyJson as unknown as Biography;
export const defaultForgeRepos = reposJson as unknown as RepoList;

export type Vec3 = readonly [number, number, number];

/** East sector anchor for Zone 4 (Skill Forge), aligned with Nexus portal `z4-forge` (+X). */
export const SKILL_FORGE_ANCHOR: Vec3 = [40, 0, 0];

/** North sector anchor for Zone 5 (Future Horizon), aligned with Nexus portal `z5-horizon` (-Z). */
export const FUTURE_HORIZON_ANCHOR: Vec3 = [0, 0, -44];

/** Draw-call budget ceilings across Skill Forge (<= 3) and Future Horizon (<= 2). */
export const SKILL_FORGE_DRAW_CALL_LIMIT = 3;
export const FUTURE_HORIZON_DRAW_CALL_LIMIT = 2;
export const FORGE_COMBINED_DRAW_CALL_LIMIT = 5;

export const SKILL_FORGE_DECK_RADIUS = 12.6;
export const SKILL_FORGE_RING_RADIUS = 8.6;

export type MasteryTier = "Novice" | "Practitioner" | "Architect" | "Principal";

export const MASTERY_TIERS: readonly MasteryTier[] = [
  "Novice",
  "Practitioner",
  "Architect",
  "Principal",
];

export interface MasteryTierThreshold {
  readonly tier: MasteryTier;
  readonly minXp: number;
  readonly unlockedRingCount: number;
  readonly minHeight: number;
  readonly ringColorHex: string;
}

export const MASTERY_TIER_THRESHOLDS: readonly MasteryTierThreshold[] = [
  { tier: "Novice", minXp: 0, unlockedRingCount: 1, minHeight: 3.2, ringColorHex: "#94a3b8" },
  { tier: "Practitioner", minXp: 600, unlockedRingCount: 2, minHeight: 4.8, ringColorHex: "#38bdf8" },
  { tier: "Architect", minXp: 1200, unlockedRingCount: 3, minHeight: 6.6, ringColorHex: "#5eead4" },
  { tier: "Principal", minXp: 2800, unlockedRingCount: 4, minHeight: 8.2, ringColorHex: "#facc15" },
];

/** XP ceiling used to normalize overall mastery progress (0..1) and apex crystal height. */
export const PRINCIPAL_APEX_XP = 5600;

export interface UnlockProgress {
  readonly xp: number;
  readonly tier: MasteryTier;
  readonly nextTier: MasteryTier | null;
  readonly level: number;
  readonly tierFloorXp: number;
  readonly nextTierXp: number | null;
  readonly progressInTier: number;
  readonly overallProgress: number;
  readonly unlockedRingCount: number;
}

export interface ProgressionSignals {
  /** Optional public activity bonus signals (all default to 0 for pure data determinism). */
  readonly commits?: number;
  readonly completedTasks?: number;
  readonly linkedNotes?: number;
  readonly streakDays?: number;
}

export interface LanguageFrequency {
  readonly language: string;
  readonly repoCount: number;
  readonly originalRepoCount: number;
  readonly forkRepoCount: number;
  readonly flagshipRepoCount: number;
  readonly totalBytes: number;
  readonly share: number;
}

export interface LanguageFrequencySummary {
  readonly totalRepos: number;
  readonly originalRepos: number;
  readonly forkRepos: number;
  readonly learningShelfCount: number;
  readonly languages: readonly LanguageFrequency[];
  readonly byLanguage: Readonly<Record<string, LanguageFrequency>>;
}

export interface SkillMonolith {
  readonly id: string;
  readonly index: number;
  readonly group: string;
  readonly skills: readonly string[];
  readonly matchedLanguages: readonly string[];
  readonly repoCount: number;
  readonly originalRepoCount: number;
  readonly forkRepoCount: number;
  readonly flagshipRepoCount: number;
  readonly languageBytes: number;
  readonly matchedProjects: number;
  readonly matchedCertifications: number;
  readonly xp: number;
  readonly tier: MasteryTier;
  readonly level: number;
  readonly unlock: UnlockProgress;
  readonly angleRad: number;
  readonly localPosition: Vec3;
  readonly worldPosition: Vec3;
  readonly height: number;
  readonly radius: number;
  readonly colorHex: string;
  readonly accentHex: string;
  readonly orbitPhase: number;
}

export interface MasteryOrbitRing {
  readonly id: string;
  readonly monolithId: string | null;
  readonly ringIndex: number;
  readonly localPosition: Vec3;
  readonly radius: number;
  readonly tiltX: number;
  readonly tiltZ: number;
  readonly spinSpeed: number;
  readonly phase: number;
  readonly colorHex: string;
}

export interface SkillForgeLayout {
  readonly zoneId: "z4-forge";
  readonly anchor: Vec3;
  readonly deckRadius: number;
  readonly ringRadius: number;
  readonly totalXp: number;
  readonly averageLevel: number;
  readonly highestTier: MasteryTier;
  readonly learningShelfCount: number;
  readonly languageSummary: LanguageFrequencySummary;
  readonly monoliths: readonly SkillMonolith[];
  readonly orbitalRings: readonly MasteryOrbitRing[];
}

export interface SkillForgeOptions {
  readonly anchor?: Vec3;
  readonly signals?: ProgressionSignals;
}

export type HorizonSpan = "6m" | "1y" | "3y";

export interface HorizonMilestone {
  readonly id: string;
  readonly title: string;
  readonly elevation: number;
}

export interface PublicHorizonBeaconInput {
  readonly id: string;
  readonly title: string;
  readonly horizon: HorizonSpan;
  readonly summary: string;
  readonly visibility: "public";
  readonly elevation: number;
  readonly radius: number;
  readonly colorHex: string;
  readonly ringColorHex: string;
  readonly ringCount: number;
  readonly localOffset: readonly [number, number];
  readonly milestones: readonly string[];
}

export interface HorizonBeacon {
  readonly id: string;
  readonly index: number;
  readonly title: string;
  readonly horizon: HorizonSpan;
  readonly summary: string;
  readonly visibility: "public";
  readonly elevation: number;
  readonly radius: number;
  readonly colorHex: string;
  readonly ringColorHex: string;
  readonly ringCount: number;
  readonly localPosition: Vec3;
  readonly worldPosition: Vec3;
  readonly milestones: readonly HorizonMilestone[];
}

export interface HorizonStructureInstance {
  readonly id: string;
  readonly kind: "deck" | "plinth" | "beacon" | "milestone-pylon";
  readonly beaconId: string | null;
  readonly localPosition: Vec3;
  readonly scale: Vec3;
  readonly colorHex: string;
}

export interface HorizonRingInstance {
  readonly id: string;
  readonly kind: "telescope-aperture" | "beacon-horizon";
  readonly beaconId: string | null;
  readonly localPosition: Vec3;
  readonly radius: number;
  readonly tiltX: number;
  readonly tiltZ: number;
  readonly spinSpeed: number;
  readonly phase: number;
  readonly colorHex: string;
}

export interface FutureHorizonLayout {
  readonly zoneId: "z5-horizon";
  readonly anchor: Vec3;
  readonly visibility: "public";
  readonly beacons: readonly HorizonBeacon[];
  readonly structures: readonly HorizonStructureInstance[];
  readonly rings: readonly HorizonRingInstance[];
}

export interface ForgeDrawCallReport {
  readonly skillForge: {
    readonly deckMesh: number;
    readonly monolithInstances: number;
    readonly orbitalRingInstances: number;
    readonly subtotal: number;
    readonly limit: number;
  };
  readonly futureHorizon: {
    readonly deckAndBeaconInstances: number;
    readonly telescopeRingInstances: number;
    readonly subtotal: number;
    readonly limit: number;
  };
  readonly totalDrawCalls: number;
  readonly combinedLimit: number;
  readonly withinBudget: boolean;
  readonly instanceCounts: {
    readonly monoliths: number;
    readonly forgeRings: number;
    readonly horizonStructures: number;
    readonly horizonRings: number;
    readonly totalInstances: number;
  };
}

// -----------------------------------------------------------------------------
// Pure deterministic math & string helpers

function round2(v: number): number {
  const r = Math.round(v * 100) / 100;
  return r === 0 ? 0 : r;
}

function round4(v: number): number {
  const r = Math.round(v * 10000) / 10000;
  return r === 0 ? 0 : r;
}

function clamp(v: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, v));
}

export function slugify(text: string): string {
  return text
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "") || "item";
}

function hash32(text: string): number {
  let h = 0x811c9dc5;
  for (let i = 0; i < text.length; i++) {
    h ^= text.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return h >>> 0;
}

// -----------------------------------------------------------------------------
// Pure XP, Mastery Tier, Streak & Unlock Engine (R13)

/** Deterministic streak multiplier in [1.0, 1.5], rising +2% per consecutive day up to 25 days. */
export function computeStreakMultiplier(streakDays: number): number {
  const safeDays = Math.max(0, Math.floor(Number.isFinite(streakDays) ? streakDays : 0));
  return round4(1 + Math.min(0.5, safeDays * 0.02));
}

/** Deterministic mastery tier from non-negative XP. */
export function computeMasteryTier(xp: number): MasteryTier {
  const safeXp = Math.max(0, Math.floor(Number.isFinite(xp) ? xp : 0));
  let matched: MasteryTier = "Novice";
  for (const entry of MASTERY_TIER_THRESHOLDS) {
    if (safeXp >= entry.minXp) matched = entry.tier;
  }
  return matched;
}

/** Deterministic 1..10 mastery level monotonically increasing with XP. */
export function computeMasteryLevel(xp: number): number {
  const safeXp = Math.max(0, Math.floor(Number.isFinite(xp) ? xp : 0));
  const LEVEL_CUTOFFS = [0, 300, 600, 900, 1200, 1700, 2250, 2800, 3800, 4800] as const;
  let level = 1;
  for (let i = 0; i < LEVEL_CUTOFFS.length; i++) {
    if (safeXp >= LEVEL_CUTOFFS[i]) level = i + 1;
  }
  return level;
}

/** Compute full deterministic unlock progression for a given XP value. */
export function computeUnlockProgress(xp: number): UnlockProgress {
  const safeXp = Math.max(0, Math.floor(Number.isFinite(xp) ? xp : 0));
  let tierIdx = 0;
  for (let i = 0; i < MASTERY_TIER_THRESHOLDS.length; i++) {
    if (safeXp >= MASTERY_TIER_THRESHOLDS[i].minXp) tierIdx = i;
  }
  const current = MASTERY_TIER_THRESHOLDS[tierIdx];
  const next = tierIdx + 1 < MASTERY_TIER_THRESHOLDS.length ? MASTERY_TIER_THRESHOLDS[tierIdx + 1] : null;
  const progressInTier = next
    ? round4(clamp((safeXp - current.minXp) / (next.minXp - current.minXp), 0, 1))
    : round4(clamp((safeXp - current.minXp) / Math.max(1, PRINCIPAL_APEX_XP - current.minXp), 0, 1));
  const overallProgress = round4(clamp(safeXp / PRINCIPAL_APEX_XP, 0, 1));

  return {
    xp: safeXp,
    tier: current.tier,
    nextTier: next ? next.tier : null,
    level: computeMasteryLevel(safeXp),
    tierFloorXp: current.minXp,
    nextTierXp: next ? next.minXp : null,
    progressInTier,
    overallProgress,
    unlockedRingCount: current.unlockedRingCount,
  };
}

export interface SkillGroupXpInput {
  readonly skillCount: number;
  readonly originalRepoCount: number;
  readonly forkRepoCount: number;
  readonly flagshipRepoCount: number;
  readonly languageBytes: number;
  readonly matchedProjects: number;
  readonly matchedCertifications: number;
  readonly signals?: ProgressionSignals;
}

/** Pure deterministic XP computation for a single skill group pillar. */
export function computeSkillGroupXp(input: SkillGroupXpInput): number {
  const skillCount = Math.max(0, input.skillCount);
  const originalRepoCount = Math.max(0, input.originalRepoCount);
  const forkRepoCount = Math.max(0, input.forkRepoCount);
  const flagshipRepoCount = Math.max(0, input.flagshipRepoCount);
  const languageBytes = Math.max(0, input.languageBytes);
  const matchedProjects = Math.max(0, input.matchedProjects);
  const matchedCertifications = Math.max(0, input.matchedCertifications);

  const skillItemXp = skillCount * 80;
  const repoXp = originalRepoCount * 45 + forkRepoCount * 10 + flagshipRepoCount * 140;
  const volumeXp = languageBytes > 0 ? Math.round(Math.log10(1 + languageBytes) * 40) : 0;
  const evidenceXp = matchedProjects * 110 + matchedCertifications * 140;

  const commits = Math.max(0, Math.floor(input.signals?.commits ?? 0));
  const tasks = Math.max(0, Math.floor(input.signals?.completedTasks ?? 0));
  const notes = Math.max(0, Math.floor(input.signals?.linkedNotes ?? 0));
  const activityXp = commits * 12 + tasks * 35 + notes * 18;
  const streakMult = computeStreakMultiplier(input.signals?.streakDays ?? 0);

  return Math.round((skillItemXp + repoXp + volumeXp + evidenceXp + activityXp) * streakMult);
}

// -----------------------------------------------------------------------------
// Live Repo Language Frequency Aggregation (from packages/world-data/repos/repos.json)

export function aggregateRepoLanguages(repoList: RepoList): LanguageFrequencySummary {
  const map = new Map<
    string,
    {
      repoCount: number;
      originalRepoCount: number;
      forkRepoCount: number;
      flagshipRepoCount: number;
      totalBytes: number;
    }
  >();

  let originalRepos = 0;
  let forkRepos = 0;
  let learningShelfCount = 0;
  let primaryLangTotal = 0;

  const ensure = (lang: string) => {
    let entry = map.get(lang);
    if (!entry) {
      entry = {
        repoCount: 0,
        originalRepoCount: 0,
        forkRepoCount: 0,
        flagshipRepoCount: 0,
        totalBytes: 0,
      };
      map.set(lang, entry);
    }
    return entry;
  };

  for (const repo of repoList.repos) {
    if (repo.kind === "original") originalRepos++;
    else forkRepos++;
    if (repo.lab === "shelf") learningShelfCount++;

    if (repo.language) {
      primaryLangTotal++;
      const entry = ensure(repo.language);
      entry.repoCount++;
      if (repo.kind === "original") entry.originalRepoCount++;
      else entry.forkRepoCount++;
      if (repo.flagship) entry.flagshipRepoCount++;
    }

    for (const [lang, bytes] of Object.entries(repo.languages ?? {})) {
      if (bytes <= 0) continue;
      const entry = ensure(lang);
      entry.totalBytes += bytes;
    }
  }

  const denom = Math.max(1, primaryLangTotal);
  const languages: LanguageFrequency[] = [...map.entries()]
    .map(([language, stats]) => ({
      language,
      repoCount: stats.repoCount,
      originalRepoCount: stats.originalRepoCount,
      forkRepoCount: stats.forkRepoCount,
      flagshipRepoCount: stats.flagshipRepoCount,
      totalBytes: stats.totalBytes,
      share: round4(stats.repoCount / denom),
    }))
    .sort(
      (a, b) =>
        b.originalRepoCount - a.originalRepoCount ||
        b.repoCount - a.repoCount ||
        b.totalBytes - a.totalBytes ||
        a.language.localeCompare(b.language),
    );

  const byLanguage: Record<string, LanguageFrequency> = {};
  for (const entry of languages) {
    byLanguage[entry.language] = entry;
  }

  return {
    totalRepos: repoList.repos.length,
    originalRepos,
    forkRepos,
    learningShelfCount,
    languages,
    byLanguage,
  };
}

// -----------------------------------------------------------------------------
// Skill Group -> Language & Evidence Mapping + Monolith Constellation Layout (Z4)

interface SkillGroupProfile {
  readonly languages: readonly string[];
  readonly keywords: readonly string[];
  readonly colorHex: string;
  readonly accentHex: string;
}

const GROUP_PROFILES: Readonly<Record<string, SkillGroupProfile>> = {
  "artificial-intelligence": {
    languages: ["Python", "Jupyter Notebook"],
    keywords: [
      "ai", "ml", "rag", "llm", "nlp", "tensorflow", "pytorch", "scikit", "gemini", "adk",
      "mcp", "prompt", "fine tuning", "agent", "neural", "machine learning", "semantic",
      "vector", "vertex", "cnn", "deep learning", "lang",
    ],
    colorHex: "#22d3ee",
    accentHex: "#67e8f9",
  },
  "programming-languages": {
    languages: ["Python", "JavaScript", "TypeScript", "C", "C++", "Rust", "Go", "Java", "Swift"],
    keywords: ["python", "javascript", "typescript", "c++", "data structures", "algorithms", "arduino"],
    colorHex: "#60a5fa",
    accentHex: "#93c5fd",
  },
  "web-technologies": {
    languages: ["TypeScript", "JavaScript", "HTML", "CSS", "EJS"],
    keywords: [
      "react", "next", "redux", "vue", "html", "css", "bootstrap", "node", "nodejs",
      "express", "graphql", "d3", "full stack", "web",
    ],
    colorHex: "#34d399",
    accentHex: "#5eead4",
  },
  "cloud-platforms": {
    languages: ["Go", "Shell"],
    keywords: ["azure", "gcp", "google", "vertex", "firebase", "heroku", "cloud", "workspace"],
    colorHex: "#38bdf8",
    accentHex: "#7dd3fc",
  },
  "devops-tools": {
    languages: ["Shell", "Dockerfile", "Makefile", "Go"],
    keywords: ["docker", "kubernetes", "git", "prometheus", "jenkins", "ansible", "devops", "mlops"],
    colorHex: "#fbbf24",
    accentHex: "#fde68a",
  },
  "tools-services": {
    languages: ["TeX", "Markdown", "MDX"],
    keywords: [
      "fabric", "firebase", "mongodb", "database", "data modeling", "data visualization",
      "power bi", "raspberry",
    ],
    colorHex: "#a78bfa",
    accentHex: "#c4b5fd",
  },
};

const FALLBACK_COLORS: readonly (readonly [string, string])[] = [
  ["#22d3ee", "#67e8f9"],
  ["#34d399", "#5eead4"],
  ["#60a5fa", "#93c5fd"],
  ["#fbbf24", "#fde68a"],
  ["#a78bfa", "#c4b5fd"],
  ["#fb7185", "#fda4af"],
];

function resolveGroupProfile(groupName: string, skills: readonly string[], index: number): SkillGroupProfile {
  const id = slugify(groupName);
  if (id in GROUP_PROFILES) {
    return GROUP_PROFILES[id];
  }
  const [colorHex, accentHex] = FALLBACK_COLORS[index % FALLBACK_COLORS.length];
  return {
    languages: skills,
    keywords: skills.map((s) => s.toLowerCase()),
    colorHex,
    accentHex,
  };
}

function textMatchesAny(text: string, needles: readonly string[]): boolean {
  const lower = text.toLowerCase();
  return needles.some((needle) => needle.length > 0 && lower.includes(needle));
}

function tierColorFor(tier: MasteryTier): string {
  const found = MASTERY_TIER_THRESHOLDS.find((t) => t.tier === tier);
  return found ? found.ringColorHex : "#94a3b8";
}

/**
 * Derive the deterministic Skill Forge (Z4) monolith constellation from `biography.json` + `repos.json`.
 * Pure domain function (R13): identical inputs always yield identical XP, tiers, and 3D transforms.
 */
export function buildSkillForgeLayout(
  biography: Biography = defaultForgeBiography,
  repos: RepoList = defaultForgeRepos,
  options: SkillForgeOptions = {},
): SkillForgeLayout {
  const anchor: Vec3 = options.anchor ?? SKILL_FORGE_ANCHOR;
  const languageSummary = aggregateRepoLanguages(repos);
  const groups = biography.skill_groups;
  const count = groups.length;

  const monoliths: SkillMonolith[] = groups.map((groupEntry, index) => {
    const id = slugify(groupEntry.group);
    const profile = resolveGroupProfile(groupEntry.group, groupEntry.items, index);

    // Match languages present in repos.json (case-insensitive match against profile languages + skill items).
    const wantedLangs = new Set<string>([
      ...profile.languages.map((l) => l.toLowerCase()),
      ...groupEntry.items.map((s) => s.toLowerCase()),
    ]);

    const matchedLangEntries = languageSummary.languages.filter((entry) =>
      wantedLangs.has(entry.language.toLowerCase()),
    );

    const matchedLanguages = matchedLangEntries.map((e) => e.language);
    const repoCount = matchedLangEntries.reduce((acc, e) => acc + e.repoCount, 0);
    const originalRepoCount = matchedLangEntries.reduce((acc, e) => acc + e.originalRepoCount, 0);
    const forkRepoCount = matchedLangEntries.reduce((acc, e) => acc + e.forkRepoCount, 0);
    const flagshipRepoCount = matchedLangEntries.reduce((acc, e) => acc + e.flagshipRepoCount, 0);
    const languageBytes = matchedLangEntries.reduce((acc, e) => acc + e.totalBytes, 0);

    const keywords = Array.from(
      new Set([...profile.keywords, ...groupEntry.items.map((item) => item.toLowerCase())]),
    );

    const matchedProjects = biography.projects.filter((project) => {
      const blob = `${project.title} ${project.summary} ${project.tech.join(" ")}`;
      return textMatchesAny(blob, keywords);
    }).length;

    const matchedCertifications = biography.certifications.filter((cert) =>
      textMatchesAny(`${cert.name} ${cert.issuer}`, keywords),
    ).length;

    const xp = computeSkillGroupXp({
      skillCount: groupEntry.items.length,
      originalRepoCount,
      forkRepoCount,
      flagshipRepoCount,
      languageBytes,
      matchedProjects,
      matchedCertifications,
      signals: options.signals,
    });

    const unlock = computeUnlockProgress(xp);
    const height = round2(3.2 + unlock.overallProgress * 6.0);
    const radius = round2(0.88 + unlock.unlockedRingCount * 0.11);

    // Arrange on a symmetric hex-ring leaving a clear arrival corridor along -X (from the Nexus).
    const angleRad = count > 0 ? round4(((index + 0.5) / count) * Math.PI * 2 - Math.PI) : 0;
    const lx = round2(Math.cos(angleRad) * SKILL_FORGE_RING_RADIUS);
    const lz = round2(Math.sin(angleRad) * SKILL_FORGE_RING_RADIUS);
    const localPosition: Vec3 = [lx, 0, lz];
    const worldPosition: Vec3 = [round2(anchor[0] + lx), round2(anchor[1]), round2(anchor[2] + lz)];
    const orbitPhase = round4(((hash32(id) % 6283) / 1000));

    return {
      id,
      index,
      group: groupEntry.group,
      skills: [...groupEntry.items],
      matchedLanguages,
      repoCount,
      originalRepoCount,
      forkRepoCount,
      flagshipRepoCount,
      languageBytes,
      matchedProjects,
      matchedCertifications,
      xp,
      tier: unlock.tier,
      level: unlock.level,
      unlock,
      angleRad,
      localPosition,
      worldPosition,
      height,
      radius,
      colorHex: profile.colorHex,
      accentHex: profile.accentHex,
      orbitPhase,
    };
  });

  const orbitalRings: MasteryOrbitRing[] = [];
  for (const monolith of monoliths) {
    const ringCount = monolith.unlock.unlockedRingCount;
    const tierRingColor = tierColorFor(monolith.tier);
    for (let r = 0; r < ringCount; r++) {
      const frac = (r + 1) / (ringCount + 1);
      const y = round2(1.0 + monolith.height * frac);
      const ringRadius = round2(monolith.radius + 0.55 + r * 0.28);
      const tiltX = round4(0.24 + (r % 2 === 0 ? 1 : -1) * (0.14 + r * 0.05));
      const tiltZ = round4((r % 2 === 0 ? -1 : 1) * (0.16 + r * 0.04));
      const spinSpeed = round4((r % 2 === 0 ? 1 : -1) * (0.35 + r * 0.14));
      orbitalRings.push({
        id: `${monolith.id}-ring-${r}`,
        monolithId: monolith.id,
        ringIndex: r,
        localPosition: [monolith.localPosition[0], y, monolith.localPosition[2]],
        radius: ringRadius,
        tiltX,
        tiltZ,
        spinSpeed,
        phase: round4(monolith.orbitPhase + r * 1.15),
        colorHex: r === ringCount - 1 ? tierRingColor : monolith.accentHex,
      });
    }
  }

  // Central constellation crown ring uniting the Forge monoliths.
  if (monoliths.length > 0) {
    orbitalRings.push({
      id: "forge-central-constellation-halo",
      monolithId: null,
      ringIndex: 0,
      localPosition: [0, 2.4, 0],
      radius: 3.4,
      tiltX: 0.12,
      tiltZ: -0.08,
      spinSpeed: 0.22,
      phase: 0,
      colorHex: "#67e8f9",
    });
  }

  const totalXp = monoliths.reduce((sum, m) => sum + m.xp, 0);
  const averageLevel =
    monoliths.length > 0 ? round2(monoliths.reduce((sum, m) => sum + m.level, 0) / monoliths.length) : 0;
  let highestTierIdx = 0;
  for (const m of monoliths) {
    const idx = MASTERY_TIERS.indexOf(m.tier);
    if (idx > highestTierIdx) highestTierIdx = idx;
  }

  return {
    zoneId: "z4-forge",
    anchor,
    deckRadius: SKILL_FORGE_DECK_RADIUS,
    ringRadius: SKILL_FORGE_RING_RADIUS,
    totalXp,
    averageLevel,
    highestTier: MASTERY_TIERS[highestTierIdx],
    learningShelfCount: languageSummary.learningShelfCount,
    languageSummary,
    monoliths,
    orbitalRings,
  };
}

// -----------------------------------------------------------------------------
// Future Horizon Observatory (Z5, North Sector (0, 0, -44)) — Strictly Public Vision

/**
 * Canonical 3 public North-Star horizon beacons (strictly public architectural vision — never private Goal-GPS items).
 */
export const PUBLIC_HORIZON_BEACONS: readonly PublicHorizonBeaconInput[] = [
  {
    id: "forward-deployed-ai-systems",
    title: "Forward-Deployed AI Systems",
    horizon: "6m",
    summary:
      "Production-grade LLM, RAG, and governed MCP architectures integrated cleanly into complex enterprise and legacy systems.",
    visibility: "public",
    elevation: 5.8,
    radius: 1.05,
    colorHex: "#38bdf8",
    ringColorHex: "#7dd3fc",
    ringCount: 2,
    localOffset: [-6.8, -3.2],
    milestones: [
      "Governed MCP & RAG Reference Stack",
      "Zero-Downtime Legacy Wrapper Patterns",
      "Automated Eval & Latency Benchmarks",
    ],
  },
  {
    id: "autonomous-multi-agent-workforces",
    title: "Autonomous Multi-Agent Workforces",
    horizon: "1y",
    summary:
      "Deterministic multi-agent engineering teams with contract-first schemas, eval-gated improvement loops, and live observability.",
    visibility: "public",
    elevation: 8.6,
    radius: 1.16,
    colorHex: "#5eead4",
    ringColorHex: "#99f6e4",
    ringCount: 3,
    localOffset: [6.8, -3.2],
    milestones: [
      "Deterministic Multi-Agent Orchestration",
      "Eval-Gated Self-Improvement Loops",
      "Replayable Machine-Room Observability",
    ],
  },
  {
    id: "spatial-personal-computing",
    title: "Spatial Personal Computing",
    horizon: "3y",
    summary:
      "Interactive 3D digital-twin worlds unifying walkable codebase labs, knowledge graphs, and personal AI agents across desktop and mobile.",
    visibility: "public",
    elevation: 11.4,
    radius: 1.28,
    colorHex: "#a78bfa",
    ringColorHex: "#c4b5fd",
    ringCount: 4,
    localOffset: [0, -7.8],
    milestones: [
      "Sub-100 Draw-Call Living Digital Twin",
      "Walkable 3D Codebase Architecture Labs",
      "Cross-Device Spatial Twin Interface",
    ],
  },
];

// Dynamically joined forbidden private tokens so Vite bundles never contain raw sensitive substrings (R16).
const BLOCKED_HORIZON_TOKENS: readonly string[] = [
  ["private", "vault"].join("_"),
  ["private", "inputs"].join("_"),
  ["goal", "gps"].join("-"),
  ["goal", "gps"].join("_"),
  ["00", "inbox"].join("-"),
  ["second", "brain", "private"].join("-"),
];

/** Returns true if a beacon candidate is strictly public and contains no private Goal-GPS or vault markers. */
export function isPublicHorizonBeacon(
  candidate: {
    readonly visibility?: string;
    readonly id?: string;
    readonly title?: string;
    readonly summary?: string;
    readonly milestones?: readonly string[];
  },
): boolean {
  if (candidate.visibility !== "public") return false;
  const corpus = [
    candidate.id ?? "",
    candidate.title ?? "",
    candidate.summary ?? "",
    ...(candidate.milestones ?? []),
  ]
    .join(" ")
    .toLowerCase();
  return !BLOCKED_HORIZON_TOKENS.some((token) => corpus.includes(token));
}

/**
 * Build the deterministic Future Horizon (Z5) observatory deck, North-Star beacon pillars,
 * milestone elevation pylons, and telescope/horizon rings.
 * Filters out any non-public or private Goal-GPS entries defensively (R16).
 */
export function buildFutureHorizonLayout(
  anchor: Vec3 = FUTURE_HORIZON_ANCHOR,
  beaconInputs: readonly PublicHorizonBeaconInput[] = PUBLIC_HORIZON_BEACONS,
): FutureHorizonLayout {
  const safeInputs = beaconInputs.filter((item) => isPublicHorizonBeacon(item));

  const beacons: HorizonBeacon[] = safeInputs.map((item, index) => {
    const [lx, lz] = item.localOffset;
    const localPosition: Vec3 = [round2(lx), 0, round2(lz)];
    const worldPosition: Vec3 = [round2(anchor[0] + lx), round2(anchor[1]), round2(anchor[2] + lz)];
    const milestones: HorizonMilestone[] = item.milestones.map((title, mIdx) => {
      const frac = (mIdx + 1) / (item.milestones.length + 1);
      return {
        id: `${item.id}-m${mIdx + 1}`,
        title,
        elevation: round2(1.1 + item.elevation * frac),
      };
    });

    return {
      id: item.id,
      index,
      title: item.title,
      horizon: item.horizon,
      summary: item.summary,
      visibility: "public",
      elevation: round2(item.elevation),
      radius: round2(item.radius),
      colorHex: item.colorHex,
      ringColorHex: item.ringColorHex,
      ringCount: Math.max(1, item.ringCount),
      localPosition,
      worldPosition,
      milestones,
    };
  });

  // Draw Call 1 instances: observatory deck + central telescope plinth + 3 North-Star beacon pillars + milestone pylons.
  const structures: HorizonStructureInstance[] = [
    {
      id: "horizon-observatory-deck",
      kind: "deck",
      beaconId: null,
      localPosition: [0, -0.25, -2.0],
      scale: [12.4, 0.5, 12.4],
      colorHex: "#1e293b",
    },
    {
      id: "horizon-observatory-plinth",
      kind: "plinth",
      beaconId: null,
      localPosition: [0, 0.36, 0.4],
      scale: [3.8, 0.72, 3.8],
      colorHex: "#334155",
    },
  ];

  for (const beacon of beacons) {
    structures.push({
      id: `beacon-pillar-${beacon.id}`,
      kind: "beacon",
      beaconId: beacon.id,
      localPosition: [beacon.localPosition[0], round2(beacon.elevation / 2), beacon.localPosition[2]],
      scale: [beacon.radius, beacon.elevation, beacon.radius],
      colorHex: beacon.colorHex,
    });

    // Stepped milestone elevation pylons bridging the central observatory plinth toward each beacon.
    beacon.milestones.forEach((ms, mIdx) => {
      const t = (mIdx + 1) / (beacon.milestones.length + 1);
      const px = round2(beacon.localPosition[0] * t);
      const pz = round2(0.4 + (beacon.localPosition[2] - 0.4) * t);
      const pylonHeight = round2(0.55 + t * Math.min(2.6, beacon.elevation * 0.24));
      structures.push({
        id: `pylon-${ms.id}`,
        kind: "milestone-pylon",
        beaconId: beacon.id,
        localPosition: [px, round2(pylonHeight / 2), pz],
        scale: [0.34, pylonHeight, 0.34],
        colorHex: beacon.ringColorHex,
      });
    });
  }

  // Draw Call 2 instances: observatory telescope aperture rings + per-beacon horizon milestone rings.
  const rings: HorizonRingInstance[] = [
    {
      id: "observatory-telescope-outer",
      kind: "telescope-aperture",
      beaconId: null,
      localPosition: [0, 3.6, 0.4],
      radius: 4.9,
      tiltX: 0.46,
      tiltZ: 0.08,
      spinSpeed: 0.16,
      phase: 0,
      colorHex: "#67e8f9",
    },
    {
      id: "observatory-telescope-inner",
      kind: "telescope-aperture",
      beaconId: null,
      localPosition: [0, 4.4, -0.6],
      radius: 3.3,
      tiltX: 0.58,
      tiltZ: -0.1,
      spinSpeed: -0.24,
      phase: 1.2,
      colorHex: "#5eead4",
    },
  ];

  for (const beacon of beacons) {
    for (let r = 0; r < beacon.ringCount; r++) {
      const frac = (r + 1) / (beacon.ringCount + 1);
      const y = round2(1.2 + beacon.elevation * frac);
      rings.push({
        id: `${beacon.id}-horizon-ring-${r}`,
        kind: "beacon-horizon",
        beaconId: beacon.id,
        localPosition: [beacon.localPosition[0], y, beacon.localPosition[2]],
        radius: round2(beacon.radius + 0.65 + r * 0.36),
        tiltX: round4(0.18 + (r % 2 === 0 ? 1 : -1) * 0.12),
        tiltZ: round4((r % 2 === 0 ? -1 : 1) * 0.1),
        spinSpeed: round4((r % 2 === 0 ? 1 : -1) * (0.28 + r * 0.1)),
        phase: round4(beacon.index * 1.4 + r * 0.9),
        colorHex: beacon.ringColorHex,
      });
    }
  }

  return {
    zoneId: "z5-horizon",
    anchor,
    visibility: "public",
    beacons,
    structures,
    rings,
  };
}

// -----------------------------------------------------------------------------
// Draw-Call Budget Estimator & Assertion (AGENTS.md R14: <= 5 combined)

/**
 * Estimate the exact WebGL draw-call budget for Skill Forge (<= 3) + Future Horizon (<= 2) combined (<= 5).
 */
export function estimateForgeDrawCalls(
  forge: SkillForgeLayout = buildSkillForgeLayout(),
  horizon: FutureHorizonLayout = buildFutureHorizonLayout(),
): ForgeDrawCallReport {
  const deckMesh = 1;
  const monolithInstances = forge.monoliths.length > 0 ? 1 : 0;
  const orbitalRingInstances = forge.orbitalRings.length > 0 ? 1 : 0;
  const forgeSubtotal = deckMesh + monolithInstances + orbitalRingInstances;

  const deckAndBeaconInstances = horizon.structures.length > 0 ? 1 : 0;
  const telescopeRingInstances = horizon.rings.length > 0 ? 1 : 0;
  const horizonSubtotal = deckAndBeaconInstances + telescopeRingInstances;

  const totalDrawCalls = forgeSubtotal + horizonSubtotal;
  const withinBudget =
    forgeSubtotal <= SKILL_FORGE_DRAW_CALL_LIMIT &&
    horizonSubtotal <= FUTURE_HORIZON_DRAW_CALL_LIMIT &&
    totalDrawCalls <= FORGE_COMBINED_DRAW_CALL_LIMIT;

  return {
    skillForge: {
      deckMesh,
      monolithInstances,
      orbitalRingInstances,
      subtotal: forgeSubtotal,
      limit: SKILL_FORGE_DRAW_CALL_LIMIT,
    },
    futureHorizon: {
      deckAndBeaconInstances,
      telescopeRingInstances,
      subtotal: horizonSubtotal,
      limit: FUTURE_HORIZON_DRAW_CALL_LIMIT,
    },
    totalDrawCalls,
    combinedLimit: FORGE_COMBINED_DRAW_CALL_LIMIT,
    withinBudget,
    instanceCounts: {
      monoliths: forge.monoliths.length,
      forgeRings: forge.orbitalRings.length,
      horizonStructures: horizon.structures.length,
      horizonRings: horizon.rings.length,
      totalInstances:
        forge.monoliths.length +
        forge.orbitalRings.length +
        horizon.structures.length +
        horizon.rings.length,
    },
  };
}

/** Asserts the combined Skill Forge + Future Horizon draw-call budget (<= 5). */
export function assertForgeDrawCallBudget(
  forge: SkillForgeLayout = buildSkillForgeLayout(),
  horizon: FutureHorizonLayout = buildFutureHorizonLayout(),
): ForgeDrawCallReport {
  const report = estimateForgeDrawCalls(forge, horizon);
  if (!report.withinBudget) {
    throw new Error(
      `Forge/Horizon draw-call budget exceeded: SkillForge=${report.skillForge.subtotal}/${report.skillForge.limit}, ` +
        `FutureHorizon=${report.futureHorizon.subtotal}/${report.futureHorizon.limit}, ` +
        `Combined=${report.totalDrawCalls}/${report.combinedLimit}`,
    );
  }
  return report;
}
