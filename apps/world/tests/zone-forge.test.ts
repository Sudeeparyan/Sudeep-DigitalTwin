import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import {
  aggregateRepoLanguages,
  assertForgeDrawCallBudget,
  buildFutureHorizonLayout,
  buildSkillForgeLayout,
  computeMasteryLevel,
  computeMasteryTier,
  computeSkillGroupXp,
  computeStreakMultiplier,
  computeUnlockProgress,
  defaultForgeBiography,
  defaultForgeRepos,
  estimateForgeDrawCalls,
  FORGE_COMBINED_DRAW_CALL_LIMIT,
  FUTURE_HORIZON_ANCHOR,
  FUTURE_HORIZON_DRAW_CALL_LIMIT,
  isPublicHorizonBeacon,
  MASTERY_TIERS,
  PUBLIC_HORIZON_BEACONS,
  SKILL_FORGE_ANCHOR,
  SKILL_FORGE_DRAW_CALL_LIMIT,
  type PublicHorizonBeaconInput,
} from "../src/world/zones/forge/model";

const TEST_DIR = dirname(fileURLToPath(import.meta.url));
const FORGE_DIR = join(TEST_DIR, "../src/world/zones/forge");

describe("Zone 4 (Skill Forge) & Zone 5 (Future Horizon) — Pure Domain & R13 Isolation", () => {
  it("keeps model.ts strictly pure with zero Three.js or React imports (AGENTS.md R13)", () => {
    const src = readFileSync(join(FORGE_DIR, "model.ts"), "utf8");
    expect(src).not.toMatch(/from\s+["']three["']/);
    expect(src).not.toMatch(/from\s+["']@react-three\//);
    expect(src).not.toMatch(/from\s+["']react["']/);
  });

  it("computes deterministic mastery tiers, levels, streak multipliers, and unlock progress", () => {
    expect(MASTERY_TIERS).toEqual(["Novice", "Practitioner", "Architect", "Principal"]);

    expect(computeMasteryTier(-50)).toBe("Novice");
    expect(computeMasteryTier(0)).toBe("Novice");
    expect(computeMasteryTier(599)).toBe("Novice");
    expect(computeMasteryTier(600)).toBe("Practitioner");
    expect(computeMasteryTier(1199)).toBe("Practitioner");
    expect(computeMasteryTier(1200)).toBe("Architect");
    expect(computeMasteryTier(2799)).toBe("Architect");
    expect(computeMasteryTier(2800)).toBe("Principal");
    expect(computeMasteryTier(9999)).toBe("Principal");

    // Monotonic levels 1..10 across increasing XP samples
    const samples = [0, 250, 500, 750, 1100, 1500, 2100, 2800, 4000, 6000];
    const levels = samples.map((xp) => computeMasteryLevel(xp));
    for (let i = 1; i < levels.length; i++) {
      expect(levels[i]).toBeGreaterThanOrEqual(levels[i - 1]);
    }
    expect(levels[0]).toBe(1);
    expect(levels[levels.length - 1]).toBe(10);

    // Unlock progress invariants
    const novice = computeUnlockProgress(300);
    expect(novice.tier).toBe("Novice");
    expect(novice.nextTier).toBe("Practitioner");
    expect(novice.progressInTier).toBe(0.5);
    expect(novice.unlockedRingCount).toBe(1);

    const architect = computeUnlockProgress(2000);
    expect(architect.tier).toBe("Architect");
    expect(architect.nextTier).toBe("Principal");
    expect(architect.progressInTier).toBe(0.5);
    expect(architect.unlockedRingCount).toBe(3);

    const principal = computeUnlockProgress(6000);
    expect(principal.tier).toBe("Principal");
    expect(principal.nextTier).toBeNull();
    expect(principal.nextTierXp).toBeNull();
    expect(principal.progressInTier).toBe(1);
    expect(principal.overallProgress).toBe(1);
    expect(principal.unlockedRingCount).toBe(4);

    // Streak multiplier deterministic & clamped to [1.0, 1.5]
    expect(computeStreakMultiplier(-5)).toBe(1);
    expect(computeStreakMultiplier(0)).toBe(1);
    expect(computeStreakMultiplier(10)).toBe(1.2);
    expect(computeStreakMultiplier(25)).toBe(1.5);
    expect(computeStreakMultiplier(100)).toBe(1.5);

    // Skill group XP calculation determinism & activity boost
    const baseXp = computeSkillGroupXp({
      skillCount: 4,
      originalRepoCount: 8,
      forkRepoCount: 3,
      flagshipRepoCount: 1,
      languageBytes: 120_000,
      matchedProjects: 2,
      matchedCertifications: 1,
    });
    const boostedXp = computeSkillGroupXp({
      skillCount: 4,
      originalRepoCount: 8,
      forkRepoCount: 3,
      flagshipRepoCount: 1,
      languageBytes: 120_000,
      matchedProjects: 2,
      matchedCertifications: 1,
      signals: { commits: 10, completedTasks: 4, linkedNotes: 5, streakDays: 10 },
    });
    expect(baseXp).toBeGreaterThan(1000);
    expect(boostedXp).toBeGreaterThan(baseXp);
  });
});

describe("Zone 4: Skill Forge Deterministic Monolith Layout (biography.json + repos.json)", () => {
  it("aggregates real language frequencies from packages/world-data/repos/repos.json", () => {
    const summary = aggregateRepoLanguages(defaultForgeRepos);
    expect(summary.totalRepos).toBe(defaultForgeRepos.repos.length);
    expect(summary.totalRepos).toBeGreaterThanOrEqual(200);
    expect(summary.originalRepos).toBeGreaterThan(0);
    expect(summary.originalRepos + summary.forkRepos).toBe(summary.totalRepos);
    expect(summary.learningShelfCount).toBe(34);

    expect(summary.byLanguage.Python).toBeDefined();
    expect(summary.byLanguage.Python.repoCount).toBeGreaterThan(50);
    expect(summary.byLanguage.TypeScript.totalBytes).toBeGreaterThan(0);
    expect(summary.byLanguage.JavaScript.originalRepoCount).toBeGreaterThan(0);
  });

  it("derives deterministic monolith pillars anchored at East sector (40, 0, 0)", () => {
    const layoutA = buildSkillForgeLayout(defaultForgeBiography, defaultForgeRepos);
    const layoutB = buildSkillForgeLayout(defaultForgeBiography, defaultForgeRepos);
    expect(layoutA).toEqual(layoutB);

    expect(layoutA.zoneId).toBe("z4-forge");
    expect(layoutA.anchor).toEqual(SKILL_FORGE_ANCHOR);
    expect(layoutA.anchor).toEqual([40, 0, 0]);
    expect(layoutA.monoliths).toHaveLength(defaultForgeBiography.skill_groups.length);
    expect(layoutA.totalXp).toBeGreaterThan(0);
    expect(layoutA.highestTier).toBe("Principal");

    const aiMonolith = layoutA.monoliths.find((m) => m.id === "artificial-intelligence");
    const langMonolith = layoutA.monoliths.find((m) => m.id === "programming-languages");
    const webMonolith = layoutA.monoliths.find((m) => m.id === "web-technologies");
    expect(aiMonolith?.tier).toBe("Principal");
    expect(langMonolith?.tier).toBe("Principal");
    expect(webMonolith?.tier).toBe("Principal");
    expect(aiMonolith!.matchedLanguages).toContain("Python");
    expect(aiMonolith!.repoCount).toBeGreaterThan(0);

    // Every monolith has valid East-sector world position, positive height, and matching orbital rings
    const expectedRingCount =
      layoutA.monoliths.reduce((sum, m) => sum + m.unlock.unlockedRingCount, 0) + 1;
    expect(layoutA.orbitalRings).toHaveLength(expectedRingCount);

    for (let i = 0; i < layoutA.monoliths.length; i++) {
      const m = layoutA.monoliths[i];
      expect(m.worldPosition[0]).toBeCloseTo(40 + m.localPosition[0], 2);
      expect(m.worldPosition[2]).toBeCloseTo(m.localPosition[2], 2);
      expect(m.height).toBeGreaterThanOrEqual(3.2);
      expect(m.height).toBeLessThanOrEqual(9.5);
      // Verify no two monoliths collide spatially
      for (let j = i + 1; j < layoutA.monoliths.length; j++) {
        const other = layoutA.monoliths[j];
        const dist = Math.hypot(
          m.localPosition[0] - other.localPosition[0],
          m.localPosition[2] - other.localPosition[2],
        );
        expect(dist).toBeGreaterThan(m.radius + other.radius + 1.5);
      }
    }

    // Activity signals deterministically boost XP without mutating base layout
    const boosted = buildSkillForgeLayout(defaultForgeBiography, defaultForgeRepos, {
      signals: { commits: 20, completedTasks: 6, streakDays: 14 },
    });
    expect(boosted.totalXp).toBeGreaterThan(layoutA.totalXp);
  });
});

describe("Zone 5: Future Horizon Public-Only Observatory (North Sector (0, 0, -44))", () => {
  it("renders exactly 3 public North-Star beacons with telescope rings & ascending milestone elevation", () => {
    const horizonA = buildFutureHorizonLayout();
    const horizonB = buildFutureHorizonLayout();
    expect(horizonA).toEqual(horizonB);

    expect(horizonA.zoneId).toBe("z5-horizon");
    expect(horizonA.anchor).toEqual(FUTURE_HORIZON_ANCHOR);
    expect(horizonA.anchor).toEqual([0, 0, -44]);
    expect(horizonA.visibility).toBe("public");
    expect(horizonA.beacons).toHaveLength(3);

    expect(horizonA.beacons.map((b) => b.title)).toEqual([
      "Forward-Deployed AI Systems",
      "Autonomous Multi-Agent Workforces",
      "Spatial Personal Computing",
    ]);
    expect(horizonA.beacons.map((b) => b.horizon)).toEqual(["6m", "1y", "3y"]);

    // Elevations climb from 6m -> 1y -> 3y
    expect(horizonA.beacons[0].elevation).toBeLessThan(horizonA.beacons[1].elevation);
    expect(horizonA.beacons[1].elevation).toBeLessThan(horizonA.beacons[2].elevation);

    for (const beacon of horizonA.beacons) {
      expect(beacon.visibility).toBe("public");
      expect(beacon.milestones.length).toBeGreaterThanOrEqual(3);
      expect(beacon.worldPosition[2]).toBeLessThan(-44);
      // Milestone elevations ascend monotonically
      for (let i = 1; i < beacon.milestones.length; i++) {
        expect(beacon.milestones[i].elevation).toBeGreaterThan(beacon.milestones[i - 1].elevation);
      }
    }

    // Structures include deck, plinth, 3 beacon pillars, and milestone pylons
    expect(horizonA.structures.filter((s) => s.kind === "deck")).toHaveLength(1);
    expect(horizonA.structures.filter((s) => s.kind === "plinth")).toHaveLength(1);
    expect(horizonA.structures.filter((s) => s.kind === "beacon")).toHaveLength(3);
    expect(horizonA.structures.filter((s) => s.kind === "milestone-pylon")).toHaveLength(9);

    // Telescope aperture rings + per-beacon horizon rings
    expect(horizonA.rings.filter((r) => r.kind === "telescope-aperture")).toHaveLength(2);
    expect(horizonA.rings.filter((r) => r.kind === "beacon-horizon")).toHaveLength(2 + 3 + 4);
  });

  it("strictly blocks non-public or private Goal-GPS items from entering Future Horizon (R16)", () => {
    const privateGoalToken = ["goal", "gps"].join("-");
    const vaultToken = ["private", "vault"].join("_");

    const ownerCandidate = {
      ...PUBLIC_HORIZON_BEACONS[0],
      id: "owner-only-goal",
      visibility: "owner",
    };
    const goalGpsCandidate: PublicHorizonBeaconInput = {
      ...PUBLIC_HORIZON_BEACONS[0],
      id: `secret-${privateGoalToken}-item`,
      title: `Personal ${privateGoalToken} tracker`,
      visibility: "public",
    };
    const vaultCandidate: PublicHorizonBeaconInput = {
      ...PUBLIC_HORIZON_BEACONS[0],
      id: "vault-leak-test",
      summary: `Reads from ${vaultToken} folder`,
      visibility: "public",
    };

    expect(isPublicHorizonBeacon(ownerCandidate)).toBe(false);
    expect(isPublicHorizonBeacon(goalGpsCandidate)).toBe(false);
    expect(isPublicHorizonBeacon(vaultCandidate)).toBe(false);

    const mixed = [
      ...PUBLIC_HORIZON_BEACONS,
      ownerCandidate as unknown as PublicHorizonBeaconInput,
      goalGpsCandidate,
      vaultCandidate,
    ];
    const filtered = buildFutureHorizonLayout(FUTURE_HORIZON_ANCHOR, mixed);
    expect(filtered.beacons).toHaveLength(3);
    expect(filtered.beacons.every((b) => b.visibility === "public")).toBe(true);
    expect(filtered.beacons.map((b) => b.id)).toEqual(PUBLIC_HORIZON_BEACONS.map((b) => b.id));
  });
});

describe("Combined Draw-Call Budget Estimator (AGENTS.md R14: <= 5 combined)", () => {
  it("verifies <= 3 draw calls for Skill Forge, <= 2 for Future Horizon, and <= 5 combined", () => {
    const forge = buildSkillForgeLayout(defaultForgeBiography, defaultForgeRepos);
    const horizon = buildFutureHorizonLayout();
    const report = assertForgeDrawCallBudget(forge, horizon);

    expect(report.withinBudget).toBe(true);
    expect(report.skillForge.subtotal).toBe(3);
    expect(report.skillForge.subtotal).toBeLessThanOrEqual(SKILL_FORGE_DRAW_CALL_LIMIT);
    expect(report.futureHorizon.subtotal).toBe(2);
    expect(report.futureHorizon.subtotal).toBeLessThanOrEqual(FUTURE_HORIZON_DRAW_CALL_LIMIT);
    expect(report.totalDrawCalls).toBe(5);
    expect(report.totalDrawCalls).toBeLessThanOrEqual(FORGE_COMBINED_DRAW_CALL_LIMIT);
    expect(report.instanceCounts.totalInstances).toBeGreaterThan(30);

    // Estimator handles empty layouts gracefully
    const emptyForge = { ...forge, monoliths: [], orbitalRings: [] };
    const emptyReport = estimateForgeDrawCalls(emptyForge, horizon);
    expect(emptyReport.skillForge.subtotal).toBe(1);
    expect(emptyReport.totalDrawCalls).toBe(3);
    expect(emptyReport.withinBudget).toBe(true);
  });

  it("matches the actual rendered <mesh> / <instancedMesh> primitives in SkillForge.tsx and FutureHorizon.tsx", () => {
    const forgeTsx = readFileSync(join(FORGE_DIR, "SkillForge.tsx"), "utf8");
    const horizonTsx = readFileSync(join(FORGE_DIR, "FutureHorizon.tsx"), "utf8");

    const countDrawPrimitives = (src: string) =>
      (src.match(/<(?:mesh|instancedMesh)\b/g) ?? []).length;

    const forgePrimitives = countDrawPrimitives(forgeTsx);
    const horizonPrimitives = countDrawPrimitives(horizonTsx);

    expect(forgePrimitives).toBeLessThanOrEqual(SKILL_FORGE_DRAW_CALL_LIMIT);
    expect(forgePrimitives).toBe(3);
    expect(horizonPrimitives).toBeLessThanOrEqual(FUTURE_HORIZON_DRAW_CALL_LIMIT);
    expect(horizonPrimitives).toBe(2);
    expect(forgePrimitives + horizonPrimitives).toBeLessThanOrEqual(FORGE_COMBINED_DRAW_CALL_LIMIT);
  });
});
