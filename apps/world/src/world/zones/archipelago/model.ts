// Pure TypeScript domain model for Zone 3: Repo Archipelago (SDT-WLD-004, AGENTS.md R13).
// Zero Three.js or React imports: identifies all 12 flagship portal islands from repos.json,
// computes orbital guide rings, enforces anonymized "Peer collaboration" labels (H6 / R16),
// and calculates exact Archipelago + Lite Lab Diorama draw-call budgets.
import { islandRadius, ringRadius } from "../../../domain/layout";
import { languageColour, type WorldRepo } from "../../../domain/repos";
import { DIORAMA_MAX_DRAW_CALLS, type DioramaDrawCallReport } from "../../diorama/layout";

export const ARCHIPELAGO_MAX_DRAW_CALLS = 3;
export const ARCHIPELAGO_COMBINED_MAX_DRAW_CALLS =
  ARCHIPELAGO_MAX_DRAW_CALLS + DIORAMA_MAX_DRAW_CALLS; // 3 + 4 = 7

export const PEER_COLLAB_LABEL = "Peer collaboration";

/** Interactive Lite Lab staging pad hosting <LiteLabDiorama /> in Zone 3. */
export const LITE_LAB_STAGING_PAD = {
  x: 36,
  y: 0,
  z: -36,
  radius: 9.2,
  height: 0.36,
  dioramaFitRadius: 7.4,
} as const;

const RING_GUIDE_COLORS: readonly string[] = [
  "#38bdf8", // Ring 0 — Core Digital Twin & Agent OS
  "#22d3ee", // Ring 1 — Production RAG, MCP & Flagships
  "#a78bfa", // Ring 2 — ML, Fine-Tuning & MSc Research
  "#34d399", // Ring 3 — Full-Stack, Algorithms & Core CS
  "#64748b", // Ring 4+ — Curated Forks Radar
  "#475569",
  "#475569",
  "#334155",
  "#334155",
];

export interface ArchipelagoFlagshipPortal {
  readonly id: string;
  readonly repoName: string;
  readonly displayLabel: string;
  readonly group: string;
  readonly ring: number;
  readonly language: string | null;
  readonly color: string;
  readonly islandPosition: { readonly x: number; readonly y: number; readonly z: number };
  readonly portalCenter: { readonly x: number; readonly y: number; readonly z: number };
  readonly ringRadius: number;
  readonly beaconHeight: number;
  readonly beaconCenterY: number;
  readonly url: string | null;
}

export interface ArchipelagoOrbitalGuide {
  readonly ring: number;
  readonly radius: number;
  readonly y: number;
  readonly repoCount: number;
  readonly flagshipCount: number;
  readonly color: string;
  readonly ribbonWidth: number;
}

export interface ArchipelagoRepoLabel {
  readonly repoName: string;
  readonly displayLabel: string;
  readonly isPeerCollab: boolean;
  readonly flagship: boolean;
  readonly group: string;
  readonly ring: number;
  readonly position: { readonly x: number; readonly y: number; readonly z: number };
  readonly publicUrl: string | null;
}

export interface ArchipelagoModel {
  readonly flagships: readonly ArchipelagoFlagshipPortal[];
  readonly orbitalGuides: readonly ArchipelagoOrbitalGuide[];
  readonly labels: readonly ArchipelagoRepoLabel[];
  readonly stagingPad: typeof LITE_LAB_STAGING_PAD;
  readonly peerCollabCount: number;
  readonly totalRepos: number;
}

export interface ArchipelagoBudgetReport {
  readonly flagshipPortalRings: number;
  readonly flagshipBeacons: number;
  readonly stagingPadAndGuides: number;
  readonly archipelagoDrawCalls: number;
  readonly dioramaDrawCalls: number;
  readonly combinedDrawCalls: number;
  readonly archipelagoMaxBudget: number;
  readonly dioramaMaxBudget: number;
  readonly combinedMaxBudget: number;
  readonly archipelagoWithinBudget: boolean;
  readonly dioramaWithinBudget: boolean;
  readonly combinedWithinBudget: boolean;
}

/** True when a repo is an anonymised peer collaboration entry (doc 11 §5 H6). */
export function isPeerCollabRepo(repoName: string): boolean {
  return repoName.trim().toLowerCase().startsWith("peer-collab-");
}

/**
 * Returns the public-safe display label for any repository.
 * Every `peer-collab-*` repository is strictly anonymised to "Peer collaboration" (H6 / R16).
 */
export function safeArchipelagoLabel(repo: Pick<WorldRepo, "name"> | string): string {
  const name = typeof repo === "string" ? repo : repo.name;
  return isPeerCollabRepo(name) ? PEER_COLLAB_LABEL : name;
}

