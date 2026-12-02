import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { predictionReceiptSchema } from "../../../packages/world-data/generated/ts/prediction-receipt";
import { buildOfflineSimulation, type PreMortemReport, type SimulationResult } from "../src/hud/twin/api";
import {
  auditPublicDemoPrivacy,
  buildChronoChamberLayout,
  buildPreMortemShieldState,
  CHRONO_ANCHOR,
  CHRONO_BRANCH_COLORS,
  CHRONO_MAX_DRAW_CALLS,
  CHRONO_ZONE_ID,
  createPublicDemoSimulationScenario,
  estimateChronoDrawCalls,
  evaluateShieldPulse,
  isPrivateLedgerDecisionId,
  normalizeBranchProbabilities,
  PUBLIC_DEMO_SIMULATION,
  sanitizeSimulationForVisitor,
  SHIELD_PALETTE,
} from "../src/world/zones/chrono";

const APP_ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");

describe("Zone 6 Chrono Mirror Chamber anchor & pure logic isolation (AGENTS.md R13)", () => {
  it("anchors at (-38, 0, -24) and keeps model.ts free of Three.js and React imports", () => {
    expect(CHRONO_ZONE_ID).toBe("Z6");
    expect(CHRONO_ANCHOR).toEqual([-38, 0, -24]);

    const modelSource = readFileSync(
      join(APP_ROOT, "src/world/zones/chrono/model.ts"),
      "utf8",
    );
    expect(modelSource).not.toMatch(/from\s+["']three/);
    expect(modelSource).not.toMatch(/from\s+["']react/);
    expect(modelSource).not.toMatch(/from\s+["']@react-three/);

    const layout = buildChronoChamberLayout();
    expect(layout.anchor).toEqual([-38, 0, -24]);
    for (const branch of layout.branches) {
      expect(branch.walkwayCenterWorld[0]).toBeCloseTo(
        CHRONO_ANCHOR[0] + branch.walkwayCenterLocal[0],
        3,
      );
      expect(branch.walkwayCenterWorld[2]).toBeCloseTo(
        CHRONO_ANCHOR[2] + branch.walkwayCenterLocal[2],
        3,
      );
      expect(branch.prismPositionWorld[0]).toBeCloseTo(
        CHRONO_ANCHOR[0] + branch.prismPositionLocal[0],
        3,
      );
      expect(branch.prismPositionWorld[2]).toBeCloseTo(
        CHRONO_ANCHOR[2] + branch.prismPositionLocal[2],
        3,
      );
    }
  });
});

describe("3-branch probability normalization & dynamic prism/walkway scaling", () => {
  it("strictly conserves sum(p) === 1.0 across normalized, unnormalized, skewed, and invalid inputs", () => {
    const cases: Array<Record<string, number>> = [
      { optimistic: 0.28, realistic: 0.5, failure_mode: 0.22 },
      { optimistic: 1, realistic: 1, failure_mode: 1 },
      { optimistic: 2, realistic: 5, failure_mode: 3 },
      { optimistic: 100, realistic: 0, failure_mode: 0 },
      { optimistic: 0, realistic: 0, failure_mode: 7 },
      { optimistic: 0.1, realistic: 0.2, failure_mode: 0.3 },
      { optimistic: 0.14, realistic: 0.41, failure_mode: 0.45 },
      { optimistic: 0, realistic: 0, failure_mode: 0 },
      { optimistic: -5, realistic: Number.NaN, failure_mode: Number.POSITIVE_INFINITY },
      { optimistic: 0.333, realistic: 0.333, failure_mode: 0.333 },
    ];

    for (const input of cases) {
      const norm = normalizeBranchProbabilities(input);
      expect(norm.optimistic).toBeGreaterThanOrEqual(0);
      expect(norm.realistic).toBeGreaterThanOrEqual(0);
      expect(norm.failure_mode).toBeGreaterThanOrEqual(0);
      expect(norm.optimistic).toBeLessThanOrEqual(1);
      expect(norm.realistic).toBeLessThanOrEqual(1);
      expect(norm.failure_mode).toBeLessThanOrEqual(1);

      const sum = norm.optimistic + norm.realistic + norm.failure_mode;
      expect(sum).toBe(1);
    }

    // Extreme skew preserves 100% weight on single active branch.
    const skewed = normalizeBranchProbabilities({ optimistic: 9, realistic: 0, failure_mode: 0 });
    expect(skewed).toEqual({ optimistic: 1, realistic: 0, failure_mode: 0 });
  });

  it("scales prism column heights, glow widths, and walkway widths monotonically with branch probability", () => {
    expect(CHRONO_BRANCH_COLORS).toEqual({
      optimistic: "#34d399",
      realistic: "#22d3ee",
      failure_mode: "#f59e0b",
    });

    const baseSim = createPublicDemoSimulationScenario("clear");
    const highOptSim: SimulationResult = {
      ...baseSim,
      branches: baseSim.branches.map((b) =>
        b.name === "optimistic"
          ? { ...b, probability: 0.7 }
          : b.name === "realistic"
            ? { ...b, probability: 0.2 }
            : { ...b, probability: 0.1 },
      ),
    };
    const highFailSim: SimulationResult = {
      ...baseSim,
      branches: baseSim.branches.map((b) =>
        b.name === "optimistic"
          ? { ...b, probability: 0.1 }
          : b.name === "realistic"
            ? { ...b, probability: 0.2 }
            : { ...b, probability: 0.7 },
      ),
    };

    const optLayout = buildChronoChamberLayout({ simulation: highOptSim });
    const failLayout = buildChronoChamberLayout({ simulation: highFailSim });

    expect(optLayout.probabilitySum).toBe(1);
    expect(failLayout.probabilitySum).toBe(1);

    const optBranchHigh = optLayout.branches.find((b) => b.name === "optimistic")!;
    const realBranchLow = optLayout.branches.find((b) => b.name === "realistic")!;
    const failBranchLow = optLayout.branches.find((b) => b.name === "failure_mode")!;
    const failBranchHigh = failLayout.branches.find((b) => b.name === "failure_mode")!;

    // Verify exact color assignments and diverging walkway angles.
    expect(optBranchHigh.colorHex).toBe("#34d399");
    expect(realBranchLow.colorHex).toBe("#22d3ee");
    expect(failBranchLow.colorHex).toBe("#f59e0b");
    expect(optBranchHigh.angleRad).toBeLessThan(0);
    expect(realBranchLow.angleRad).toBe(0);
    expect(failBranchLow.angleRad).toBeGreaterThan(0);

    // Higher probability produces taller prism, wider prism glow, and wider/longer walkway.
    expect(optBranchHigh.prismHeight).toBeGreaterThan(realBranchLow.prismHeight);
    expect(realBranchLow.prismHeight).toBeGreaterThan(failBranchLow.prismHeight);
    expect(optBranchHigh.prismGlowWidth).toBeGreaterThan(realBranchLow.prismGlowWidth);
    expect(realBranchLow.prismGlowWidth).toBeGreaterThan(failBranchLow.prismGlowWidth);
    expect(optBranchHigh.walkwayWidth).toBeGreaterThan(failBranchLow.walkwayWidth);
    expect(optBranchHigh.walkwayLength).toBeGreaterThan(failBranchLow.walkwayLength);

    // Flipping dominant probability from optimistic -> failure_mode flips prism dominance.
    expect(failBranchHigh.prismHeight).toBeCloseTo(optBranchHigh.prismHeight, 3);
    expect(failBranchHigh.prismGlowWidth).toBeCloseTo(optBranchHigh.prismGlowWidth, 3);
  });
});

describe("Pre-Mortem Mistake Shield warning pylon state mapping", () => {
  it("maps clear state to calm emerald and warning/high states to pulsing amber/crimson", () => {
    const clearReport: PreMortemReport = {
      proposal: "Single vertical slice with automated checks",
      domain: "architecture",
      tags: ["evals"],
      checked_entries: 6,
      risk_level: "clear",
      warnings: [],
      mandatory_mitigations: [],
      offline_demo: true,
    };

    const mediumReport: PreMortemReport = {
      ...clearReport,
      risk_level: "medium",
      warnings: [
        {
          decision_id: "DEMO-PLAYBOOK-04",
          date: "2026-11-28",
          domain: "architecture",
          title: "Big-bang rewrite instead of Strangler Fig cutover",
          score: 0.56,
          severity: "medium",
          mistake_root_cause: "Replacing systems all at once hides invariants.",
          rule_for_next_time: "Wrap behind a read-only facade first.",
          mandatory_check: "Enforce [DEMO-PLAYBOOK-04]: Wrap behind a read-only facade first.",
          matched_terms: ["rewrite"],
          matched_tags: [],
          matched_patterns: ["big_bang_rewrite"],
          matched_assumptions: [],
          explanation: "Demo playbook match",
        },
      ],
    };

    const highReport: PreMortemReport = {
      ...clearReport,
      risk_level: "high",
      warnings: [
        {
          decision_id: "DEMO-PLAYBOOK-02",
          date: "2026-11-28",
          domain: "architecture",
          title: "Skipping automated tests, evals, or privacy gates",
          score: 0.86,
          severity: "high",
          mistake_root_cause: "Unverified changes compound regressions.",
          rule_for_next_time: "Require typecheck, tests, and privacy scan before merging.",
          mandatory_check: "Enforce [DEMO-PLAYBOOK-02]: Require green gates.",
          matched_terms: ["skip tests"],
          matched_tags: [],
          matched_patterns: ["skip_validation"],
          matched_assumptions: [],
          explanation: "Demo playbook high-severity match",
        },
      ],
    };

    const clearState = buildPreMortemShieldState(clearReport);
    const medState = buildPreMortemShieldState(mediumReport);
    const highState = buildPreMortemShieldState(highReport);

    // Clear -> calm emerald
    expect(clearState.mode).toBe("clear");
    expect(clearState.hasWarnings).toBe(false);
    expect(clearState.primaryColor).toBe(SHIELD_PALETTE.clearPrimary);
    expect(clearState.primaryColor).toBe("#34d399");
    expect(clearState.pulseHz).toBeLessThan(0.6);

    // Medium -> amber warning pulse
    expect(medState.mode).toBe("warning");
    expect(medState.hasWarnings).toBe(true);
    expect(medState.primaryColor).toBe("#f59e0b");
    expect(medState.pulseHz).toBeGreaterThan(clearState.pulseHz);
    expect(medState.pylonHeight).toBeGreaterThan(clearState.pylonHeight);

    // High -> crimson/amber alert pulse
    expect(highState.mode).toBe("alert");
    expect(highState.hasWarnings).toBe(true);
    expect(highState.primaryColor).toBe("#ef4444");
    expect(highState.secondaryColor).toBe("#f59e0b");
    expect(highState.pulseHz).toBeGreaterThan(medState.pulseHz);
    expect(highState.pylonHeight).toBeGreaterThan(medState.pylonHeight);
    expect(highState.emissiveIntensity).toBeGreaterThan(medState.emissiveIntensity);

    // Pulse evaluation alternates colors and modulates height deterministically over simTime.
    const peakT = 1 / (4 * highState.pulseHz); // sin(+pi/2) = +1
    const troughT = 3 / (4 * highState.pulseHz); // sin(3pi/2) = -1
    const peak = evaluateShieldPulse(highState, peakT);
    const trough = evaluateShieldPulse(highState, troughT);
    expect(peak.blend).toBe(1);
    expect(trough.blend).toBe(0);
    expect(peak.activeColorHex).toBe("#ef4444");
    expect(trough.activeColorHex).toBe("#f59e0b");
    expect(peak.scaleY).toBeGreaterThan(trough.scaleY);
    expect(peak.emissiveIntensity).toBeGreaterThan(trough.emissiveIntensity);
  });
});

describe("Public demo privacy guard & prediction-receipt schema alignment (AGENTS.md R16)", () => {
  it("keeps static public demo scenarios strictly free of private decision ledger entries", () => {
    for (const preset of ["guarded", "clear"] as const) {
      const demo = createPublicDemoSimulationScenario(preset);
      const audit = auditPublicDemoPrivacy(demo);
      expect(audit.clean, audit.violations.join("; ")).toBe(true);
      expect(audit.violations).toEqual([]);
      expect(demo.offline_demo).toBe(true);
      expect(demo.decision_id).toBeNull();

      // Embedded receipt conforms cleanly to sdt.prediction-receipt/1 schema.
      const parsed = predictionReceiptSchema.safeParse(demo.receipt);
      expect(
        parsed.success,
        parsed.success ? "ok" : JSON.stringify(parsed.error.issues),
      ).toBe(true);
    }

    expect(auditPublicDemoPrivacy(PUBLIC_DEMO_SIMULATION).clean).toBe(true);
  });

  it("blocks private owner ledger entries and private paths in visitor mode while allowing owner mode", () => {
    const privateVaultPath = ["private", "vault"].join("_") + "/SecondBrain/05-decisions-and-lessons/D-20261128-01.md";
    const privateOwnerSim: SimulationResult = {
      ...createPublicDemoSimulationScenario("guarded"),
      offline_demo: false,
      decision_id: "D-20261128-01",
      question: `Private ledger review referencing ${privateVaultPath}`,
      premortem_shield: {
        ...createPublicDemoSimulationScenario("guarded").premortem_shield,
        offline_demo: false,
        warnings: [
          {
            ...createPublicDemoSimulationScenario("guarded").premortem_shield.warnings[0],
            decision_id: "D-20261128-01",
            explanation: `Matched private entry in ${privateVaultPath}`,
          },
        ],
      },
    };

    expect(isPrivateLedgerDecisionId("D-20261128-01")).toBe(true);
    expect(isPrivateLedgerDecisionId("DEMO-PLAYBOOK-01")).toBe(false);

    // Visitor mode strictly strips private simulation and falls back to public-safe demo.
    const visitorSanitized = sanitizeSimulationForVisitor(privateOwnerSim, "visitor");
    expect(visitorSanitized.offline_demo).toBe(true);
    expect(visitorSanitized.decision_id).toBeNull();
    expect(auditPublicDemoPrivacy(visitorSanitized).clean).toBe(true);

    const visitorLayout = buildChronoChamberLayout({
      simulation: privateOwnerSim,
      callerScope: "visitor",
    });
    expect(visitorLayout.offlineDemo).toBe(true);
    expect(visitorLayout.simulation.decision_id).toBeNull();
    expect(auditPublicDemoPrivacy(visitorLayout.simulation).clean).toBe(true);

    // Owner mode preserves authenticated live simulation while keeping probabilities normalized.
    const ownerLayout = buildChronoChamberLayout({
      simulation: privateOwnerSim,
      callerScope: "owner",
    });
    expect(ownerLayout.offlineDemo).toBe(false);
    expect(ownerLayout.simulation.decision_id).toBe("D-20261128-01");
    expect(ownerLayout.probabilitySum).toBe(1);
  });
});

describe("Draw-call budget verification (AGENTS.md R14 — strictly <= 4 draw calls)", () => {
  it("budgets <= 4 draw calls across presets and live offline Twin simulations", () => {
    const guardedLayout = buildChronoChamberLayout({ demoPreset: "guarded" });
    const clearLayout = buildChronoChamberLayout({ demoPreset: "clear" });
    const liveOfflineSim = buildOfflineSimulation({
      question: "Ship two apps in parallel and skip tests before Friday release",
      horizon_days: 45,
      weekly_hours: 25,
    });
    const liveOfflineLayout = buildChronoChamberLayout({ simulation: liveOfflineSim });

    for (const layout of [guardedLayout, clearLayout, liveOfflineLayout]) {
      const report = estimateChronoDrawCalls(layout);
      expect(report.maxAllowedDrawCalls).toBe(CHRONO_MAX_DRAW_CALLS);
      expect(report.maxAllowedDrawCalls).toBe(4);
      expect(report.totalDrawCalls).toBeLessThanOrEqual(4);
      expect(report.totalDrawCalls).toBe(4);
      expect(report.instancedDrawCalls).toBe(3);
      expect(report.staticMergedDrawCalls).toBe(1);
      expect(report.withinBudget).toBe(true);
      expect(report.totalInstances).toBe(1 + 9 + 9 + 4);
      expect(layout.probabilitySum).toBe(1);
    }

    // Verify the React Three Fiber component statically emits at most 4 draw-call primitives.
    const tsxSource = readFileSync(
      join(APP_ROOT, "src/world/zones/chrono/ChronoMirrorChamber.tsx"),
      "utf8",
    );
    const meshCount = (tsxSource.match(/<mesh\b/g) ?? []).length;
    const instancedCount = (tsxSource.match(/<instancedMesh\b/g) ?? []).length;
    expect(meshCount).toBe(1);
    expect(instancedCount).toBe(3);
    expect(meshCount + instancedCount).toBeLessThanOrEqual(4);
  });
});