/** Deterministic slug ID linking a flagship portal to its machine room / Lite Lab. */
export function toMachineRoomId(repoName: string): string {
  return repoName
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

/**
 * Builds the pure Archipelago zone model from the synced repo catalog:
 * - All flagship portal islands with exact repos.json coordinates, portal ring radii, and beacon heights;
 * - Orbital guide rings per occupied ring;
 * - Anonymised public label registry enforcing "Peer collaboration" for all peer-collab-* repos.
 */
export function buildArchipelagoModel(repos: readonly WorldRepo[]): ArchipelagoModel {
  const sortedFlagshipRepos = repos
    .filter((r) => r.flagship)
    .sort((a, b) => a.ring - b.ring || a.name.localeCompare(b.name));

  const flagships: ArchipelagoFlagshipPortal[] = sortedFlagshipRepos.map((repo) => {
    const r = islandRadius(repo);
    const beaconHeight = 9.5;
    const x = round2(repo.position.x);
    const y = round2(repo.position.y);
    const z = round2(repo.position.z);
    const peer = isPeerCollabRepo(repo.name);
    return {
      id: toMachineRoomId(repo.name),
      repoName: repo.name,
      displayLabel: safeArchipelagoLabel(repo),
      group: repo.group,
      ring: repo.ring,
      language: repo.language ?? null,
      color: languageColour(repo.language),
      islandPosition: { x, y, z },
      portalCenter: { x, y: round2(y + 0.45), z },
      ringRadius: round2(r + 0.85),
      beaconHeight,
      beaconCenterY: round2(y + 0.25 + beaconHeight / 2),
      url: peer ? null : (repo.url ?? null),
    };
  });

  // Group repos by ring to compute orbital guide elevations & counts.
  const ringBuckets = new Map<number, { ySum: number; count: number; flagships: number }>();
  for (const repo of repos) {
    const existing = ringBuckets.get(repo.ring);
    if (existing) {
      existing.ySum += repo.position.y;
      existing.count += 1;
      if (repo.flagship) existing.flagships += 1;
    } else {
      ringBuckets.set(repo.ring, {
        ySum: repo.position.y,
        count: 1,
        flagships: repo.flagship ? 1 : 0,
      });
    }
  }

  const orbitalGuides: ArchipelagoOrbitalGuide[] = [...ringBuckets.entries()]
    .sort((a, b) => a[0] - b[0])
    .map(([ring, stats]) => ({
      ring,
      radius: round2(ringRadius(ring)),
      y: round2(stats.ySum / stats.count - 0.65),
      repoCount: stats.count,
      flagshipCount: stats.flagships,
      color: RING_GUIDE_COLORS[ring] ?? "#334155",
      ribbonWidth: stats.flagships > 0 ? 0.22 : 0.12,
    }));

  let peerCollabCount = 0;
  const labels: ArchipelagoRepoLabel[] = repos.map((repo) => {
    const isPeer = isPeerCollabRepo(repo.name);
    if (isPeer) peerCollabCount += 1;
    return {
      repoName: repo.name,
      displayLabel: isPeer ? PEER_COLLAB_LABEL : repo.name,
      isPeerCollab: isPeer,
      flagship: repo.flagship,
      group: repo.group,
      ring: repo.ring,
      position: {
        x: round2(repo.position.x),
        y: round2(repo.position.y),
        z: round2(repo.position.z),
      },
      publicUrl: isPeer ? null : (repo.url ?? null),
    };
  });

  return {
    flagships,
    orbitalGuides,
    labels,
    stagingPad: LITE_LAB_STAGING_PAD,
    peerCollabCount,
    totalRepos: repos.length,
  };
}

/**
 * Exact instanced draw-call budget for RepoArchipelago + LiteLabDiorama:
 * - Archipelago: 1 (flagship portal rings) + 1 (flagship beacon beams) + 1 (merged staging pad + orbital guides) <= 3
 * - Diorama:     <= 4 (pads + towers + shields + arcs)
 * - Combined:    <= 7
 */
export function estimateArchipelagoDrawCalls(params: {
  flagshipCount: number;
  dioramaDrawCalls?: number | DioramaDrawCallReport;
}): ArchipelagoBudgetReport {
  const flagshipPortalRings = params.flagshipCount > 0 ? 1 : 0;
  const flagshipBeacons = params.flagshipCount > 0 ? 1 : 0;
  const stagingPadAndGuides = 1;
  const archipelagoDrawCalls = flagshipPortalRings + flagshipBeacons + stagingPadAndGuides;

  const dioramaDrawCalls =
    params.dioramaDrawCalls === undefined
      ? 0
      : typeof params.dioramaDrawCalls === "number"
        ? params.dioramaDrawCalls
        : params.dioramaDrawCalls.totalDrawCalls;

  const combinedDrawCalls = archipelagoDrawCalls + dioramaDrawCalls;

  return {
    flagshipPortalRings,
    flagshipBeacons,
    stagingPadAndGuides,
    archipelagoDrawCalls,
    dioramaDrawCalls,
    combinedDrawCalls,
    archipelagoMaxBudget: ARCHIPELAGO_MAX_DRAW_CALLS,
    dioramaMaxBudget: DIORAMA_MAX_DRAW_CALLS,
    combinedMaxBudget: ARCHIPELAGO_COMBINED_MAX_DRAW_CALLS,
    archipelagoWithinBudget: archipelagoDrawCalls <= ARCHIPELAGO_MAX_DRAW_CALLS,
    dioramaWithinBudget: dioramaDrawCalls <= DIORAMA_MAX_DRAW_CALLS,
    combinedWithinBudget: combinedDrawCalls <= ARCHIPELAGO_COMBINED_MAX_DRAW_CALLS,
  };
}

function round2(v: number): number {
  const r = Math.round(v * 100) / 100;
  return r === 0 ? 0 : r;
}
